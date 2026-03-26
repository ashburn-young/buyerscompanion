"""CLI entry point — run the Monday review pipeline locally."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from config import AppConfig
from orchestrator import run_monday_review


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Buyer Companion Agent — Monday Review Pipeline"
    )
    parser.add_argument(
        "workbook",
        help="Path to the vendor Excel workbook (.xlsx)",
    )
    parser.add_argument(
        "--sheet", "-s",
        default="Hercules Vendor Data",
        help="Sheet name to read (default: 'Hercules Vendor Data')",
    )
    parser.add_argument(
        "--output", "-o",
        default="output",
        help="Output directory (default: ./output/)",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    workbook_path = Path(args.workbook)
    if not workbook_path.exists():
        print(f"Error: Workbook not found: {workbook_path}", file=sys.stderr)
        sys.exit(1)

    config = AppConfig.from_env()
    result = run_monday_review(
        workbook_path=workbook_path,
        output_dir=args.output,
        config=config,
        sheet_name=args.sheet,
    )

    print("\n" + "=" * 60)
    print("MONDAY REVIEW COMPLETE")
    print("=" * 60)
    print(json.dumps(result.summary_dict(), indent=2))

    if result.action_sheet_path:
        print(f"\nAction sheets: {result.action_sheet_path}")

    if result.drafted_emails:
        print(f"\nDrafted {len(result.drafted_emails)} email(s):")
        for email in result.drafted_emails:
            print(f"  - [{email.recipient_type}] {email.subject}")

    if result.errors:
        print(f"\nWarnings/Errors ({len(result.errors)}):")
        for err in result.errors:
            print(f"  ⚠ {err}")


if __name__ == "__main__":
    main()
