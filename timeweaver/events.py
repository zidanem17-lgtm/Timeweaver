from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class TimelineEvent:
    utc_time: str
    local_time: str
    source: str
    source_file: str
    original_timestamp: str
    timestamp_field: str
    host: str = ""
    user: str = ""
    event_type: str = ""
    summary: str = ""
    file_path: str = ""
    process: str = ""
    command_line: str = ""
    tags: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, str]:
        data = asdict(self)
        data["tags"] = ", ".join(self.tags)
        return data

    def dedupe_key(self) -> tuple[str, ...]:
        return (
            self.utc_time,
            self.source,
            self.host,
            self.user,
            self.event_type,
            self.summary,
            self.file_path,
            self.process,
            self.command_line,
        )


@dataclass
class IngestResult:
    events: list[TimelineEvent]
    log_lines: list[str]
    skipped_files: list[str]
