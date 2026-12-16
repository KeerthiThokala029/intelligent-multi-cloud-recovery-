
import hashlib
import os
from pathlib import Path, PurePosixPath

import boto3
from boto3.s3.transfer import TransferConfig
from botocore.config import Config
from botocore.exceptions import ClientError

from app.storage_adapters.base import StorageAdapter


DOWNLOAD_TEMP_SUFFIX = ".part"

TRANSFER_CONFIG = TransferConfig(
    multipart_threshold=8 * 1024 * 1024,
    multipart_chunksize=8 * 1024 * 1024,
    max_concurrency=2,
    use_threads=True,
)


def calculate_sha256(file_path: str | Path) -> str:
    """Calculate SHA-256 using bounded memory."""
    sha256 = hashlib.sha256()

    with Path(file_path).open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


def validate_object_key(object_key: str) -> str:
    """Validate an S3 object key."""
    if not isinstance(object_key, str) or not object_key.strip():
        raise ValueError("object_key must not be empty.")

    path = PurePosixPath(object_key)

    if path.is_absolute() or ".." in path.parts or "\\" in object_key:
        raise ValueError("Invalid object_key.")

    return object_key


class S3Adapter(StorageAdapter):
    """AWS S3 adapter compatible with Moto."""

    def __init__(
        self,
        bucket_name: str = "multicloud-backups",
        endpoint_url: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
        region_name: str = "us-east-1",
    ):
        if not bucket_name:
            raise ValueError("bucket_name must not be empty.")

        self.bucket_name = bucket_name

        self.client = boto3.client(
            "s3",
            endpoint_url=(
                endpoint_url
                or os.getenv(
                    "AWS_ENDPOINT_URL",
                    "http://127.0.0.1:5000",
                )
            ),
            aws_access_key_id=(
                access_key
                or os.getenv("AWS_ACCESS_KEY_ID", "test")
            ),
            aws_secret_access_key=(
                secret_key
                or os.getenv("AWS_SECRET_ACCESS_KEY", "test")
            ),
            region_name=region_name,
            config=Config(
                s3={"addressing_style": "path"}
            ),
        )

        self._ensure_bucket()

    def _ensure_bucket(self) -> None:
        try:
            self.client.head_bucket(
                Bucket=self.bucket_name
            )
        except ClientError as error:
            code = error.response.get(
                "Error", {}
            ).get("Code", "")

            if code not in {"404", "NoSuchBucket", "NotFound"}:
                raise

            self.client.create_bucket(
                Bucket=self.bucket_name
            )

    def upload_file(
        self,
        local_path: str | Path,
        object_key: str,
    ) -> dict:
        """Upload a file using boto3 managed transfers."""
        source = Path(local_path)
        object_key = validate_object_key(object_key)

        if not source.is_file():
            raise FileNotFoundError(f"File not found: {source}")

        checksum = calculate_sha256(source)

        self.client.upload_file(
            str(source),
            self.bucket_name,
            object_key,
            ExtraArgs={
                "Metadata": {"sha256": checksum}
            },
            Config=TRANSFER_CONFIG,
        )

        return {
            "status": "success",
            "provider": "AWS S3",
            "bucket": self.bucket_name,
            "object_key": object_key,
            "checksum_sha256": checksum,
            "size_bytes": source.stat().st_size,
        }

    def download_file(
        self,
        object_key: str,
        destination_path: str | Path,
    ) -> dict:
        """Download safely using boto3 managed transfers."""
        object_key = validate_object_key(object_key)
        destination = Path(destination_path)

        if not self.object_exists(object_key):
            raise FileNotFoundError(
                f"S3 object not found: {object_key}"
            )

        destination.parent.mkdir(parents=True, exist_ok=True)

        temporary_path = destination.with_name(
            destination.name + DOWNLOAD_TEMP_SUFFIX
        )

        try:
            self.client.download_file(
                self.bucket_name,
                object_key,
                str(temporary_path),
                Config=TRANSFER_CONFIG,
            )

            downloaded_checksum = calculate_sha256(
                temporary_path
            )

            # Compare against the checksum recorded during upload.
            metadata_response = self.client.head_object(
                Bucket=self.bucket_name,
                Key=object_key,
            )

            expected_checksum = (
                metadata_response.get("Metadata", {}).get("sha256")
            )

            if (
                expected_checksum
                and downloaded_checksum != expected_checksum
            ):
                raise ValueError(
                    "S3 download checksum verification failed."
                )

            os.replace(temporary_path, destination)

        except Exception:
            if temporary_path.exists():
                temporary_path.unlink()
            raise

        return {
            "status": "success",
            "provider": "AWS S3",
            "bucket": self.bucket_name,
            "object_key": object_key,
            "destination_path": str(destination.resolve()),
            "checksum_sha256": downloaded_checksum,
            "size_bytes": destination.stat().st_size,
        }

    def object_exists(self, object_key: str) -> bool:
        """Check whether an S3 object exists."""
        object_key = validate_object_key(object_key)

        try:
            self.client.head_object(
                Bucket=self.bucket_name,
                Key=object_key,
            )
            return True
        except ClientError as error:
            code = error.response.get(
                "Error", {}
            ).get("Code", "")

            if code in {"404", "NoSuchKey", "NotFound"}:
                return False

            raise

    def delete_object(self, object_key: str) -> dict:
        """Delete an S3 object."""
        object_key = validate_object_key(object_key)

        if not self.object_exists(object_key):
            return {
                "status": "not_found",
                "provider": "AWS S3",
                "object_key": object_key,
            }

        self.client.delete_object(
            Bucket=self.bucket_name,
            Key=object_key,
        )

        return {
            "status": "success",
            "provider": "AWS S3",
            "object_key": object_key,
        }
