from __future__ import annotations

import csv
import json
from collections.abc import Iterable
from datetime import tzinfo
from pathlib import Path

from .events import IngestResult, TimelineEvent
from .normalize import build_event

SUPPORTED_SUFFIXES = {".csv", ".json"}


def ingest_path(
    input_path: Path,
    *,
    local_tz: tzinfo,
    keywords: list[str],
    dedupe: bool,
) -> IngestResult:
    log_lines: list[str] = []
    skipped_files: list[str] = []
    events: list[TimelineEvent] = []

    if not input_path.exists():
        raise FileNotFoundError(f"Input path does not exist: {input_path}")

    files = list(_iter_supported_files(input_path))
    log_lines.append(f"Input: {input_path.resolve()}")
    log_lines.append(f"Supported files discovered: {len(files)}")

    for file_path in files:
        try:
            rows = list(_read_rows(file_path))
        except (csv.Error, UnicodeDecodeError, json.JSONDecodeError, OSError) as exc:
            skipped_files.append(str(file_path))
            log_lines.append(f"SKIP {file_path}: {exc}")
            continue

        file_events = []
        for index, row in enumerate(rows, start=1):
            event = build_event(
                row,
                source_file=file_path,
                row_number=index,
                local_tz=local_tz,
                keywords=keywords,
            )
            if event:
                file_events.append(event)

        events.extend(file_events)
        log_lines.append(f"OK {file_path}: {len(file_events)} events from {len(rows)} rows")

    events.sort(key=lambda event: event.utc_time)

    if dedupe:
        original_count = len(events)
        events = _dedupe(events)
        log_lines.append(f"Deduplicated events: {original_count} -> {len(events)}")

    return IngestResult(events=events, log_lines=log_lines, skipped_files=skipped_files)


def _iter_supported_files(input_path: Path) -> Iterable[Path]:
    if input_path.is_file():
        if input_path.suffix.lower() in SUPPORTED_SUFFIXES:
            yield input_path
        return

    for path in sorted(input_path.rglob("*")):
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES:
            yield path


def _read_rows(file_path: Path) -> Iterable[dict[str, object]]:
    suffix = file_path.suffix.lower()
    if suffix == ".csv":
        yield from _read_csv(file_path)
    elif suffix == ".json":
        yield from _read_json(file_path)


def _read_csv(file_path: Path) -> Iterable[dict[str, object]]:
    with file_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            yield dict(row)


def _read_json(file_path: Path) -> Iterable[dict[str, object]]:
    with file_path.open("r", encoding="utf-8-sig") as handle:
        data = json.load(handle)

    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                yield item
        return

    if isinstance(data, dict):
        rows = data.get("events") or data.get("records") or data.get("rows")
        if isinstance(rows, list):
            for item in rows:
                if isinstance(item, dict):
                    yield item
            return
        yield data


def _dedupe(events: list[TimelineEvent]) -> list[TimelineEvent]:
    seen: set[tuple[str, ...]] = set()
    unique_events: list[TimelineEvent] = []

    for event in events:
        key = event.dedupe_key()
        if key in seen:
            continue
        seen.add(key)
        unique_events.append(event)

    return unique_events
