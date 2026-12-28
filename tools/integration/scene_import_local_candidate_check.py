"""Verify candidate archive and stage a local source-only API check. No SSH/build."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
import uuid
from unittest.mock import patch
from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage
from tools.integration.scene_import_candidate_trial import run, GATES


def prepare_and_check(review_path, expected, output_root):
    path = Path(review_path)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected: raise ValueError('Candidate review changed')
    review = json.loads(raw)
    packed = (path.parent/'candidate-context.tar.gz').read_bytes()
    if hashlib.sha256(packed).hexdigest() != review['candidate_context_sha256']:
        raise ValueError('Candidate archive changed')
    manifest = review['installation_sha256']
    contents = {}
    with tarfile.open(fileobj=io.BytesIO(packed), mode='r:gz') as archive:
        for item in archive:
            if not item.isfile() or item.name in contents: raise ValueError('Unsafe archive entry')
            if item.name == 'Dockerfile.review': continue
            if not item.name.startswith('install/'): raise ValueError('Unknown archive entry')
            name = item.name[len('install/'):]
            if Path(name).is_absolute() or '..' in Path(name).parts or name not in manifest:
                raise ValueError('Unsafe installation entry')
            if name in contents: raise ValueError('Duplicate source')
            data = archive.extractfile(item).read()
            if hashlib.sha256(data).hexdigest() != manifest[name]: raise ValueError('Source changed')
            contents[name] = data
    if set(contents) != set(manifest): raise ValueError('Incomplete candidate')
    folder = Path(output_root)/('local-check-'+uuid.uuid4().hex[:12])
    folder.mkdir(parents=True, exist_ok=False)
    with bind_context(sink=JsonlSink(folder/'operations')), stage('scene.import.release', 'local_source_api_check'):
        installed = folder/'install'
        for name, data in contents.items():
            target = installed/name; target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(data)
        with patch.dict(os.environ, {name:'0' for name in GATES}):
            result = run(installed, manifest)
        result.update(scope='local_source_check_not_candidate_container', candidate_image=review['candidate_image'],
                      candidate_review_sha256=expected, production_modified=False, image_built=False)
        target = folder/'receipt.json'; target.write_text(json.dumps(result, indent=2), encoding='utf-8')
        return {'report':str(target), 'sha256':hashlib.sha256(target.read_bytes()).hexdigest(), **result}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review', type=Path, required=True)
    parser.add_argument('--review-sha', required=True)
    parser.add_argument('--output-root', type=Path, default=Path('release/out/scene-import-release'))
    args = parser.parse_args()
    print(json.dumps(prepare_and_check(args.review, args.review_sha, args.output_root), indent=2), flush=True)
