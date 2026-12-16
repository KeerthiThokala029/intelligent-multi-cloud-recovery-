"""Local chunked-upload service for the multi-cloud recovery dashboard.

The browser sends files in 8 MiB pieces. This service stores those pieces
temporarily and streams them into the existing app.data_ingestion.ingest_stream
function, preserving the existing staging, manifest, and SHA-256 behavior.
"""

from __future__ import annotations

import math
import secrets
import shutil
import socket
import threading
import time
import uuid
from pathlib import Path
from typing import BinaryIO

import uvicorn
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.data_ingestion import ingest_stream


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CHUNK_ROOT = PROJECT_ROOT / "data" / "ingestion" / "chunk_uploads"
API_HOST = "127.0.0.1"
API_PORT = 8765
CHUNK_SIZE = 8 * 1024 * 1024
SESSION_TTL_SECONDS = 24 * 60 * 60

app = FastAPI(title="Local Chunked Upload Service")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Content-Type", "X-Upload-Token"],
)

_sessions: dict[str, dict] = {}
_sessions_lock = threading.Lock()
_service_token: str | None = None
_server_thread: threading.Thread | None = None


class StartUploadRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=1024)
    total_size: int = Field(ge=0)
    importance: int = Field(ge=1, le=5)
    changes_per_day: float = Field(ge=0)


def _require_token(provided: str | None) -> None:
    if not _service_token or not provided or not secrets.compare_digest(
        provided, _service_token
    ):
        raise HTTPException(status_code=403, detail="Upload authorization failed.")


def _clean_expired_sessions() -> None:
    now = time.time()
    with _sessions_lock:
        expired = [
            upload_id
            for upload_id, item in _sessions.items()
            if now - item["created_at"] > SESSION_TTL_SECONDS
        ]
        for upload_id in expired:
            item = _sessions.pop(upload_id, None)
            if item:
                shutil.rmtree(item["directory"], ignore_errors=True)


class ChunkSequenceStream:
    """Expose sequential chunk files as one read(size)-compatible stream."""

    def __init__(self, chunk_paths: list[Path]):
        self._paths = chunk_paths
        self._index = 0
        self._current: BinaryIO | None = None
        self._closed = False

    def read(self, size: int = -1) -> bytes:
        if self._closed:
            return b""

        if size is None or size < 0:
            pieces = []
            while True:
                piece = self.read(CHUNK_SIZE)
                if not piece:
                    return b"".join(pieces)
                pieces.append(piece)

        output = bytearray()
        while len(output) < size:
            if self._current is None:
                if self._index >= len(self._paths):
                    break
                self._current = self._paths[self._index].open("rb")
                self._index += 1

            part = self._current.read(size - len(output))
            if part:
                output.extend(part)
            else:
                self._current.close()
                self._current = None

        return bytes(output)

    def close(self) -> None:
        self._closed = True
        if self._current is not None:
            self._current.close()
            self._current = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/uploads/start")
def start_upload(
    payload: StartUploadRequest,
    x_upload_token: str | None = Header(default=None),
):
    _require_token(x_upload_token)
    _clean_expired_sessions()

    if not math.isfinite(payload.changes_per_day):
        raise HTTPException(status_code=400, detail="Invalid changes-per-day value.")

    CHUNK_ROOT.mkdir(parents=True, exist_ok=True)
    free_space = shutil.disk_usage(CHUNK_ROOT).free
    # Chunks and the final staged file coexist briefly during ingestion.
    required_space = max(payload.total_size * 2, 1)
    if free_space < required_space:
        raise HTTPException(
            status_code=507,
            detail="Not enough free disk space for this upload and staging.",
        )

    upload_id = str(uuid.uuid4())
    directory = CHUNK_ROOT / upload_id
    directory.mkdir(parents=True, exist_ok=False)

    chunk_count = (
        (payload.total_size + CHUNK_SIZE - 1) // CHUNK_SIZE
        if payload.total_size
        else 0
    )

    with _sessions_lock:
        _sessions[upload_id] = {
            "filename": Path(payload.filename.replace("\\", "/")).name,
            "total_size": payload.total_size,
            "importance": payload.importance,
            "changes_per_day": payload.changes_per_day,
            "chunk_count": chunk_count,
            "next_chunk": 0,
            "directory": directory,
            "created_at": time.time(),
        }

    return {
        "upload_id": upload_id,
        "chunk_size": CHUNK_SIZE,
        "chunk_count": chunk_count,
    }


