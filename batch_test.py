
"""Real multi-file ingestion and backup workflow test."""

import io
import json

from app import data_ingestion as ingestion


def main():
    print("\n" + "=" * 65)
    print(" MULTI-FILE DATA INGESTION AND BACKUP TEST")
    print("=" * 65)

    # Create sample files in memory.
    files = [
        {
            "stream": io.BytesIO(
                b"Critical research dataset - " * 1000
            ),
            "filename": "critical_research.txt",
            "importance": 5,
            "changes_per_day": 10,
        },
        {
            "stream": io.BytesIO(
                b"Department records - " * 800
            ),
            "filename": "department_records.txt",
            "importance": 3,
            "changes_per_day": 3,
        },
        {
            "stream": io.BytesIO(
                b"Archive information - " * 500
            ),
            "filename": "archive_data.txt",
            "importance": 1,
            "changes_per_day": 0.2,
        },
    ]

    # Stage all files.
    print("\n[1] INGESTING FILES...")

    staged_results = ingestion.ingest_many(files)

    file_ids = []

    for item in staged_results:
        print(
            f"\nFile: {item.get('file_name', 'Unknown')}"
        )
        print(
            f"Status: {item.get('ingestion_status')}"
        )

        if item.get("ingestion_status") == "STAGED":
            file_ids.append(item["file_id"])
            print(f"Size: {item['size_bytes']} bytes")
            print(f"SHA-256: {item['sha256']}")

        else:
            print(f"Error: {item.get('error')}")

    if not file_ids:
        print("\nNo files were successfully staged.")
        return

    # Process each staged file through the backup workflow.
    print("\n" + "=" * 65)
    print("[2] PROCESSING FILES THROUGH BACKUP WORKFLOW...")
    print("=" * 65)

    results = ingestion.process_ingested_many(
        file_ids,
        scenario="normal",
        simulate_failover=False,
    )

    success_count = 0
    failure_count = 0

    for item in results:
        print("\n" + "-" * 50)
        print(f"File ID: {item['file_id']}")
        print(f"Processing: {item['processing_status']}")

        if item["processing_status"] == "SUCCESS":
            success_count += 1

            result = item["result"]

            print(
                f"File name: "
                f"{result['ingestion']['file_name']}"
            )

            print(
                "Workflow result:"
            )

            print(
                json.dumps(
                    result.get("workflow", {}),
                    indent=2,
                    default=str,
                )
            )

        else:
            failure_count += 1
            print(f"Error: {item.get('error')}")

    # Final summary.
    print("\n" + "=" * 65)
    print(" BATCH PROCESSING SUMMARY")
    print("=" * 65)

    print(f"Files staged: {len(file_ids)}")
    print(f"Successfully processed: {success_count}")
    print(f"Failed: {failure_count}")

    print("\nLatest ingestion catalog:")

    for record in ingestion.list_ingested_files():
        if record["file_id"] in file_ids:
            print(
                f"{record['file_name']} | "
                f"{record.get('workflow_status', 'NOT_PROCESSED')}"
            )

    print("\nBATCH TEST FINISHED.")


if __name__ == "__main__":
    main()
