"""Presigned uploads to S3-compatible storage (AWS S3, Cloudflare R2 or MinIO)."""

from __future__ import annotations

import re
import uuid

import boto3
from botocore.config import Config

from app.config import get_settings
from app.schemas.admin import UploadUrlRequest, UploadUrlResponse

_SAFE = re.compile(r"[^a-zA-Z0-9._-]+")


def _client():
    s = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=s.s3_endpoint_url,
        region_name=s.s3_region,
        aws_access_key_id=s.s3_access_key_id,
        aws_secret_access_key=s.s3_secret_access_key,
        config=Config(signature_version="s3v4"),
    )


def create_upload_url(req: UploadUrlRequest) -> UploadUrlResponse:
    s = get_settings()
    folder = "videos" if req.content_type.startswith("video/") else "images"
    key = f"exercises/{folder}/{uuid.uuid4().hex}-{_SAFE.sub('-', req.filename)[:80]}"
    url = _client().generate_presigned_url(
        "put_object",
        Params={"Bucket": s.s3_bucket, "Key": key, "ContentType": req.content_type},
        ExpiresIn=s.upload_url_ttl_seconds,
    )
    return UploadUrlResponse(
        upload_url=url,
        public_url=f"{s.media_public_base_url.rstrip('/')}/{key}",
        key=key,
        expires_in=s.upload_url_ttl_seconds,
    )
