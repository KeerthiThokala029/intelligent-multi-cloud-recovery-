
"""Synchronize backups between local and remote cloud storage."""

from __future__ import annotations

import argparse
import json
from typing import Any

from app.cloud_manager import ALLOWED_CLOUDS, create_backup, list_backups
from app.storage_router import (
    _remote_storage_enabled,
    write_to_cloud,
)


def synchronize_backup(
    source_cloud: str,
    target_cloud: str,
    file_id: str,
) -> dict[str, Any]:
    """Synchronize a backup and verify its SHA-256 integrity.

    When remote storage is enabled, the target backup is also uploaded
    to its configured cloud provider and registered for remote recovery.
    """

    # Validate cloud names.
    if source_cloud not in ALLOWED_CLOUDS:
        raise ValueError(f"Unsupported source cloud: {source_cloud}")

    if target_cloud not in ALLOWED_CLOUDS:
        raise ValueError(f"Unsupported target cloud: {target_cloud}")

    if source_cloud == target_cloud:
        raise ValueError("Source cloud and target cloud must be different.")

    if not isinstance(file_id, str) or not file_id.strip():
        raise ValueError("file_id must be a non-empty string.")

    # Find the latest source backup.
    source_backups = list_backups(source_cloud, file_id=file_id)

    if not source_backups:
        return {
            "status": "FAILED",
            "message": f"No registered backup found in {source_cloud}.",
            "file_id": file_id,
            "source_cloud": source_cloud,
            "target_cloud": target_cloud,
        }

    latest_backup = source_backups[0]

    source_path = latest_backup.get("backup_path")
    source_checksum = latest_backup.get("checksum_sha256")

    if not source_path or not source_checksum:
        return {
            "status": "FAILED",
            "message": "The source backup is missing its path or checksum.",
            "file_id": file_id,
            "source_cloud": source_cloud,
            "target_cloud": target_cloud,
        }

    # ---------------------------------------------------------
    # REMOTE SYNCHRONIZATION
    # ---------------------------------------------------------
    if _remote_storage_enabled():
        try:
            remote_result = write_to_cloud(
                source_path=source_path,
                cloud_name=target_cloud,
                file_id=file_id,
            )

        except (OSError, ValueError) as exc:
            return {
                "status": "FAILED",
                "message": f"Remote synchronization failed: {exc}",
                "file_id": file_id,
                "source_cloud": source_cloud,
                "target_cloud": target_cloud,
            }

        target_backup = remote_result.get("backup_record", {})
        target_checksum = target_backup.get("checksum_sha256")
        remote_storage = remote_result.get("remote_storage", {})

        if str(remote_result.get("status", "")).lower() != "success":
            return {
                "status": "FAILED",
                "message": "Target cloud backup creation failed.",
                "file_id": file_id,
                "source_cloud": source_cloud,
                "target_cloud": target_cloud,
                "target_backup": target_backup,
            }

        if not remote_storage.get("enabled"):
            return {
                "status": "FAILED",
                "message": "Remote upload was not enabled for the target backup.",
                "file_id": file_id,
                "source_cloud": source_cloud,
                "target_cloud": target_cloud,
                "target_backup": target_backup,
            }

        if str(remote_storage.get("status", "")).lower() != "success":
            return {
                "status": "FAILED",
                "message": "Remote target upload did not succeed.",
                "file_id": file_id,
                "source_cloud": source_cloud,
                "target_cloud": target_cloud,
                "target_backup": target_backup,
                "remote_storage": remote_storage,
            }

        if (
            not target_checksum
            or target_checksum != source_checksum
            or remote_storage.get("checksum_sha256") != source_checksum
        ):
            return {
                "status": "FAILED",
                "message": (
                    "Checksum mismatch: remote synchronized copy "
                    "failed integrity verification."
                ),
                "file_id": file_id,
                "source_cloud": source_cloud,
                "target_cloud": target_cloud,
                "source_checksum": source_checksum,
                "target_checksum": target_checksum,
                "remote_storage": remote_storage,
                "target_backup": target_backup,
            }

        return {
            "status": "SUCCESS",
            "message": (
                "Backup synchronized to remote cloud storage "
                "and checksum verified."
            ),
            "file_id": file_id,
            "source_cloud": source_cloud,
            "target_cloud": target_cloud,
            "source_checksum": source_checksum,
            "target_checksum": target_checksum,
            "target_backup": target_backup,
            "remote_storage": remote_storage,
        }

    # ---------------------------------------------------------
    # EXISTING LOCAL SYNCHRONIZATION
    # ---------------------------------------------------------
    try:
        target_backup = create_backup(
            source_path,
            cloud_name=target_cloud,
            file_id=file_id,
        )

    except (OSError, ValueError) as exc:
        return {
            "status": "FAILED",
            "message": f"Could not create target backup: {exc}",
            "file_id": file_id,
            "source_cloud": source_cloud,
            "target_cloud": target_cloud,
        }

    target_checksum = target_backup.get("checksum_sha256")

    if str(target_backup.get("status", "")).upper() != "SUCCESS":
        return {
            "status": "FAILED",
            "message": "Target backup creation did not succeed.",
            "file_id": file_id,
            "source_cloud": source_cloud,
            "target_cloud": target_cloud,
            "target_backup": target_backup,
        }

    if not target_checksum or target_checksum != source_checksum:
        return {
            "status": "FAILED",
            "message": (
                "Checksum mismatch: synchronized copy failed "
                "integrity verification."
            ),
            "file_id": file_id,
            "source_cloud": source_cloud,
            "target_cloud": target_cloud,
            "source_checksum": source_checksum,
            "target_checksum": target_checksum,
            "target_backup": target_backup,
        }

    return {
        "status": "SUCCESS",
        "message": "Backup synchronized and checksum verified.",
        "file_id": file_id,
        "source_cloud": source_cloud,
        "target_cloud": target_cloud,
        "source_checksum": source_checksum,
        "target_checksum": target_checksum,
        "target_backup": target_backup,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Synchronize a backup between simulated clouds."
    )

    parser.add_argument(
        "--source",
        default="Cloud A",
        help="Source cloud",
    )

    parser.add_argument(
        "--target",
        default="Cloud B",
        help="Target cloud",
    )

    parser.add_argument(
        "--file-id",
        required=True,
        help="Backup file identifier",
    )

    args = parser.parse_args()

    result = synchronize_backup(
        args.source,
        args.target,
        args.file_id,
    )

    print(json.dumps(result, indent=2, default=str))

    if result["status"] != "SUCCESS":
        raise SystemExit(1)
