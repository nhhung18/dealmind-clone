"""Run the text RAG pipeline from inside the backend container."""

import argparse
import json
from datetime import date
from pathlib import Path

from backend.services.fact_check import fact_check
from backend.services.rag import ingest_directory, init_db, reembed_documents, search


def main() -> None:
    parser = argparse.ArgumentParser(description="Local tenant-scoped RAG and fact-check CLI")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init-db")
    ingest = commands.add_parser("ingest")
    ingest.add_argument("directory", type=Path)
    ingest.add_argument("--tenant-id", required=True)
    reembed = commands.add_parser("reembed", help="Replace old embeddings, preserving chunks and citations")
    reembed.add_argument("--tenant-id", required=True)
    retrieve = commands.add_parser("search")
    retrieve.add_argument("query")
    retrieve.add_argument("--tenant-id", required=True)
    retrieve.add_argument("--project-id", required=True)
    retrieve.add_argument("--date", required=True, type=date.fromisoformat)
    evaluation = commands.add_parser("eval")
    evaluation.add_argument("cases", type=Path)
    evaluation.add_argument("--tenant-id", required=True)
    evaluation.add_argument("--start-case", type=int, default=1)
    args = parser.parse_args()

    if args.command == "init-db":
        init_db()
        print("RAG schema ready")
    elif args.command == "ingest":
        documents, chunks = ingest_directory(args.directory, args.tenant_id)
        print(f"Ingested {documents} documents and {chunks} chunks for {args.tenant_id}")
    elif args.command == "reembed":
        chunks = reembed_documents(args.tenant_id)
        print(f"Re-embedded {chunks} chunks for {args.tenant_id}")
    elif args.command == "search":
        hits = search(args.tenant_id, args.project_id, args.date, args.query)
        print(json.dumps(hits, ensure_ascii=False, indent=2, default=str))
    else:
        if args.start_case < 1:
            parser.error("--start-case must be positive")
        cases = json.loads(args.cases.read_text(encoding="utf-8"))[args.start_case - 1:]
        correct = 0
        for index, case in enumerate(cases, start=args.start_case):
            result = fact_check(
                args.tenant_id, case["project_id"], date.fromisoformat(case["session_date"]), case["claim"]
            )
            match = result["verdict"] == case["expected_verdict"]
            if case["expected_document_id"]:
                match &= result["document_id"] == case["expected_document_id"]
                match &= bool(result["evidence_quote"])
            correct += match
            print(f"{index:02d} {'PASS' if match else 'FAIL'} {result['verdict']} "
                  f"{result['document_id']} | expected {case['expected_verdict']} {case['expected_document_id']}")
            if not match:
                print(f"    {result['explanation']}")
        print(f"Matched verdict and citation: {correct}/{len(cases)}")


if __name__ == "__main__":
    main()
