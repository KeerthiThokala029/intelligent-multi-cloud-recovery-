
import hashlib
import json
import shutil
from datetime import datetime, timezone, timedelta
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKUP_ROOT = PROJECT_ROOT / "backups"
HISTORY_FILENAME = "backup_history.jsonl"

ALLOWED_CLOUDS = {
    "Cloud A": "cloud_a",
    "Cloud B": "cloud_b",
}


def calculate_checksum(file_path: str | Path) -> str:
    """Calculate the SHA-256 checksum of a file."""
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    sha256 = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


def _validate_file_id(file_id: str) -> None:
    """Reject empty or unsafe file IDs."""
    if (
        not isinstance(file_id, str)
        or not file_id.strip()
        or file_id in {".", ".."}
        or Path(file_id).name != file_id
        or "/" in file_id
        or "\\" in file_id
    ):
        raise ValueError("file_id must be a safe folder name.")


def create_backup(
    source_path: str | Path,
    cloud_name: str = "Cloud A",
    file_id: str | None = None,
) -> dict:
    """
    Create and verify a timestamped backup in Cloud A or Cloud B.

    Every backup version is preserved with a unique filename.
    The original file is never modified.
    """
    if cloud_name not in ALLOWED_CLOUDS:
        raise ValueError(
            "cloud_name must be 'Cloud A' or 'Cloud B'."
        )

    source = Path(source_path)

    if not source.is_file():
        raise FileNotFoundError(
            f"Source file not found: {source}"
        )

    if file_id is None:
        file_id = source.stem

    _validate_file_id(file_id)

    cloud_folder = ALLOWED_CLOUDS[cloud_name]
    backup_directory = BACKUP_ROOT / cloud_folder / file_id
    backup_directory.mkdir(parents=True, exist_ok=True)

    # Windows clocks can occasionally return the same timestamp
    # for consecutive calls. Advance the timestamp until the name
    # is unique, preventing a newer backup from overwriting an older one.
    timestamp = datetime.now(timezone.utc)

    while True:
        timestamp_text = timestamp.strftime(
            "%Y%m%dT%H%M%S%fZ"
        )
        backup_filename = f"{timestamp_text}_{source.name}"
        destination = backup_directory / backup_filename

        if not destination.exists():
            break

        timestamp += timedelta(microseconds=1)

    shutil.copy2(source, destination)

    source_checksum = calculate_checksum(source)
    backup_checksum = calculate_checksum(destination)

    if source_checksum != backup_checksum:
        destination.unlink(missing_ok=True)
        raise ValueError(
            "Backup verification failed: checksum mismatch."
        )

    created_at = timestamp.isoformat()

    record = {
        "file_id": file_id,
        "original_path": str(source.resolve()),
        "cloud_name": cloud_name,
        "backup_path": str(destination.resolve()),
        "checksum_sha256": backup_checksum,
        "created_at": created_at,
        "size_bytes": destination.stat().st_size,
        "status": "SUCCESS",
    }

    # Keep a persistent history of successful backups.
    history_path = BACKUP_ROOT / HISTORY_FILENAME
    history_path.parent.mkdir(parents=True, exist_ok=True)

    with history_path.open("a", encoding="utf-8") as history_file:
        history_file.write(json.dumps(record) + "\n")

    return record


def list_backups(
    cloud_name: str = "Cloud A",
    file_id: str | None = None,
) -> list[dict]:
    """List registered backups, newest first."""
    if cloud_name not in ALLOWED_CLOUDS:
        raise ValueError(
            "cloud_name must be 'Cloud A' or 'Cloud B'."
        )

    history_path = BACKUP_ROOT / HISTORY_FILENAME

    if not history_path.is_file():
        return []

    records = []

    with history_path.open("r", encoding="utf-8") as history_file:
        for line in history_file:
            if not line.strip():
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                # Ignore incomplete or malformed history entries.
                continue

            if record.get("cloud_name") != cloud_name:
                continue

            if file_id is not None and record.get("file_id") != file_id:
                continue

            # Only list backups whose files still exist.
            backup_path = Path(record.get("backup_path", ""))

            if backup_path.is_file():
                records.append(record)

    # The timestamp is the first part of each backup filename.
    # Fixed-width UTC timestamps sort chronologically as strings.
    return sorted(
        records,
        key=lambda item: Path(item["backup_path"]).name.split("_", 1)[0],
        reverse=True,
    )
