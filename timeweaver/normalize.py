from __future__ import annotations

from datetime import UTC, datetime, tzinfo
from pathlib import Path

from .events import TimelineEvent

TIMESTAMP_HINTS = (
    "utc_time",
    "timestamp",
    "timecreated",
    "time_created",
    "eventtime",
    "event_time",
    "date",
    "datetime",
    "created",
    "creationtime",
    "lastwritetime",
    "last_write_time",
    "modified",
    "accessed",
    "@timestamp",
)

FIELD_ALIASES = {
    "host": ("host", "hostname", "computer", "computername", "machine", "device_name"),
    "user": ("user", "username", "account", "targetusername", "subjectusername", "user_name"),
    "event_type": ("event_type", "eventid", "event_id", "channel", "provider", "rule", "level"),
    "file_path": ("file_path", "path", "image", "targetfilename", "filename", "objectname"),
    "process": ("process", "processname", "image", "parentimage", "process_name"),
    "command_line": ("command_line", "commandline", "processcommandline", "cmdline"),
}

SUMMARY_FIELDS = (
    "message",
    "summary",
    "description",
    "details",
    "eventdata",
    "commandline",
    "processcommandline",
    "image",
    "targetfilename",
    "url",
)


def build_event(
    row: dict[str, object],
    *,
    source_file: Path,
    row_number: int,
    local_tz: tzinfo,
    keywords: list[str],
) -> TimelineEvent | None:
    normalized = {_normalize_key(key): _stringify(value) for key, value in row.items()}
    timestamp_field, original_timestamp, parsed = _find_timestamp(normalized, local_tz)
    if not parsed:
        return None

    utc_dt = parsed.astimezone(UTC)
    local_dt = utc_dt.astimezone(local_tz)
    summary = _build_summary(normalized)
    tags = _build_tags(normalized, summary, keywords)

    return TimelineEvent(
        utc_time=utc_dt.isoformat().replace("+00:00", "Z"),
        local_time=local_dt.isoformat(),
        source=source_file.stem,
        source_file=str(source_file),
        original_timestamp=original_timestamp,
        timestamp_field=timestamp_field,
        host=_first_alias(normalized, "host"),
        user=_first_alias(normalized, "user"),
        event_type=_first_alias(normalized, "event_type"),
        summary=summary or f"Row {row_number} from {source_file.name}",
        file_path=_first_alias(normalized, "file_path"),
        process=_first_alias(normalized, "process"),
        command_line=_first_alias(normalized, "command_line"),
        tags=tuple(tags),
    )


def _find_timestamp(
    row: dict[str, str],
    local_tz: tzinfo,
) -> tuple[str, str, datetime | None]:
    candidates = []
    for key, value in row.items():
        if not value:
            continue
        score = _timestamp_score(key)
        if score:
            candidates.append((score, key, value))

    for _, key, value in sorted(candidates, reverse=True):
        parsed = _parse_timestamp(value, local_tz)
        if parsed:
            return key, value, parsed

    return "", "", None


def _timestamp_score(key: str) -> int:
    if key in TIMESTAMP_HINTS:
        return 100
    if "timestamp" in key:
        return 90
    if key.endswith("time") or key.endswith("date"):
        return 70
    if "time" in key or "date" in key:
        return 50
    return 0


def _parse_timestamp(value: str, local_tz: tzinfo) -> datetime | None:
    text = value.strip()
    if not text:
        return None

    if text.isdigit():
        parsed_epoch = _parse_epoch(text)
        if parsed_epoch:
            return parsed_epoch

    cleaned = text.replace("Z", "+00:00")
    formats = (
        "%Y-%m-%d %H:%M:%S.%f %z",
        "%Y-%m-%d %H:%M:%S %z",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
        "%m/%d/%Y %H:%M:%S",
        "%m/%d/%Y %I:%M:%S %p",
        "%Y-%m-%d",
    )

    try:
        parsed = datetime.fromisoformat(cleaned)
    except ValueError:
        parsed = None

    if not parsed:
        for fmt in formats:
            try:
                parsed = datetime.strptime(text, fmt)
                break
            except ValueError:
                continue

    if not parsed:
        return None

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=local_tz)
    return parsed


def _parse_epoch(text: str) -> datetime | None:
    value = int(text)
    length = len(text)

    if length == 10:
        return datetime.fromtimestamp(value, tz=UTC)
    if length == 13:
        return datetime.fromtimestamp(value / 1000, tz=UTC)
    if length == 16:
        return datetime.fromtimestamp(value / 1_000_000, tz=UTC)
    if length == 17:
        return _parse_windows_filetime(value)
    return None


def _parse_windows_filetime(value: int) -> datetime | None:
    try:
        seconds = (value - 116444736000000000) / 10_000_000
        return datetime.fromtimestamp(seconds, tz=UTC)
    except (OSError, OverflowError, ValueError):
        return None


def _first_alias(row: dict[str, str], field: str) -> str:
    for alias in FIELD_ALIASES[field]:
        value = row.get(alias, "")
        if value:
            return value
    return ""


def _build_summary(row: dict[str, str]) -> str:
    for field in SUMMARY_FIELDS:
        value = row.get(field, "")
        if value:
            return _truncate(value)

    interesting = []
    for key, value in row.items():
        if value and key not in TIMESTAMP_HINTS:
            interesting.append(f"{key}={value}")
        if len(interesting) == 3:
            break
    return _truncate("; ".join(interesting))


def _build_tags(row: dict[str, str], summary: str, keywords: list[str]) -> list[str]:
    haystack = " ".join(
        [
            summary,
            _first_alias(row, "file_path"),
            _first_alias(row, "process"),
            _first_alias(row, "command_line"),
        ]
    ).lower()

    tags = []
    for keyword in keywords:
        cleaned = keyword.strip().lower()
        if cleaned and cleaned in haystack:
            tags.append(f"keyword:{cleaned}")

    command_line = _first_alias(row, "command_line").lower()
    file_path = _first_alias(row, "file_path").lower()
    process = _first_alias(row, "process").lower()

    suspicious_paths = ("\\temp\\", "\\appdata\\", "\\downloads\\", "\\recycle.bin\\")
    suspicious_tools = ("powershell", "rundll32", "regsvr32", "mshta", "wscript", "cscript")

    if any(path in file_path for path in suspicious_paths):
        tags.append("path:suspicious-location")
    if any(tool in process or tool in command_line for tool in suspicious_tools):
        tags.append("process:lolbin")
    if "-enc" in command_line or "frombase64string" in command_line:
        tags.append("powershell:encoded")

    return sorted(set(tags))


def _normalize_key(key: object) -> str:
    return str(key).strip().lower().replace(" ", "_").replace("-", "_")


def _stringify(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return str(value)
    return str(value).strip()


def _truncate(value: str, limit: int = 500) -> str:
    value = " ".join(value.split())
    if len(value) <= limit:
        return value
    return value[: limit - 3] + "..."
