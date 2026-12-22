"""Private scan import objects. No bucket creation or policy changes."""
import hashlib
from pathlib import Path, PurePosixPath
import re
from minio.error import S3Error
from render_engine.jobs.operation_logging import traced


def object_key(import_id, relative_path):
    if not re.fullmatch(r'import-[a-f0-9]{32}',import_id):raise ValueError('Invalid import ID')
    path=PurePosixPath(relative_path)
    if (not relative_path or path.is_absolute() or '\\' in relative_path or ':' in relative_path
            or any(part in ('','.', '..') for part in relative_path.split('/'))):
        raise ValueError('Unsafe scan object path')
    return 'scan-imports/4dkankan/'+import_id+'/source/'+relative_path


def verify(client,bucket,key,size,expected):
    stat=client.stat_object(bucket,key)
    if stat.size!=size:raise ValueError('Stored object size differs')
    version=getattr(stat,'version_id',None)
    response=client.get_object(bucket,key,**({'version_id':version} if version else {}))
    try:
        digest=hashlib.sha256();count=0
        while chunk:=response.read(1024**2):
            count+=len(chunk)
            if count>size:raise ValueError('Stored object exceeds expected bytes')
            digest.update(chunk)
        if count!=size or digest.hexdigest()!=expected:raise ValueError('Stored object SHA differs')
    finally:
        response.close();response.release_conn()


@traced('scene.import.storage','upload_and_readback')
def ensure_object(client,bucket,import_id,relative_path,source,expected_sha256,expected_size):
    key=object_key(import_id,relative_path)
    if not re.fullmatch(r'[a-f0-9]{64}',expected_sha256):raise ValueError('Invalid expected SHA')
    path=Path(source)
    if path.resolve(strict=True)!=path or not path.is_file():raise ValueError('Source must be an absolute regular file')
    if not client.bucket_exists(bucket):raise ValueError('Private scan bucket must be provisioned separately')
    try:policy=client.get_bucket_policy(bucket)
    except S3Error as exc:
        if exc.code!='NoSuchBucketPolicy':raise
    else:
        if policy:raise ValueError('Scan bucket must have no public policy')
    # One opened file descriptor binds validation to the actual upload bytes.
    with path.open('rb') as stream:
        digest=hashlib.sha256();size=0
        while chunk:=stream.read(1024**2):digest.update(chunk);size+=len(chunk)
        if size!=expected_size or digest.hexdigest()!=expected_sha256:raise ValueError('Source bytes changed')
        try:client.stat_object(bucket,key)
        except S3Error as exc:
            if exc.code not in ('NoSuchKey','NoSuchObject'):raise
            stream.seek(0)
            client.put_object(bucket,key,stream,length=size,content_type='application/octet-stream',
                              metadata={'sha256':expected_sha256})
        verify(client,bucket,key,size,expected_sha256)
    return {'bucket':bucket,'object_key':key,'sha256':expected_sha256,'size_bytes':size,'storage_status':'verified'}
