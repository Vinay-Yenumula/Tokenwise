"""CLI helpers: import a data pack and write results/summary.json."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.config import get_settings
from app.db import SessionLocal
from app.rules.csv_io import REQUIRED_FILES
from app.services.import_service import import_pack
from app.services.report_service import load_result


def main() -> None:
    parser = argparse.ArgumentParser(description="Tokenwise command line")
    sub = parser.add_subparsers(dest="command", required=True)

    imp = sub.add_parser("import-pack", help="Import a directory of CSV files")
    imp.add_argument("directory")
    imp.add_argument("--month", default=None)

    summary = sub.add_parser("write-summary", help="Write GET /api/summary JSON to a file")
    summary.add_argument("output")
    summary.add_argument("--month", default=None)

    args = parser.parse_args()
    settings = get_settings()
    month = getattr(args, "month", None) or settings.billing_month
    db = SessionLocal()
    try:
        if args.command == "import-pack":
            root = Path(args.directory)
            files = {key: (root / filename).read_bytes() for key, filename in REQUIRED_FILES.items()}
            result, _, _ = import_pack(db, files, month, settings.platform_fee_usd, settings.days_in_month)
            print(json.dumps(result.import_counts, indent=2))
        elif args.command == "write-summary":
            result = load_result(db, month)
            path = Path(args.output)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(result.summary, indent=2) + "\n", encoding="utf-8")
            print(f"wrote {path}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
