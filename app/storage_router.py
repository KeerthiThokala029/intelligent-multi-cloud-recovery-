
"""Route backup and recovery operations across multiple cloud providers."""

import json
import os
import shutil
import tempfile
from pathlib import Path

from app.active_cloud import get_active_cloud
from app.cloud_manager import create_backup, calculate_checksum
from app.recovery import restore_backup
from app.storage_adapters.factory import get_storage_adapter


PROJECT_ROOT = Path(__file__).resolve().parent.parent
REMOTE_HISTORY_PATH = PROJECT_ROOT / "data" / "remote_backup_history.jsonl"

SUPPORTED_CLOUDS = {"Cloud A", "Cloud B"}


def _validate_cloud(cloud_name: str) -> None:
    """Validate the requested cloud name."""
    if cloud_name not in SUPPORTED_CLOUDS:
        raise ValueError(
            f"Unsupported cloud: {cloud_name}. "
            f"Choose one of {sorted(SUPPORTED_CLOUDS)}."
        )


def _remote_storage_enabled() -> bool:
    """Check whether remote cloud storage integration is enabled."""
    return os.getenv(
        "MULTICLOUD_REMOTE_STORAGE_ENABLED", "false"
    ).strip().lower() in {"true", "1", "yes"}


def _register_remote_backup(record: dict) -> None:
    """Persist the remote object location for future recovery."""
    REMOTE_HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)

    with REMOTE_HISTORY_PATH.open("a", encoding="utf-8") as history:
        history.write(json.dumps(record) + "\n")


def _get_latest_remote_backup(cloud_name: str, file_id: str) -> dict:
    """Find the latest successful remote backup."""
    if not REMOTE_HISTORY_PATH.is_file():
        raise FileNotFoundError("Remote backup history does not exist.")

    matching_records = []

    with REMOTE_HISTORY_PATH.open("r", encoding="utf-8") as history:
        for line in history:
            if not line.strip():
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue

            if (
                record.get("file_id") == file_id
                and record.get("cloud_name") == cloud_name
                and record.get("status") == "SUCCESS"
                and record.get("object_key")
                and record.get("checksum_sha256")
            ):
                matching_records.append(record)

    if not matching_records:
        raise FileNotFoundError(
            f"No successful remote backup found for {file_id} in {cloud_name}."
        )

    return max(
        matching_records,
        key=lambda item: item.get("created_at", ""),
    )


def _restore_remote_backup(
    cloud_name: str,
    file_id: str,
    destination_path: str | Path,
) -> dict:
    """Download, verify, and restore a remote backup without overwriting."""
    destination = Path(destination_path)

    if destination.exists():
        raise FileExistsError(
            f"Destination already exists: {destination}"
        )

    remote_record = _get_latest_remote_backup(
        cloud_name=cloud_name,
        file_id=file_id,
    )

    expected_checksum = remote_record["checksum_sha256"]
    object_key = remote_record["object_key"]

    adapter = get_storage_adapter(cloud_name)

    if not adapter.object_exists(object_key):
        raise FileNotFoundError(
            f"Remote object does not exist: {object_key}"
        )

    destination.parent.mkdir(parents=True, exist_ok=True)

    temporary_root = PROJECT_ROOT / "data"
    temporary_root.mkdir(parents=True, exist_ok=True)

    temporary_restore = None

    try:
        with tempfile.TemporaryDirectory(
            prefix="multicloud_remote_restore_",
            dir=str(temporary_root),
        ) as temporary_directory:

            downloaded_file = (
                Path(temporary_directory) / "remote_backup_download"
            )

            download_result = adapter.download_file(
                object_key=object_key,
                destination_path=str(downloaded_file),
            )

            if not downloaded_file.is_file():
                raise FileNotFoundError(
                    "The cloud adapter did not create the downloaded file."
                )

            downloaded_checksum = calculate_checksum(downloaded_file)

            if downloaded_checksum != expected_checksum:
                raise ValueError(
                    "Remote backup integrity check failed: "
                    "SHA-256 checksum mismatch."
                )

            adapter_checksum = (
                download_result.get("checksum_sha256")
                if isinstance(download_result, dict)
                else None
            )

            if (
                adapter_checksum is not None
                and adapter_checksum != expected_checksum
            ):
                raise ValueError(
                    "Cloud adapter reported a different checksum."
                )

            with tempfile.NamedTemporaryFile(
                dir=str(destination.parent),
                prefix=f".{destination.name}.restore_",
                delete=False,
            ) as temp_file:
                temporary_restore = Path(temp_file.name)

            shutil.copy2(downloaded_file, temporary_restore)

            restored_checksum = calculate_checksum(temporary_restore)

            if restored_checksum != expected_checksum:
                raise ValueError("Restored file checksum mismatch.")

            # Atomic creation; fails safely if destination already exists.
            os.link(temporary_restore, destination)

        return {
            "status": "success",
            "cloud_name": cloud_name,
            "file_id": file_id,
            "backup_path": object_key,
            "restored_path": str(destination),
            "sha256": restored_checksum,
            "provider": remote_record.get("provider"),
            "source": "REMOTE",
            "message": (
                "Remote backup downloaded, integrity verified, "
                "and restored successfully."
            ),
        }

    finally:
        if temporary_restore is not None:
            temporary_restore.unlink(missing_ok=True)


