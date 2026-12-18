"""Interactive metadata-only vendor probe; no downloads, registration or deployment."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import getpass
import hashlib
import json
import os
from pathlib import Path
import sys
import uuid

from backend.services import vendor_cloud as cloud, model_assets as assets
from render_engine.jobs.operation_logging import JsonlSink, bind_context, stage

ROOT = Path(__file__).resolve().parents[2]


@contextmanager
def readonly_environment(secret):
    values = {'DK_APPKEY': secret, 'DK_CLOUD_READ_ENABLED': '1',
              'DK_CLOUD_IMPORT_ENABLED': '0', 'MODEL_ASSET_UPLOAD_ENABLED': '0',
              'MODEL_SCENE_BUILD_ENABLED': '0', 'ROOM_JOB_RENDER_ENABLED': '0'}
    previous = {name: os.environ.get(name) for name in values}
    try:
        os.environ.update(values)
        yield
    finally:
        for name, value in previous.items():
            if value is None: os.environ.pop(name, None)
            else: os.environ[name] = value


def run_probe(secret, output_root, page=1, scene=None, choose=None, display=None):
    if not isinstance(secret, str) or not secret.strip() or any(c in secret for c in '\r\n'):
        raise ValueError('Invalid authorization input')
    if scene is not None: cloud.scene_code(scene)
    folder = Path(output_root).resolve()/('probe-'+uuid.uuid4().hex)
    folder.mkdir(parents=True, exist_ok=False)
    trace = 'vendor-readonly-' + uuid.uuid4().hex
    result = {'scope':'vendor_cloud_metadata_readonly','trace_id':trace,'page':page,
              'read_only':True,'model_downloaded':False,'asset_registered':False,
              'render_started':False,'production_modified':False,'automatic_retry':False}
    selected = scene
    with readonly_environment(secret), bind_context(trace_id=trace, sink=JsonlSink(folder/'operations')):
        try:
            with stage('vendor.cloud.probe', 'list_authorized_scenes'):
                listing = cloud.scenes(page)
                result['scene_count_on_page'] = len(listing['scenes'])
                # Names/codes are displayed only in the user's own terminal, not copied into logs.
                if display:
                    display([{k: v.replace(secret, '[redacted]') if isinstance(v, str) else v
                              for k, v in row.items()} for row in listing['scenes']])
            if selected is None and choose:
                selected = choose().strip() or None
            if selected is not None:
                with stage('vendor.cloud.probe', 'inspect_explicit_scene_metadata'):
                    selected = cloud.scene_code(selected)
                    result['scene'] = cloud.inspect_scene(selected)
            result.update(probe_passed=True, scene_inspected=selected is not None)
        except Exception as error:
            result.update(probe_passed=False, scene_inspected=False,
                          error_code=error.code if isinstance(error, assets.AssetError) else 'vendor_probe_failed',
                          exception_type=type(error).__name__)
            # Never serialize vendor exception text, responses, authorization or signed URLs.
    target = folder/'readonly-report.json'
    raw = json.dumps(result, indent=2, ensure_ascii=True).encode('utf-8')
    if secret.encode('utf-8') in raw:
        raise RuntimeError('Sensitive output rejected')
    target.write_bytes(raw)
    return {'report':str(target),'report_sha256':hashlib.sha256(raw).hexdigest(),**result}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-network', action='store_true')
    parser.add_argument('--use-env', action='store_true', help='Explicitly use DK_APPKEY instead of hidden input')
    parser.add_argument('--scene-code')
    parser.add_argument('--page', type=int, default=1)
    parser.add_argument('--list-only', action='store_true')
    parser.add_argument('--output-root', type=Path, default=ROOT/'release/out/vendor-cloud-probe')
    args = parser.parse_args(argv)
    if not args.allow_network: parser.error('No request made; --allow-network required')
    if not 1 <= args.page <= 10000: parser.error('Page must be 1..10000')
    if args.list_only and args.scene_code: parser.error('Choose list-only or one scene')
    try:
        # No command-line secret, no .env changes, no clipboard or browser storage.
        if args.use_env:
            secret = os.environ.get('DK_APPKEY', '')
        else:
            if not sys.stdin.isatty():
                print(json.dumps({'error_code':'interactive_terminal_required','request_sent':False}), flush=True)
                return 2
            secret = getpass.getpass('Authorization code (hidden; Enter cancels): ')
        if not secret:
            print(json.dumps({'cancelled':True,'request_sent':False}), flush=True)
            return 0
        def display(rows):
            print(json.dumps({'authorized_scenes_on_this_page':rows}, ensure_ascii=True), flush=True)
        choose = None if args.list_only or args.scene_code else lambda: input('SceneCode to inspect (Enter = list only): ')
        result = run_probe(secret, args.output_root, args.page, args.scene_code, choose, display)
        print(json.dumps(result, indent=2, ensure_ascii=True), flush=True)
        return 0 if result['probe_passed'] else 2
    except (KeyboardInterrupt, EOFError):
        print(json.dumps({'cancelled':True,'automatic_retry':False}), flush=True)
        return 2
    except Exception:
        print(json.dumps({'error_code':'vendor_probe_stopped','automatic_retry':False}), flush=True)
        return 2


if __name__ == '__main__':
    sys.exit(main())
