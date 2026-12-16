"""S3/R2 storage backend against a mocked S3 (moto)."""
import pytest

moto = pytest.importorskip("moto")


def test_s3_roundtrip(monkeypatch):
    from moto import mock_aws

    from app.config import settings
    from app.services import storage

    with mock_aws():
        import boto3

        boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="smarthire-test")
        monkeypatch.setattr(settings, "storage_backend", "s3")
        monkeypatch.setattr(settings, "s3_bucket", "smarthire-test")
        monkeypatch.setattr(settings, "s3_region", "us-east-1")
        monkeypatch.setattr(settings, "s3_endpoint_url", None)
        monkeypatch.setattr(settings, "s3_access_key_id", "test")
        monkeypatch.setattr(settings, "s3_secret_access_key", "test")
        monkeypatch.setattr(storage, "_s3", None)
        assert storage.check() == "s3"
        storage.save("resumes/1/a.pdf", b"%PDF-1.4 data", "application/pdf")
        storage.save("resumes/1/b.pdf", b"%PDF-1.4 more", "application/pdf")
        assert storage.exists("resumes/1/a.pdf")
        with storage.as_local_file("resumes/1/a.pdf", ".pdf") as path:
            assert open(path, "rb").read().startswith(b"%PDF")
        storage.delete_prefix("resumes/1/")
        assert not storage.exists("resumes/1/a.pdf") and not storage.exists("resumes/1/b.pdf")
        monkeypatch.setattr(storage, "_s3", None)