def write_to_cloud(
    source_path: str | Path,
    cloud_name: str,
    file_id: str | None = None,
) -> dict:
    """Create a backup in a specifically selected cloud.

    The backup is stored locally first. If remote storage is enabled,
    it is also uploaded and verified using the selected cloud adapter.
    """
    _validate_cloud(cloud_name)

    result = create_backup(
        source_path=source_path,
        cloud_name=cloud_name,
        file_id=file_id,
    )

    response = {
        "status": "success",
        "operation": "WRITE",
        "active_cloud": cloud_name,
        "cloud_name": cloud_name,
        "file_id": result["file_id"],
        "backup_path": result["backup_path"],
        "checksum_sha256": result["checksum_sha256"],
        "message": f"Data successfully stored in {cloud_name}.",
        "backup_record": result,
    }

    if not _remote_storage_enabled():
        response["remote_storage"] = {
            "enabled": False,
            "message": "Remote storage integration is disabled.",
        }
        return response

    backup_path = Path(result["backup_path"])
    object_key = f"backups/{result['file_id']}/{backup_path.name}"

    adapter = get_storage_adapter(cloud_name)

    upload_result = adapter.upload_file(
        local_path=str(backup_path),
        object_key=object_key,
    )

    uploaded_checksum = upload_result.get("checksum_sha256")

    if uploaded_checksum != result["checksum_sha256"]:
        raise ValueError(
            "Remote upload verification failed: "
            "SHA-256 checksum mismatch."
        )

    remote_record = {
        "file_id": result["file_id"],
        "cloud_name": cloud_name,
        "provider": upload_result["provider"],
        "object_key": object_key,
        "backup_path": str(backup_path.resolve()),
        "checksum_sha256": result["checksum_sha256"],
        "created_at": result["created_at"],
        "size_bytes": result["size_bytes"],
        "status": "SUCCESS",
    }

    _register_remote_backup(remote_record)

    response["remote_storage"] = {
        "enabled": True,
        "status": "success",
        "provider": upload_result["provider"],
        "object_key": object_key,
        "checksum_sha256": uploaded_checksum,
        "size_bytes": upload_result["size_bytes"],
    }

    response["message"] = (
        f"Data successfully backed up locally and uploaded "
        f"to {upload_result['provider']}."
    )

    return response


def write_to_active_cloud(
    source_path: str | Path,
    file_id: str | None = None,
) -> dict:
    """Create a backup in whichever cloud is currently active."""
    active_cloud = get_active_cloud()

    return write_to_cloud(
        source_path=source_path,
        cloud_name=active_cloud,
        file_id=file_id,
    )


def read_from_cloud(
    cloud_name: str,
    file_id: str,
    destination_path: str | Path,
) -> dict:
    """Restore from a specified cloud, using remote storage as fallback."""
    _validate_cloud(cloud_name)

    try:
        result = restore_backup(
            cloud_name=cloud_name,
            file_id=file_id,
            destination_path=str(destination_path),
        )

        result["source"] = "LOCAL"

    except FileNotFoundError as local_error:
        if not _remote_storage_enabled():
            raise

        try:
            result = _restore_remote_backup(
                cloud_name=cloud_name,
                file_id=file_id,
                destination_path=destination_path,
            )

        except FileNotFoundError as remote_error:
            raise FileNotFoundError(
                f"Local backup unavailable: {local_error} "
                f"Remote recovery unavailable: {remote_error}"
            ) from remote_error

    return {
        "status": "success",
        "operation": "READ",
        "active_cloud": cloud_name,
        "cloud_name": cloud_name,
        "file_id": file_id,
        "restored_path": result["restored_path"],
        "sha256": result["sha256"],
        "source": result.get("source", "LOCAL"),
        "provider": result.get("provider"),
        "message": (
            f"Data successfully recovered from "
            f"{result.get('source', 'LOCAL')} storage in {cloud_name}."
        ),
        "restore_record": result,
    }


def read_from_active_cloud(
    file_id: str,
    destination_path: str | Path,
) -> dict:
    """Restore from the currently active cloud."""
    active_cloud = get_active_cloud()

    return read_from_cloud(
        cloud_name=active_cloud,
        file_id=file_id,
        destination_path=destination_path,
    )
