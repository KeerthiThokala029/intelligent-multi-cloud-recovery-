
import hashlib
import uuid

import pytest

from app.storage_adapters.azure_adapter import AzureBlobAdapter
from app.storage_adapters.s3_adapter import S3Adapter


def calculate_sha256(file_path):
    with open(file_path, "rb") as file:
        return hashlib.sha256(file.read()).hexdigest()


@pytest.mark.parametrize(
    "adapter_class",
    [AzureBlobAdapter, S3Adapter],
    ids=["Azure-Azurite", "AWS-S3-Moto"],
)
def test_cloud_adapter_upload_download(adapter_class, tmp_path):
    adapter = adapter_class()

    source_file = tmp_path / "original.txt"
    downloaded_file = tmp_path / "downloaded.txt"

    test_content = (
        b"Intelligent Multi-Cloud Data Recovery System "
        b"- Adapter Integration Test"
    )
    source_file.write_bytes(test_content)

    object_key = f"integration-tests/{uuid.uuid4().hex}/test.txt"

    try:
        # Upload
        upload_result = adapter.upload_file(
            str(source_file),
            object_key,
        )

        assert adapter.object_exists(object_key)

        # Download
        download_result = adapter.download_file(
            object_key,
            str(downloaded_file),
        )

        assert downloaded_file.exists()
        assert downloaded_file.read_bytes() == test_content

        original_checksum = calculate_sha256(source_file)
        downloaded_checksum = calculate_sha256(downloaded_file)

        assert original_checksum == downloaded_checksum

        print(f"\n{adapter_class.__name__}: Upload successful")
        print(f"{adapter_class.__name__}: Download successful")
        print(f"SHA-256 verified: {original_checksum}")

    finally:
        adapter.delete_object(object_key)
