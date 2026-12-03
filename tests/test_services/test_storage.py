import os
from datetime import timedelta
from uuid import uuid4

import pytest

from backend.services import storage
from backend.services.storage import MinioStorage, ObjectNotFoundError


def test_keys_are_tenant_scoped_and_validated():
    key = storage.key_for("uploads", "DEMO", "doc.md")
    assert key == f"uploads/{storage.tenant_hash('DEMO')}/doc.md"
    for name in ("../x.md", "a//b.md", "", "x" * 201, "a b.md"):
        with pytest.raises(ValueError):
            storage.key_for("uploads", "DEMO", name)
    with pytest.raises(ValueError):
        storage.key_for("secrets", "DEMO", "doc.md")
    assert storage.managed_key(key) == key
    for path in ("mock-documents/policy.md", "/app/data/uploads/x.md", f"uploads/{'0' * 64}/../x.md", None):
        assert storage.managed_key(path) is None


@pytest.fixture
def minio_storage():
    """MinIO thật của `docker compose up -d minio`; không chạy thì skip."""
    bucket = "test-" + uuid4().hex[:12]
    store = MinioStorage(os.getenv("MINIO_TEST_ENDPOINT", "127.0.0.1:9000"),
                         os.getenv("MINIO_TEST_ACCESS_KEY", "dealmind"),
                         os.getenv("MINIO_TEST_SECRET_KEY", "dealmind_dev_secret"), bucket)
    try:
        store.ensure_ready()
    except storage.StorageUnavailableError as exc:
        pytest.skip(f"Không dùng được MinIO: {exc}")
    yield store
    for obj in store.client.list_objects(bucket, recursive=True):
        store.client.remove_object(bucket, obj.object_name)
    store.client.remove_bucket(bucket)


def test_minio_round_trip_missing_and_prune(minio_storage):
    key = storage.key_for("audio", "DEMO", "1/2.webm")
    minio_storage.put(key, b"webm-bytes", "audio/webm")
    minio_storage.ensure_ready()  # bucket đã có: không tạo lại
    assert minio_storage.get(key) == b"webm-bytes"
    assert minio_storage.prune("audio", timedelta(days=1)) == 0
    assert minio_storage.prune("audio", timedelta(seconds=-60)) == 1
    with pytest.raises(ObjectNotFoundError):
        minio_storage.get(key)
    minio_storage.delete(key)  # S3 xoá object không tồn tại vẫn thành công


def test_minio_unreachable_is_reported_as_unavailable():
    store = MinioStorage("127.0.0.1:1", "x", "y", "bucket")
    with pytest.raises(storage.StorageUnavailableError):
        store.get(storage.key_for("uploads", "DEMO", "doc.md"))
