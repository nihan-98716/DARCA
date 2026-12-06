"""
DARC-X Cloud-Ready Storage & WORM Witness Abstraction
Supports local filesystem storage (default) and AWS S3 (SSE-KMS + Object Lock WORM
+ Presigned Uploads) when DARCA_STORAGE_BACKEND=s3 is configured.
"""
import os
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, List


class StorageBackend:
    def save_evidence(self, key: str, data: bytes) -> str:
        raise NotImplementedError

    def read_evidence(self, key: str) -> Optional[bytes]:
        raise NotImplementedError

    def delete_evidence(self, key: str) -> None:
        raise NotImplementedError

    def list_evidence_keys(self, prefix: str = "") -> List[str]:
        raise NotImplementedError

    def save_worm_checkpoint(self, key: str, data: bytes) -> str:
        raise NotImplementedError

    def generate_presigned_upload_url(self, key: str, content_type: str = "application/octet-stream", expires_in: int = 900) -> Dict[str, Any]:
        raise NotImplementedError


class LocalStorageBackend(StorageBackend):
    def __init__(self, upload_dir: str, checkpoint_dir: str):
        self.upload_dir = upload_dir
        self.checkpoint_dir = checkpoint_dir
        os.makedirs(self.upload_dir, exist_ok=True)
        os.makedirs(self.checkpoint_dir, exist_ok=True)

    def save_evidence(self, key: str, data: bytes) -> str:
        safe_key = os.path.basename(key)
        path = os.path.join(self.upload_dir, safe_key)
        with open(path, "wb") as f:
            f.write(data)
        return safe_key

    def read_evidence(self, key: str) -> Optional[bytes]:
        if not key:
            return None
        path = os.path.join(self.upload_dir, os.path.basename(key))
        if not os.path.exists(path):
            return None
        with open(path, "rb") as f:
            return f.read()

    def delete_evidence(self, key: str) -> None:
        if not key:
            return
        path = os.path.join(self.upload_dir, os.path.basename(key))
        if os.path.isfile(path):
            try:
                os.remove(path)
            except OSError:
                pass

    def list_evidence_keys(self, prefix: str = "") -> List[str]:
        if not os.path.exists(self.upload_dir):
            return []
        return [
            f for f in os.listdir(self.upload_dir)
            if f.startswith(prefix) and os.path.isfile(os.path.join(self.upload_dir, f))
        ]

    def save_worm_checkpoint(self, key: str, data: bytes) -> str:
        path = os.path.join(self.checkpoint_dir, os.path.basename(key))
        with open(path, "wb") as f:
            f.write(data)
        return path

    def generate_presigned_upload_url(self, key: str, content_type: str = "application/octet-stream", expires_in: int = 900) -> Dict[str, Any]:
        return {
            "backend": "local",
            "upload_url": "/api/files/upload",
            "storage_key": os.path.basename(key),
            "expires_in": expires_in,
            "method": "POST",
        }


class S3StorageBackend(StorageBackend):
    """Cloud S3 backend with SSE-KMS for evidence and Object Lock COMPLIANCE for checkpoints."""

    def __init__(self, evidence_bucket: str, worm_bucket: Optional[str] = None, kms_key_id: Optional[str] = None):
        import boto3
        from botocore.config import Config
        region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "ap-southeast-2"
        self.s3 = boto3.client(
            "s3",
            region_name=region,
            config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
        )
        self.evidence_bucket = evidence_bucket
        self.worm_bucket = worm_bucket or evidence_bucket
        self.kms_key_id = kms_key_id

    def save_evidence(self, key: str, data: bytes) -> str:
        kwargs = {"Bucket": self.evidence_bucket, "Key": key, "Body": data}
        if self.kms_key_id:
            kwargs["ServerSideEncryption"] = "aws:kms"
            kwargs["SSEKMSKeyId"] = self.kms_key_id
        else:
            kwargs["ServerSideEncryption"] = "AES256"
        self.s3.put_object(**kwargs)
        return key

    def read_evidence(self, key: str) -> Optional[bytes]:
        if not key:
            return None
        try:
            resp = self.s3.get_object(Bucket=self.evidence_bucket, Key=key)
            return resp["Body"].read()
        except Exception:
            return None

    def delete_evidence(self, key: str) -> None:
        if not key:
            return
        try:
            self.s3.delete_object(Bucket=self.evidence_bucket, Key=key)
        except Exception:
            pass

    def list_evidence_keys(self, prefix: str = "") -> List[str]:
        keys = []
        paginator = self.s3.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.evidence_bucket, Prefix=prefix):
            for obj in page.get("Contents", []):
                keys.append(obj["Key"])
        return keys

    def save_worm_checkpoint(self, key: str, data: bytes) -> str:
        retain_until = datetime.now(timezone.utc) + timedelta(days=365)
        self.s3.put_object(
            Bucket=self.worm_bucket,
            Key=f"checkpoints/{os.path.basename(key)}",
            Body=data,
            ObjectLockMode="COMPLIANCE",
            ObjectLockRetainUntilDate=retain_until,
        )
        return f"s3://{self.worm_bucket}/checkpoints/{os.path.basename(key)}"

    def generate_presigned_upload_url(self, key: str, content_type: str = "application/octet-stream", expires_in: int = 900) -> Dict[str, Any]:
        url = self.s3.generate_presigned_url(
            "put_object",
            Params={"Bucket": self.evidence_bucket, "Key": key, "ContentType": content_type},
            ExpiresIn=expires_in,
        )
        return {
            "backend": "s3",
            "upload_url": url,
            "storage_key": key,
            "expires_in": expires_in,
            "method": "PUT",
        }


def get_storage_backend(upload_dir: str, checkpoint_dir: str) -> StorageBackend:
    backend_type = os.environ.get("DARCA_STORAGE_BACKEND", "").lower()
    bucket = os.environ.get("DARCA_S3_BUCKET") or os.environ.get("DARCA_S3_EVIDENCE_BUCKET")
    if backend_type == "s3" or (not backend_type and bucket):
        if not bucket:
            raise RuntimeError("DARCA_S3_BUCKET or DARCA_S3_EVIDENCE_BUCKET must be set when using S3 storage")
        return S3StorageBackend(
            evidence_bucket=bucket,
            worm_bucket=os.environ.get("DARCA_WORM_BUCKET") or os.environ.get("DARCA_CHECKPOINT_BUCKET"),
            kms_key_id=os.environ.get("DARCA_KMS_KEY_ID") or os.environ.get("DARCA_EVIDENCE_KMS_KEY_ID"),
        )
    return LocalStorageBackend(upload_dir=upload_dir, checkpoint_dir=checkpoint_dir)
