
"""Chunked file ingestion and catalog management for multi-cloud recovery.

Supports Streamlit UploadedFile objects, FastAPI UploadFile.file streams,
and ordinary binary file objects.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, BinaryIO, Iterable


PROJECT_ROOT = Path(__file__).resolve().parent.parent
INGESTION_ROOT = PROJECT_ROOT / "data" / "ingestion"
STAGING_ROOT = INGESTION_ROOT / "staging"
MANIFEST_PATH = INGESTION_ROOT / "manifest.jsonl"

DEFAULT_CHUNK_SIZE = 8 * 1024 * 1024  # 8 MiB


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_filename(filename: str) -> str:
    """Return a safe filename without directory traversal."""
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("filename must be a non-empty string.")

    normalized = filename.replace("\\", "/")
    safe_name = Path(normalized).name.strip()

    if safe_name in {"", ".", ".."} or "\x00" in safe_name:
        raise ValueError("filename is invalid.")

    return safe_name


def _append_manifest(record: dict[str, Any]) -> None:
    """Append an event to the ingestion manifest."""
    INGESTION_ROOT.mkdir(parents=True, exist_ok=True)

    with MANIFEST_PATH.open("a", encoding="utf-8") as manifest:
        manifest.write(
            json.dumps(record, ensure_ascii=False, default=str) + "\n"
        )
        manifest.flush()
        os.fsync(manifest.fileno())


def list_ingested_files() -> list[dict[str, Any]]:
    """Return the latest catalog record for every ingested file."""
    if not MANIFEST_PATH.is_file():
        return []

    latest: dict[str, dict[str, Any]] = {}

    with MANIFEST_PATH.open("r", encoding="utf-8") as manifest:
        for line in manifest:
            if not line.strip():
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue

            if not isinstance(record, dict):
                continue

            file_id = record.get("file_id")

            if file_id:
                latest[file_id] = record

    return sorted(
        latest.values(),
        key=lambda item: item.get("ingested_at", ""),
        reverse=True,
    )


def get_ingested_file(file_id: str) -> dict[str, Any]:
    """Find a catalog entry and verify that its staged path is safe."""
    if not isinstance(file_id, str) or not file_id.strip():
        raise ValueError("file_id must be a non-empty string.")

    for record in list_ingested_files():
        if record.get("file_id") == file_id:
            staged_path = Path(record["staged_path"]).resolve()
            staging_root = STAGING_ROOT.resolve()

            if (
                staged_path == staging_root
                or staging_root not in staged_path.parents
            ):
                raise ValueError(
                    "Catalog contains an invalid staged file path."
                )

            return record

    raise FileNotFoundError(
        f"No ingested file found for file_id: {file_id}"
    )


def ingest_stream(
    stream: BinaryIO,
    filename: str,
    *,
    importance: int = 3,
    changes_per_day: float = 1,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    max_file_size_bytes: int | None = None,
) -> dict[str, Any]:
    """Stream a file to disk while calculating its SHA-256 checksum."""

    if not hasattr(stream, "read") or not callable(stream.read):
        raise TypeError(
            "stream must provide a callable read(size) method."
        )

    if (
        isinstance(importance, bool)
        or not isinstance(importance, int)
        or not 1 <= importance <= 5
    ):
        raise ValueError(
            "importance must be an integer from 1 to 5."
        )

    if (
        isinstance(changes_per_day, bool)
        or not isinstance(changes_per_day, (int, float))
        or (
            isinstance(changes_per_day, float)
            and not math.isfinite(changes_per_day)
        )
        or changes_per_day < 0
    ):
        raise ValueError(
            "changes_per_day must be a finite, non-negative number."
        )

    if (
        isinstance(chunk_size, bool)
        or not isinstance(chunk_size, int)
        or chunk_size <= 0
    ):
        raise ValueError(
            "chunk_size must be a positive integer."
        )

    if max_file_size_bytes is not None and (
        isinstance(max_file_size_bytes, bool)
        or not isinstance(max_file_size_bytes, int)
        or max_file_size_bytes <= 0
    ):
        raise ValueError(
            "max_file_size_bytes must be a positive integer or None."
        )

    safe_name = _safe_filename(filename)

    file_id = str(uuid.uuid4())

    STAGING_ROOT.mkdir(parents=True, exist_ok=True)

    final_path = STAGING_ROOT / f"{file_id}_{safe_name}"
    partial_path = STAGING_ROOT / f".{file_id}.part"

    digest = hashlib.sha256()
    size_bytes = 0

    try:
        with partial_path.open("xb") as destination:

            while True:
                chunk = stream.read(chunk_size)

                if chunk in (b"", None):
                    break

                if not isinstance(
                    chunk, (bytes, bytearray, memoryview)
                ):
                    raise TypeError(
                        "stream.read() must return bytes."
                    )

                chunk = bytes(chunk)
                size_bytes += len(chunk)

                if (
                    max_file_size_bytes is not None
                    and size_bytes > max_file_size_bytes
                ):
                    raise ValueError(
                        "File exceeds the configured limit of "
                        f"{max_file_size_bytes} bytes."
                    )

                digest.update(chunk)
                destination.write(chunk)

            destination.flush()
            os.fsync(destination.fileno())

        # Atomically move the completed file into its final location.
        os.replace(partial_path, final_path)

        record = {
            "event": "INGESTED",
            "file_id": file_id,
            "file_name": safe_name,
            "staged_path": str(final_path.resolve()),
            "size_bytes": size_bytes,
            "size_mb": round(
                size_bytes / (1024 * 1024), 4
            ),
            "sha256": digest.hexdigest(),
            "importance": importance,
            "changes_per_day": float(changes_per_day),
            "ingested_at": _utc_now(),
            "ingestion_status": "STAGED",
            "workflow_status": "NOT_PROCESSED",
        }

        _append_manifest(record)

        return record

    except Exception:
        partial_path.unlink(missing_ok=True)
        final_path.unlink(missing_ok=True)
        raise


def ingest_many(
    files: Iterable[dict[str, Any]],
    *,
    default_importance: int = 3,
    default_changes_per_day: float = 1,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    max_file_size_bytes: int | None = None,
) -> list[dict[str, Any]]:
    """Ingest multiple files without stopping after an individual failure."""

    results: list[dict[str, Any]] = []

    for item in files:
        try:
            if not isinstance(item, dict):
                raise ValueError("Each file entry must be a dictionary.")

            result = ingest_stream(
                item["stream"],
                item["filename"],
                importance=item.get(
                    "importance", default_importance
                ),
                changes_per_day=item.get(
                    "changes_per_day", default_changes_per_day
                ),
                chunk_size=chunk_size,
                max_file_size_bytes=max_file_size_bytes,
            )

            results.append(result)

        except Exception as error:
            filename = (
                item.get("filename", "<unknown>")
                if isinstance(item, dict)
                else "<unknown>"
            )

            results.append({
                "file_name": filename,
                "ingestion_status": "FAILED",
                "error": str(error),
            })

    return results


def process_ingested_file(
    file_id: str,
    *,
    scenario: str = "normal",
    simulate_failover: bool = False,
) -> dict[str, Any]:
    """Process a staged file through the existing multi-cloud workflow."""

    record = get_ingested_file(file_id)

    staged_path = Path(record["staged_path"])

    if not staged_path.is_file():
        raise FileNotFoundError(
            f"Staged data file is missing: {staged_path}"
        )

    try:
        # Reuse the existing backup, monitoring and recovery workflow.
        from app.main import run_system

        workflow_result = run_system(
            scenario=scenario,
            file_path=str(staged_path),
            importance=int(record["importance"]),
            changes_per_day=float(record["changes_per_day"]),
            file_id=file_id,
            simulate_failover=simulate_failover,
        )

        backup = workflow_result.get("backup", {})

        updated = {
            **record,
            "event": "WORKFLOW_PROCESSED",
            "workflow_status": str(
                backup.get("status", "UNKNOWN")
            ).upper(),
            "backup_destination_cloud": workflow_result.get(
                "backup_destination_cloud"
            ),
            "backup_status": backup.get("status", "UNKNOWN"),
            "synchronization_status": (
                workflow_result.get(
                    "synchronization", {}
                ).get("status", "UNKNOWN")
            ),
            "failover_status": (
                workflow_result.get(
                    "failover", {}
                ).get("status", "UNKNOWN")
            ),
            "processed_at": _utc_now(),
        }

        _append_manifest(updated)

        return {
            "ingestion": record,
            "workflow": workflow_result,
            "catalog": updated,
        }

    except Exception as error:
        failed = {
            **record,
            "event": "WORKFLOW_FAILED",
            "workflow_status": "FAILED",
            "workflow_error": str(error),
            "processed_at": _utc_now(),
        }

        _append_manifest(failed)
        raise

def process_ingested_many(
    file_ids: Iterable[str],
    *,
    scenario: str = "normal",
    simulate_failover: bool = False,
) -> list[dict[str, Any]]:
    """Process multiple staged files independently.

    A failure for one file does not stop the remaining files.
    """

    results: list[dict[str, Any]] = []

    for file_id in file_ids:
        try:
            result = process_ingested_file(
                file_id,
                scenario=scenario,
                simulate_failover=simulate_failover,
            )

            results.append({
                "file_id": file_id,
                "file_name": result["ingestion"]["file_name"],
                "processing_status": "SUCCESS",
                "result": result,
            })

        except Exception as error:
            results.append({
                "file_id": file_id,
                "processing_status": "FAILED",
                "error": str(error),
            })

    return results
def process_ingested_many(
    file_ids: Iterable[str],
    *,
    scenario: str = "normal",
    simulate_failover: bool = False,
) -> list[dict[str, Any]]:
    """Process multiple staged files independently."""

    results: list[dict[str, Any]] = []

    for file_id in file_ids:
        try:
            result = process_ingested_file(
                file_id,
                scenario=scenario,
                simulate_failover=simulate_failover,
            )

            results.append({
                "file_id": file_id,
                "file_name": result["ingestion"]["file_name"],
                "processing_status": "SUCCESS",
                "result": result,
            })

        except Exception as error:
            results.append({
                "file_id": file_id,
                "processing_status": "FAILED",
                "error": str(error),
            })

    return results
