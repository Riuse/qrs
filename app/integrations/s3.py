from __future__ import annotations

import asyncio
from typing import Optional
from functools import partial

import boto3
from botocore.exceptions import ClientError

from app.core.config import settings


class S3Client:
    def __init__(self) -> None:
        self._client = boto3.client(
            "s3",
            endpoint_url=f"{'https' if settings.minio_use_ssl else 'http'}://{settings.minio_endpoint}",
            aws_access_key_id=settings.minio_access_key,
            aws_secret_access_key=settings.minio_secret_key,
        )
        self._bucket = settings.minio_bucket
        self._ensure_bucket()

    def _ensure_bucket(self) -> None:
        try:
            self._client.head_bucket(Bucket=self._bucket)
        except ClientError:
            self._client.create_bucket(Bucket=self._bucket)

    async def upload(self, key: str, data: bytes, content_type: str) -> str:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            partial(
                self._client.put_object,
                Bucket=self._bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
            ),
        )
        endpoint = f"{'https' if settings.minio_use_ssl else 'http'}://{settings.minio_endpoint}"
        return f"{endpoint}/{self._bucket}/{key}"


_s3: Optional[S3Client] = None


def get_s3() -> Optional[S3Client]:
    global _s3
    if _s3 is None:
        try:
            _s3 = S3Client()
        except Exception:
            _s3 = None
    return _s3
