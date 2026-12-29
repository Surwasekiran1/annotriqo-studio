"""Optional S3-compatible storage input, configured only by the server owner."""
import tempfile
from pathlib import PurePosixPath
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files import File
from contextlib import contextmanager

@contextmanager
def s3_file(relative_key, client=None):
    bucket=settings.VISIONLABEL_S3_BUCKET
    prefix=settings.VISIONLABEL_S3_PREFIX.strip("/")
    path=PurePosixPath(relative_key)
    if not bucket: raise ValidationError("S3 import is disabled")
    if not relative_key or path.is_absolute() or ".." in path.parts or "\\" in relative_key or not path.name or relative_key.endswith("/"):
        raise ValidationError("Choose an object key relative to the configured prefix")
    key=f"{prefix}/{path}" if prefix else str(path)
    if client is None:
        try:
            import boto3
            from botocore.config import Config
        except ImportError: raise ValidationError("Install requirements-s3.txt to enable S3")
        client=boto3.client("s3",endpoint_url=settings.VISIONLABEL_S3_ENDPOINT or None,config=Config(connect_timeout=10,read_timeout=30,retries={"max_attempts":2}))
    body=None
    try:
        response=client.get_object(Bucket=bucket,Key=key)
        body=response["Body"]
        size=int(response["ContentLength"])
        if not 0<size<=settings.VISIONLABEL_MAX_FILE: raise ValidationError("S3 object must be 1 byte to 150 MiB")
        with tempfile.TemporaryFile() as out:
            n=0
            while True:
                chunk=body.read(65536)
                if not chunk: break
                n+=len(chunk)
                if n>size: raise ValidationError("S3 object length mismatch")
                out.write(chunk)
            if n!=size: raise ValidationError("S3 object incomplete")
            out.seek(0)
            yield File(out,name=path.name)
    finally:
        if body is not None: body.close()