@app.put("/api/uploads/{upload_id}/chunks/{chunk_index}")
async def receive_chunk(
    upload_id: str,
    chunk_index: int,
    request: Request,
    x_upload_token: str | None = Header(default=None),
):
    _require_token(x_upload_token)

    with _sessions_lock:
        session = _sessions.get(upload_id)

    if session is None:
        raise HTTPException(status_code=404, detail="Upload session not found.")
    if not 0 <= chunk_index < session["chunk_count"]:
        raise HTTPException(status_code=400, detail="Invalid chunk index.")

    body = await request.body()
    expected_size = min(
        CHUNK_SIZE,
        session["total_size"] - chunk_index * CHUNK_SIZE,
    )
    if len(body) != expected_size:
        raise HTTPException(
            status_code=400,
            detail=f"Chunk size mismatch: expected {expected_size} bytes.",
        )

    chunk_path = session["directory"] / f"{chunk_index:08d}.part"

    with _sessions_lock:
        # A retry of the immediately previous chunk is accepted if it matches.
        if chunk_index < session["next_chunk"]:
            if chunk_path.is_file() and chunk_path.stat().st_size == len(body):
                return {"received": True, "chunk_index": chunk_index}
            raise HTTPException(status_code=409, detail="Chunk was already received.")
        if chunk_index != session["next_chunk"]:
            raise HTTPException(status_code=409, detail="Chunks must arrive in order.")

        chunk_path.write_bytes(body)
        session["next_chunk"] += 1

    return {"received": True, "chunk_index": chunk_index}


@app.post("/api/uploads/{upload_id}/complete")
def complete_upload(
    upload_id: str,
    x_upload_token: str | None = Header(default=None),
):
    _require_token(x_upload_token)

    with _sessions_lock:
        session = _sessions.get(upload_id)

    if session is None:
        raise HTTPException(status_code=404, detail="Upload session not found.")
    if session["next_chunk"] != session["chunk_count"]:
        raise HTTPException(status_code=409, detail="Upload is incomplete.")

    paths = [
        session["directory"] / f"{index:08d}.part"
        for index in range(session["chunk_count"])
    ]
    if any(not path.is_file() for path in paths):
        raise HTTPException(status_code=409, detail="One or more chunks are missing.")

    stream = ChunkSequenceStream(paths)
    try:
        result = ingest_stream(
            stream,
            session["filename"],
            importance=session["importance"],
            changes_per_day=session["changes_per_day"],
            chunk_size=CHUNK_SIZE,
            max_file_size_bytes=None,
        )
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {error}") from error
    finally:
        stream.close()

    with _sessions_lock:
        _sessions.pop(upload_id, None)
    shutil.rmtree(session["directory"], ignore_errors=True)

    return {
        "status": "INGESTED",
        "file_id": result["file_id"],
        "file_name": result["file_name"],
        "size_bytes": result["size_bytes"],
        "sha256": result["sha256"],
        "ingestion_status": result["ingestion_status"],
        "workflow_status": result["workflow_status"],
    }


def start_upload_service() -> str:
    """Start the local API once and return its per-process authorization token."""
    global _service_token, _server_thread

    if _service_token and _server_thread and _server_thread.is_alive():
        return _service_token

    _service_token = secrets.token_urlsafe(32)

    # Fail clearly rather than silently connecting to an unrelated process.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind((API_HOST, API_PORT))
        except OSError as error:
            raise RuntimeError(
                f"Upload service port {API_PORT} is already in use. "
                "Close the other process using that port, then restart the dashboard."
            ) from error

    config = uvicorn.Config(
        app,
        host=API_HOST,
        port=API_PORT,
        log_level="warning",
        access_log=False,
    )
    server = uvicorn.Server(config)

    def _run_server():
        server.run()

    _server_thread = threading.Thread(
        target=_run_server,
        name="chunk-upload-service",
        daemon=True,
    )
    _server_thread.start()

    deadline = time.time() + 10
    while time.time() < deadline:
        if not _server_thread.is_alive():
            raise RuntimeError("The local upload service stopped during startup.")
        try:
            with socket.create_connection((API_HOST, API_PORT), timeout=0.2):
                return _service_token
        except OSError:
            time.sleep(0.1)

    raise RuntimeError("The local upload service did not become ready in time.")


def build_upload_ui(token: str, importance: int, changes_per_day: float) -> str:
    """Load the browser uploader and insert its local API settings."""
    html_path = Path(__file__).with_name("chunk_upload_ui.html")
    if not html_path.is_file():
        raise FileNotFoundError(f"Upload interface file not found: {html_path}")

    html = html_path.read_text(encoding="utf-8")
    replacements = {
        "__API_BASE__": f"http://{API_HOST}:{API_PORT}",
        "__UPLOAD_TOKEN__": token,
        "__IMPORTANCE__": str(int(importance)),
        "__CHANGES_PER_DAY__": repr(float(changes_per_day)),
    }
    for marker, value in replacements.items():
        html = html.replace(marker, value)
    return html
