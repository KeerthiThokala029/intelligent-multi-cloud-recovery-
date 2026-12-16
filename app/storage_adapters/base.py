
from abc import ABC, abstractmethod
from pathlib import Path


class StorageAdapter(ABC):
    """Common interface for cloud storage providers."""

    @abstractmethod
    def upload_file(
        self,
        local_path: str | Path,
        object_key: str,
    ) -> dict:
        """Upload a local file to cloud storage."""
        raise NotImplementedError

    @abstractmethod
    def download_file(
        self,
        object_key: str,
        destination_path: str | Path,
    ) -> dict:
        """Download a cloud object to a local file."""
        raise NotImplementedError

    @abstractmethod
    def object_exists(self, object_key: str) -> bool:
        """Check whether an object exists."""
        raise NotImplementedError

    @abstractmethod
    def delete_object(self, object_key: str) -> dict:
        """Delete an object from cloud storage."""
        raise NotImplementedError
