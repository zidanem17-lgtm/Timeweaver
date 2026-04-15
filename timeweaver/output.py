from __future__ import annotations

import csv
import html
import json
from pathlib import Path

from .events import IngestResult, TimelineEvent

FIELDNAMES = [
    "utc_time",
    "local_time",
    "source",
    "source_file",
    "original_timestamp",
    "timestamp_field",
    "host",
    "user",
    "event_type",
    "summary",
    "file_path",
    "process",
    "command_line",
    "tags",
]


def write_outputs(result: IngestResult, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(result.events, output_dir / "unified_timeline.csv")
    _write_json(result.events, output_dir / "unified_timeline.json")
    _write_html(result.events, output_dir / "report.html")
    _write_log(result, output_dir / "ingest_log.txt")


def _write_csv(events: list[TimelineEvent], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        writer.writeheader()
        for event in events:
            writer.writerow(event.to_dict())


def _write_json(events: list[TimelineEvent], path: Path) -> None:
    with path.open("w", encoding="utf-8") as handle:
        json.dump([event.to_dict() for event in events], handle, indent=2)


def _write_log(result: IngestResult, path: Path) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for line in result.log_lines:
            handle.write(line + "\n")
        if result.skipped_files:
            handle.write("\nSkipped files:\n")
            for file_path in result.skipped_files:
                handle.write(f"- {file_path}\n")


def _write_html(events: list[TimelineEvent], path: Path) -> None:
    rows = "\n".join(_event_row(event) for event in events[:1000])
    tags = _tag_counts(events)
    tag_items = "\n".join(
        f"<li><strong>{html.escape(tag)}</strong>: {count}</li>" for tag, count in tags
    )
    limited_note = ""
    if len(events) > 1000:
        limited_note = f"<p>Showing first 1000 of {len(events)} events. Use the CSV for the full timeline.</p>"

    document = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>TimeWeaver Timeline Report</title>
  <style>
    body {{
      font-family: Arial, sans-serif;
      margin: 0;
      color: #1c1d22;
      background: #f6f7f9;
    }}
    header {{
      background: #18202f;
      color: #ffffff;
      padding: 24px 32px;
    }}
    main {{
      padding: 24px 32px;
    }}
    h1, h2 {{
      margin: 0 0 12px;
    }}
    section {{
      margin-bottom: 24px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      background: #ffffff;
      border: 1px solid #d7dbe3;
    }}
    th, td {{
      text-align: left;
      vertical-align: top;
      padding: 8px;
      border-bottom: 1px solid #e7e9ee;
      font-size: 13px;
    }}
    th {{
      position: sticky;
      top: 0;
      background: #e9edf4;
      color: #111827;
    }}
    .tags {{
      display: inline-block;
      color: #0f5132;
      background: #d1e7dd;
      padding: 2px 6px;
      border-radius: 6px;
      margin: 0 4px 4px 0;
      white-space: nowrap;
    }}
    .table-wrap {{
      overflow: auto;
      max-height: 75vh;
      border: 1px solid #d7dbe3;
    }}
  </style>
</head>
<body>
  <header>
    <h1>TimeWeaver Timeline Report</h1>
    <p>{len(events)} normalized events</p>
  </header>
  <main>
    <section>
      <h2>Tags</h2>
      <ul>{tag_items or "<li>No tags found.</li>"}</ul>
    </section>
    <section>
      <h2>Timeline</h2>
      {limited_note}
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>UTC Time</th>
              <th>Local Time</th>
              <th>Source</th>
              <th>Host</th>
              <th>User</th>
              <th>Event</th>
              <th>Summary</th>
              <th>Tags</th>
            </tr>
          </thead>
          <tbody>
            {rows}
          </tbody>
        </table>
      </div>
    </section>
  </main>
</body>
</html>
"""
    path.write_text(document, encoding="utf-8")


def _event_row(event: TimelineEvent) -> str:
    tag_html = " ".join(f'<span class="tags">{html.escape(tag)}</span>' for tag in event.tags)
    cells = [
        event.utc_time,
        event.local_time,
        event.source,
        event.host,
        event.user,
        event.event_type,
        event.summary,
        tag_html,
    ]
    escaped = []
    for index, cell in enumerate(cells):
        if index == 7:
            escaped.append(cell)
        else:
            escaped.append(html.escape(cell))
    return "<tr>" + "".join(f"<td>{cell}</td>" for cell in escaped) + "</tr>"


def _tag_counts(events: list[TimelineEvent]) -> list[tuple[str, int]]:
    counts: dict[str, int] = {}
    for event in events:
        for tag in event.tags:
            counts[tag] = counts.get(tag, 0) + 1
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))
