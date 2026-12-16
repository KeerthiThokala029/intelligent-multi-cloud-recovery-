
import hashlib
import io
import json

import pytest

from app import data_ingestion as ingestion


@pytest.fixture
def isolated_ingestion(monkeypatch, tmp_path):
    root = tmp_path / "ingestion"

    monkeypatch.setattr(ingestion, "INGESTION_ROOT", root)
    monkeypatch.setattr(ingestion, "STAGING_ROOT", root / "staging")
    monkeypatch.setattr(ingestion, "MANIFEST_PATH", root / "manifest.jsonl")

    return root


def test_ingest_stream_writes_chunks_and_calculates_sha256(
    isolated_ingestion,
):
    content = b"multi-cloud-data-" * 1000

    record = ingestion.ingest_stream(
        io.BytesIO(content),
        "dataset.csv",
        chunk_size=127,
    )

    staged = ingestion.Path(record["staged_path"])

    assert staged.read_bytes() == content
    assert record["size_bytes"] == len(content)
    assert record["sha256"] == hashlib.sha256(content).hexdigest()
    assert record["ingestion_status"] == "STAGED"


def test_ingest_stream_sanitizes_filename(isolated_ingestion):
    record = ingestion.ingest_stream(
        io.BytesIO(b"x"),
        "folder\\nested\\data.csv",
    )

    assert record["file_name"] == "data.csv"
    assert (
        ingestion.Path(record["staged_path"]).parent
        == ingestion.STAGING_ROOT
    )


def test_ingest_stream_rejects_oversized_file_and_cleans_partial(
    isolated_ingestion,
):
    with pytest.raises(ValueError, match="exceeds"):
        ingestion.ingest_stream(
            io.BytesIO(b"123456"),
            "large.bin",
            chunk_size=2,
            max_file_size_bytes=5,
        )

    assert list(ingestion.STAGING_ROOT.iterdir()) == []
    assert ingestion.list_ingested_files() == []


def test_ingest_stream_rejects_invalid_metadata(isolated_ingestion):
    with pytest.raises(ValueError, match="importance"):
        ingestion.ingest_stream(
            io.BytesIO(b"x"),
            "a.txt",
            importance=6,
        )


@pytest.mark.parametrize(
    "invalid_changes",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_ingest_stream_rejects_non_finite_change_frequency(
    isolated_ingestion,
    invalid_changes,
):
    with pytest.raises(ValueError, match="finite"):
        ingestion.ingest_stream(
            io.BytesIO(b"x"),
            "invalid.txt",
            changes_per_day=invalid_changes,
        )

    assert ingestion.list_ingested_files() == []


def test_ingest_many_continues_after_one_bad_item(isolated_ingestion):
    results = ingestion.ingest_many([
        {
            "stream": io.BytesIO(b"ok"),
            "filename": "ok.txt",
        },
        {
            "stream": io.BytesIO(b"bad"),
            "filename": "bad.txt",
            "importance": 9,
        },
        {
            "stream": io.BytesIO(b"also ok"),
            "filename": "second.txt",
        },
    ])

    assert [
        item["ingestion_status"] for item in results
    ] == ["STAGED", "FAILED", "STAGED"]

    assert len(ingestion.list_ingested_files()) == 2


def test_catalog_returns_latest_event_for_file(isolated_ingestion):
    record = ingestion.ingest_stream(
        io.BytesIO(b"x"),
        "a.txt",
    )

    updated = {
        **record,
        "event": "WORKFLOW_PROCESSED",
        "workflow_status": "SUCCESS",
    }

    ingestion._append_manifest(updated)

    latest = ingestion.get_ingested_file(record["file_id"])

    assert latest["event"] == "WORKFLOW_PROCESSED"
    assert latest["workflow_status"] == "SUCCESS"


def test_manifest_lines_are_valid_json(isolated_ingestion):
    ingestion.ingest_stream(
        io.BytesIO(b"x"),
        "a.txt",
    )

    lines = ingestion.MANIFEST_PATH.read_text(
        encoding="utf-8"
    ).splitlines()

    assert json.loads(lines[0])["file_name"] == "a.txt"
def test_process_ingested_many_processes_all_files(
    isolated_ingestion,
    monkeypatch,
):
    first = ingestion.ingest_stream(
        io.BytesIO(b"first"),
        "first.txt",
    )

    second = ingestion.ingest_stream(
        io.BytesIO(b"second"),
        "second.txt",
    )

    processed = []

    def fake_process(file_id, **kwargs):
        processed.append(file_id)
        record = ingestion.get_ingested_file(file_id)

        return {
            "ingestion": record,
            "workflow": {"backup": {"status": "success"}},
            "catalog": record,
        }

    monkeypatch.setattr(
        ingestion,
        "process_ingested_file",
        fake_process,
    )

    results = ingestion.process_ingested_many([
        first["file_id"],
        second["file_id"],
    ])

    assert len(results) == 2
    assert all(
        item["processing_status"] == "SUCCESS"
        for item in results
    )
    assert processed == [
        first["file_id"],
        second["file_id"],
    ]


def test_process_ingested_many_continues_after_failure(
    isolated_ingestion,
    monkeypatch,
):
    first = ingestion.ingest_stream(
        io.BytesIO(b"first"),
        "first.txt",
    )

    second = ingestion.ingest_stream(
        io.BytesIO(b"second"),
        "second.txt",
    )

    processed = []

    def fake_process(file_id, **kwargs):
        processed.append(file_id)

        if file_id == first["file_id"]:
            raise RuntimeError("Simulated backup failure")

        record = ingestion.get_ingested_file(file_id)

        return {
            "ingestion": record,
            "workflow": {"backup": {"status": "success"}},
            "catalog": record,
        }

    monkeypatch.setattr(
        ingestion,
        "process_ingested_file",
        fake_process,
    )

    results = ingestion.process_ingested_many([
        first["file_id"],
        second["file_id"],
    ])

    assert results[0]["processing_status"] == "FAILED"
    assert "Simulated backup failure" in results[0]["error"]
    assert results[1]["processing_status"] == "SUCCESS"
    assert len(processed) == 2