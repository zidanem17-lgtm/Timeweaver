from __future__ import annotations

import argparse
from pathlib import Path

from .ingest import ingest_path
from .output import write_outputs
from .timezones import load_timezone


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="timeweaver",
        description="Normalize forensic CSV and JSON exports into one timeline.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest = subparsers.add_parser("ingest", help="Ingest files and build a timeline.")
    ingest.add_argument("input", type=Path, help="Input file or directory.")
    ingest.add_argument(
        "--out",
        type=Path,
        default=Path("timeline"),
        help="Output directory. Defaults to ./timeline.",
    )
    ingest.add_argument(
        "--timezone",
        default="UTC",
        help="IANA timezone for local output and naive timestamps. Defaults to UTC.",
    )
    ingest.add_argument(
        "--keyword",
        action="append",
        default=[],
        help="Keyword to tag in summaries, paths, processes, or command lines. Repeatable.",
    )
    ingest.add_argument(
        "--no-dedupe",
        action="store_true",
        help="Keep duplicate events instead of removing exact duplicates.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "ingest":
        try:
            local_tz = load_timezone(args.timezone)
        except Exception:
            parser.error(f"Unknown timezone: {args.timezone}")

        result = ingest_path(
            args.input,
            local_tz=local_tz,
            keywords=args.keyword,
            dedupe=not args.no_dedupe,
        )
        write_outputs(result, args.out)

        print(f"Wrote {len(result.events)} events to {args.out}")
        print(f"Skipped {len(result.skipped_files)} files; see ingest_log.txt")
        return 0

    parser.error("Unknown command")
    return 2
