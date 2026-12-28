"""Release preconditions. Pure validation and injected object client; no CLI/SSH."""
import re
from pathlib import PurePosixPath
from render_engine.jobs.operation_logging import traced


def validate_backup(receipt, runtime, compose_hashes):
    for name in ('backup_complete', 'database_dump_format_checked', 'running_image_unchanged',
                 'compose_unchanged', 'original_inputs_unchanged'):
        if receipt.get(name) is not True: raise ValueError('Incomplete backup: '+name)
    if receipt.get('expected_runtime') != runtime or receipt.get('compose_sha256') != compose_hashes:
        raise ValueError('Backup runtime binding differs')
    if not re.fullmatch(r'/data/zhaojy/burnroom-data/deploy-backups/[A-Za-z0-9_-]+', receipt.get('backup_directory','')):
        raise ValueError('Unapproved backup directory')
    if not re.fullmatch(r'burnroom-app:rollback-[A-Za-z0-9_-]+', receipt.get('rollback_image','')):
        raise ValueError('Invalid rollback image')
    expected = {'database.dump', 'image-tag.txt', 'rollback-image.override.yml',
                *(f'compose-{i}.yml' for i in range(1, len(compose_hashes)+1))}
    hashes = receipt.get('sha256', {})
    if not expected.issubset(hashes) or any(not re.fullmatch('[a-f0-9]{64}', h) for h in hashes.values()):
        raise ValueError('Incomplete backup artifact fingerprints')
    for i, digest in enumerate(compose_hashes.values(), 1):
        if hashes[f'compose-{i}.yml'] != digest: raise ValueError('Compose copy differs')
    return True


def rollback_arguments(runtime, override):
    path = PurePosixPath(override)
    if '..' in path.parts or not str(path).startswith('/home/zhaojy/burnroom-prod/') or path.suffix != '.yml':
        raise ValueError('Unsafe rollback override')
    files = runtime['compose_files']
    if not isinstance(files, list) or not files or any(not p.startswith('/home/zhaojy/burnroom-prod/') or '..' in PurePosixPath(p).parts for p in files):
        raise ValueError('Unexpected Compose chain')
    return ['docker', 'compose', '--project-directory', runtime['working_dir'], '--project-name', runtime['project'],
            *(arg for p in [*files, str(path)] for arg in ('-f',p)),
            'up', '-d', '--no-deps', '--pull', 'never', 'app-server']


@traced('scene.import.release', 'private_bucket_provision')
def provision_private_bucket(client, *, authorized=False):
    if authorized is not True: raise ValueError('Explicit bucket approval required')
    from minio.error import S3Error
    bucket = 'burnscape-scan-imports'
    created = False
    if not client.bucket_exists(bucket):
        client.make_bucket(bucket); created = True
    try:
        client.get_bucket_policy(bucket)
    except S3Error as exc:
        if exc.code != 'NoSuchBucketPolicy': raise
    else:
        raise ValueError('Existing bucket policy requires review; do not change policy')
    return {'bucket': bucket, 'created': created, 'anonymous_policy_absent': True,
            'ownership_verified': False, 'private_access_fully_verified': False}
