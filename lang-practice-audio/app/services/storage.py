import io

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.config import settings

_client = None


def get_s3():
    global _client
    if _client is None:
        protocol = "https" if settings.MINIO_SECURE else "http"
        _client = boto3.client(
            "s3",
            endpoint_url=f"{protocol}://{settings.MINIO_ENDPOINT}",
            aws_access_key_id=settings.MINIO_ACCESS_KEY,
            aws_secret_access_key=settings.MINIO_SECRET_KEY,
            config=Config(signature_version="s3v4"),
        )
    return _client


def ensure_bucket() -> None:
    s3 = get_s3()
    try:
        s3.head_bucket(Bucket=settings.MINIO_BUCKET)
    except ClientError:
        s3.create_bucket(Bucket=settings.MINIO_BUCKET)


def download_audio(url: str) -> bytes:
    prefix = f"/{settings.MINIO_BUCKET}/"
    object_key = url.split(prefix, 1)[1]
    s3 = get_s3()
    buf = io.BytesIO()
    s3.download_fileobj(settings.MINIO_BUCKET, object_key, buf)
    return buf.getvalue()


def upload_audio(file_bytes: bytes, object_key: str) -> str:
    s3 = get_s3()
    s3.upload_fileobj(
        io.BytesIO(file_bytes),
        settings.MINIO_BUCKET,
        object_key,
    )
    protocol = "https" if settings.MINIO_SECURE else "http"
    return f"{protocol}://{settings.MINIO_ENDPOINT}/{settings.MINIO_BUCKET}/{object_key}"
