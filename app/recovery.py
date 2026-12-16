
from pathlib import Path
import os
import shutil
import tempfile

from app.cloud_manager import calculate_checksum, list_backups


def restore_backup(
    cloud_name: str,
    file_id: str,
    destination_path: str,
    backup_path: str | None = None,
) -> dict:
    """
    Restore a registered backup after verifying its SHA-256 checksum.

    Restores the latest backup by default and never overwrites an
    existing destination file.
    """
    allowed_clouds = {"Cloud A", "Cloud B"}

    if cloud_name not in allowed_clouds:
        raise ValueError(
            "Unknown cloud. Use 'Cloud A' or 'Cloud B'."
        )

    destination = Path(destination_path)

    if destination.exists():
        raise FileExistsError(
            f"Destination already exists: {destination}"
        )

    backups = list_backups(
        cloud_name=cloud_name,
        file_id=file_id,
    )

    if not backups:
        raise FileNotFoundError(
            f"No backups found for {file_id} in {cloud_name}."
        )

    if backup_path is None:
        backup_record = backups[0]
    else:
        requested_path = Path(backup_path).resolve()

        matching_records = [
            record
            for record in backups
            if Path(record["backup_path"]).resolve() == requested_path
        ]

        if not matching_records:
            raise ValueError(
                "The specified backup is not registered "
                "for this cloud and file ID."
            )

        backup_record = matching_records[0]

    source = Path(backup_record["backup_path"])

    # Support the current field name and older history records.
    expected_checksum = (
        backup_record.get("checksum_sha256")
        or backup_record.get("sha256")
    )

    if not source.is_file():
        raise FileNotFoundError(
            f"Backup file not found: {source}"
        )

    if not expected_checksum:
        raise ValueError(
            "Backup checksum is missing; restoration aborted."
        )

    actual_checksum = calculate_checksum(source)

    if actual_checksum != expected_checksum:
        raise ValueError(
            "Backup integrity check failed. "
            "The backup may have been modified."
        )

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None

    try:
        # Create a temporary file in the destination directory.
        with tempfile.NamedTemporaryFile(
            dir=destination.parent,
            prefix=f".{destination.name}.restore_",
            delete=False,
        ) as temp_file:
            temporary_path = Path(temp_file.name)

        shutil.copy2(source, temporary_path)

        restored_checksum = calculate_checksum(temporary_path)

        if restored_checksum != expected_checksum:
            raise ValueError(
                "Restored file checksum mismatch."
            )

        # Atomically create the destination without overwriting
        # an existing file. The temporary file is on the same volume.
        os.link(temporary_path, destination)

    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

    return {
        "status": "success",
        "cloud_name": cloud_name,
        "file_id": file_id,
        "backup_path": str(source),
        "restored_path": str(destination),
        "sha256": restored_checksum,
        "message": "File restored and integrity verified successfully.",
    }
