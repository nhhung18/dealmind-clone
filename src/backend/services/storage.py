"""Object storage MinIO cho mọi file người dùng tải lên: tài liệu đã duyệt, file gốc, ghi âm.

Code nghiệp vụ chỉ làm việc với khoá object (`uploads/<tenant>/<id>.md`). Khoá luôn bắt đầu bằng
một tiền tố quản lý và hash tenant, nên một khoá không thể trỏ sang dữ liệu tenant khác.
"""

import hashlib
import io
import logging
import re
from datetime import UTC, datetime, timedelta
from functools import lru_cache

from backend.config import get_settings

PREFIXES = ("uploads", "originals", "staging", "audio", "vision")
KEY_RE = re.compile(r"^(?:uploads|originals|staging|audio|vision)/[0-9a-f]{64}/[A-Za-z0-9._/-]{1,200}$")
logger = logging.getLogger(__name__)


class ObjectNotFoundError(Exception):
    pass


class StorageUnavailableError(Exception):
    """Không đọc/ghi được MinIO (tắt, sai khoá, hết dung lượng...)."""


def tenant_hash(tenant_id: str) -> str:
    return hashlib.sha256(tenant_id.encode()).hexdigest()


def key_for(prefix: str, tenant_id: str, name: str) -> str:
    return _check(f"{prefix}/{tenant_hash(tenant_id)}/{name}")


def _check(key: str) -> str:
    if not KEY_RE.fullmatch(key) or ".." in key or "//" in key:
        raise ValueError("Khoá lưu trữ không hợp lệ")
    return key


def managed_key(source_path: str | None) -> str | None:
    """Khoá object nếu `source_path` là file trong MinIO; None với file mẫu trong repo (ingest bằng CLI)."""
    try:
        return _check(source_path) if source_path else None
    except ValueError:
        return None


class MinioStorage:
    def __init__(self, endpoint: str, access_key: str, secret_key: str, bucket: str, *,
                 secure: bool = False, region: str = ""):
        import certifi
        import urllib3
        from minio import Minio

        self.bucket = bucket
        # Mặc định của SDK thử lại 5 lần có backoff: MinIO tắt thì một request treo rất lâu.
        http = urllib3.PoolManager(
            timeout=urllib3.Timeout(connect=3, read=60), cert_reqs="CERT_REQUIRED", ca_certs=certifi.where(),
            retries=urllib3.Retry(total=2, backoff_factor=0.2, status_forcelist=[500, 502, 503, 504]))
        self.client = Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure,
                            region=region or None, http_client=http)

    def _call(self, action, *args, **kwargs):
        import urllib3
        from minio.error import MinioException, S3Error

        try:
            return action(*args, **kwargs)
        except S3Error as exc:
            if exc.code in ("NoSuchKey", "NoSuchObject"):
                raise ObjectNotFoundError(args[1] if len(args) > 1 else "") from exc
            raise StorageUnavailableError(exc.code) from exc
        except (MinioException, urllib3.exceptions.HTTPError, OSError, ValueError) as exc:
            raise StorageUnavailableError(type(exc).__name__) from exc

    def ensure_ready(self) -> None:
        if not self._call(self.client.bucket_exists, self.bucket):
            self._call(self.client.make_bucket, self.bucket)

    def is_ready(self) -> bool:
        return bool(self._call(self.client.bucket_exists, self.bucket))

    def put(self, key: str, data: bytes, content_type: str) -> None:
        from backend.services.platform_usage import storage_write
        with storage_write(self, _check(key), len(data)):
            self._call(self.client.put_object, self.bucket, key, io.BytesIO(data), len(data), content_type=content_type)

    def tenant_objects(self, tenant_id: str):
        objects = []
        for prefix in PREFIXES:
            scoped = f"{prefix}/{tenant_hash(tenant_id)}/"
            objects.extend(self._call(lambda p=scoped: list(self.client.list_objects(self.bucket, prefix=p, recursive=True))))
        return objects

    def get(self, key: str) -> bytes:
        response = self._call(self.client.get_object, self.bucket, _check(key))
        try:
            return response.read()
        finally:
            response.close()
            response.release_conn()

    def delete(self, key: str) -> None:
        self._call(self.client.remove_object, self.bucket, _check(key))

    def prune(self, prefix: str, older_than: timedelta) -> int:
        if prefix not in PREFIXES:
            raise ValueError("Tiền tố lưu trữ không hợp lệ")
        cutoff = datetime.now(UTC) - older_than
        old = [o.object_name for o in self._call(self.client.list_objects, self.bucket, prefix=prefix + "/",
                                                  recursive=True)
               if o.last_modified and o.last_modified < cutoff]
        for name in old:
            self._call(self.client.remove_object, self.bucket, name)
        return len(old)


@lru_cache
def get_storage() -> MinioStorage:
    settings = get_settings()
    return MinioStorage(settings.minio_endpoint, settings.minio_access_key, settings.minio_secret_key,
                        settings.minio_bucket, secure=settings.minio_secure, region=settings.minio_region)


def delete_quietly(*keys: str | None) -> None:
    """Dọn object sau khi bản ghi DB đã xoá; lỗi MinIO chỉ ghi log, không làm hỏng thao tác chính."""
    for key in keys:
        if not key:
            continue
        try:
            get_storage().delete(key)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Storage cleanup failed for %s (%s)", key.split("/", 1)[0], type(exc).__name__)
