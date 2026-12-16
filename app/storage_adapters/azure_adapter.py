
import hashlib
import os
from pathlib import Path, PurePosixPath

from azure.storage.blob import BlobServiceClient
from azure.core.exceptions import ResourceNotFoundError

from app.storage_adapters.base import StorageAdapter


DEFAULT_CONNECTION_STRING = "UseDevelopmentStorage=true"
DEFAULT_CONTAINER = "multicloud-backups"
DEFAULT_API_VERSION = "2024-11-04"
DOWNLOAD_CHUNK_SIZE = 8 * 1024 * 1024  # 8 MB


def calculate_sha256(file_path: str | Path) -> str:
    """Calculate SHA-256 without loading the entire file into memory."""
    sha256 = hashlib.sha256()

    with Path(file_path).open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


def validate_object_key(object_key: str) -> str:
    """Validate the remote object key."""
    if not isinstance(object_key, str) or not object_key.strip():
        raise ValueError("object_key must not be empty.")

    path = PurePosixPath(object_key)

    if path.is_absolute() or ".." in path.parts or "\\" in object_key:
        raise ValueError("Invalid object_key.")

    return object_key


class AzureBlobAdapter(StorageAdapter):
    """Azure Blob Storage adapter compatible with Azurite."""

    def __init__(
        self,
        connection_string: str | None = None,
        container_name: str = DEFAULT_CONTAINER,
        api_version: str = DEFAULT_API_VERSION,
    ):
        if not container_name:
            raise ValueError("container_name must not be empty.")

        connection_string = (
            connection_string
            or os.getenv(
                "AZURE_STORAGE_CONNECTION_STRING",
                DEFAULT_CONNECTION_STRING,
            )
        )

        self.service = BlobServiceClient.from_connection_string(
            connection_string,
            api_version=api_version,
        )

        self.container = self.service.get_container_client(
            container_name
        )

        if not self.container.exists():
            self.container.create_container()

    def upload_file(
        self,
        local_path: str | Path,
        object_key: str,
    ) -> dict:
        """Upload a file and record its SHA-256 checksum."""
        source = Path(local_path)
        object_key = validate_object_key(object_key)

        if not source.is_file():
            raise FileNotFoundError(f"File not found: {source}")

        checksum = calculate_sha256(source)

        with source.open("rb") as file:
            self.container.upload_blob(
                name=object_key,
                data=file,
                overwrite=True,
                metadata={"sha256": checksum},
            )

        return {
            "status": "success",
            "provider": "Azure Blob Storage",
            "object_key": object_key,
            "checksum_sha256": checksum,
            "size_bytes": source.stat().st_size,
        }

    def download_file(
        self,
        object_key: str,
        destination_path: str | Path,
    ) -> dict:
        """Download a blob in chunks instead of loading it all into memory."""
        object_key = validate_object_key(object_key)
        destination = Path(destination_path)

        blob = self.container.get_blob_client(object_key)

        if not blob.exists():
            raise FileNotFoundError(
                f"Azure blob not found: {object_key}"
            )

        destination.parent.mkdir(parents=True, exist_ok=True)

        # Write to a temporary file first so incomplete downloads
        # do not replace an existing destination.
        temporary_path = destination.with_name(
            destination.name + ".part"
        )

        try:
            downloader = blob.download_blob(
                max_concurrency=1
            )

            with temporary_path.open("wb") as file:
                for chunk in downloader.chunks():
                    file.write(chunk)

                file.flush()
                os.fsync(file.fileno())

            # Replace the destination only after the download succeeds.
            os.replace(temporary_path, destination)

        except Exception:
            if temporary_path.exists():
                temporary_path.unlink()
            raise

        checksum = calculate_sha256(destination)

        return {
            "status": "success",
            "provider": "Azure Blob Storage",
            "object_key": object_key,
            "destination_path": str(destination.resolve()),
            "checksum_sha256": checksum,
            "size_bytes": destination.stat().st_size,
        }

    def object_exists(self, object_key: str) -> bool:
        """Check whether a blob exists."""
        object_key = validate_object_key(object_key)

        return self.container.get_blob_client(
            object_key
        ).exists()

    def delete_object(self, object_key: str) -> dict:
        """Delete a blob."""
        object_key = validate_object_key(object_key)

        blob = self.container.get_blob_client(object_key)

        try:
            blob.delete_blob()
        except ResourceNotFoundError:
            return {
                "status": "not_found",
                "provider": "Azure Blob Storage",
                "object_key": object_key,
            }

        return {
            "status": "success",
            "provider": "Azure Blob Storage",
            "object_key": object_key,
        }
