
"""Large-data ingestion and multi-cloud workflow performance test."""

import hashlib
import json
import time


from app.data_ingestion import ingest_stream, process_ingested_file


# ---------------------------------------------------------
# TEST CONFIGURATION
# ---------------------------------------------------------

FILE_SIZE_MB = 500
FILE_SIZE_BYTES = FILE_SIZE_MB * 1024 * 1024
CHUNK_SIZE = 1024 * 1024  # 1 MB chunks

IMPORTANCE = 5
CHANGES_PER_DAY = 5


# ---------------------------------------------------------
# MEMORY-EFFICIENT TEST DATA GENERATOR
# ---------------------------------------------------------

class PatternStream:
    """Generate deterministic binary data without storing it all in memory."""

    def __init__(self, total_bytes):
        self.remaining = total_bytes
        self.pattern = bytes(range(256))

    def read(self, size=-1):
        if self.remaining <= 0:
            return b""

        if size is None or size < 0:
            size = self.remaining

        count = min(size, self.remaining)

        repetitions = (count // len(self.pattern)) + 1
        data = (self.pattern * repetitions)[:count]

        self.remaining -= count
        return data


# ---------------------------------------------------------
# MAIN PERFORMANCE TEST
# ---------------------------------------------------------

def main():
    print("\n" + "=" * 65)
    print(" LARGE-DATA MULTI-CLOUD PERFORMANCE TEST")
    print("=" * 65)

    print(f"\nDataset size       : {FILE_SIZE_MB} MB")
    print(f"Chunk size         : {CHUNK_SIZE // (1024 * 1024)} MB")
    print(f"Data importance   : {IMPORTANCE}/5")
    print(f"Changes per day   : {CHANGES_PER_DAY}")

    stream = PatternStream(FILE_SIZE_BYTES)

    # STEP 1: INGESTION
    print("\n" + "-" * 65)
    print("STEP 1: DATA INGESTION")
    print("-" * 65)

    ingestion_start = time.perf_counter()

    record = ingest_stream(
        stream=stream,
        filename="large_dataset_10mb.bin",
        importance=IMPORTANCE,
        changes_per_day=CHANGES_PER_DAY,
        chunk_size=CHUNK_SIZE,
    )

    ingestion_time = time.perf_counter() - ingestion_start

    if record.get("ingestion_status") != "STAGED":
        raise RuntimeError(f"Ingestion failed: {record}")

    file_id = record["file_id"]
    expected_hash = record["sha256"]

    ingestion_speed = (
        FILE_SIZE_MB / ingestion_time if ingestion_time > 0 else 0
    )

    print("Ingestion status   : SUCCESS")
    print(f"File ID            : {file_id}")
    print(f"File size          : {record.get('size_mb', FILE_SIZE_MB):.2f} MB")
    print(f"SHA-256            : {expected_hash}")
    print(f"Ingestion time     : {ingestion_time:.3f} seconds")
    print(f"Ingestion speed    : {ingestion_speed:.2f} MB/s")

    # STEP 2: BACKUP AND SYNCHRONIZATION WORKFLOW
    print("\n" + "-" * 65)
    print("STEP 2: BACKUP AND SYNCHRONIZATION")
    print("-" * 65)

    workflow_start = time.perf_counter()

    result = process_ingested_file(
        file_id=file_id,
        scenario="normal",
        simulate_failover=False,
    )

    workflow_time = time.perf_counter() - workflow_start

    print(f"Workflow time      : {workflow_time:.3f} seconds")

    # STEP 3: VERIFY SOURCE DATA INTEGRITY
    print("\n" + "-" * 65)
    print("STEP 3: DATA INTEGRITY VERIFICATION")
    print("-" * 65)

    from app.data_ingestion import get_ingested_file

    staged_record = get_ingested_file(file_id)

    staged_path = staged_record["staged_path"]

    hasher = hashlib.sha256()

    with open(staged_path, "rb") as file:
        while True:
            chunk = file.read(CHUNK_SIZE)
            if not chunk:
                break
            hasher.update(chunk)

    actual_hash = hasher.hexdigest()
    integrity_match = actual_hash == expected_hash

    print(f"Expected SHA-256   : {expected_hash}")
    print(f"Actual SHA-256     : {actual_hash}")
    print(f"Integrity check    : {'PASSED' if integrity_match else 'FAILED'}")

    # STEP 4: DISPLAY WORKFLOW RESULTS
    print("\n" + "-" * 65)
    print("STEP 4: WORKFLOW RESULT")
    print("-" * 65)

    workflow = result.get("workflow", result)

    if isinstance(workflow, dict):
        backup = workflow.get("backup", {})
        synchronization = workflow.get("synchronization", {})
        failover = workflow.get("failover", {})

        print("\nBackup result:")
        print(json.dumps(backup, indent=2, default=str))

        print("\nSynchronization result:")
        print(json.dumps(synchronization, indent=2, default=str))

        print("\nFailover result:")
        print(json.dumps(failover, indent=2, default=str))

    # STEP 5: FINAL SUMMARY
    print("\n" + "=" * 65)
    print(" LARGE-DATA TEST SUMMARY")
    print("=" * 65)

    print(f"Dataset size       : {FILE_SIZE_MB} MB")
    print(f"Ingestion time     : {ingestion_time:.3f} seconds")
    print(f"Ingestion speed    : {ingestion_speed:.2f} MB/s")
    print(f"Workflow time      : {workflow_time:.3f} seconds")
    print(f"Integrity          : {'PASSED' if integrity_match else 'FAILED'}")
    print(f"File ID            : {file_id}")

    print("\nRaw workflow response:")
    print(json.dumps(result, indent=2, default=str))

    print("\n" + "=" * 65)
    print(" LARGE-DATA TEST FINISHED")
    print("=" * 65)


if __name__ == "__main__":
    main()
