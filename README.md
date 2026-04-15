# TimeWeaver

TimeWeaver turns messy forensic exports into one normalized timeline.

Drop CSV or JSON files from triage tools, Sysmon exports, Hayabusa, KAPE modules,
browser history exports, or custom scripts into a folder. TimeWeaver detects likely
timestamp fields, converts times to UTC and local time, keeps the original value,
and writes clean CSV, JSON, and HTML outputs.

## Quick Start

```powershell
python -m timeweaver ingest .\sample_case --timezone America/Chicago --out .\timeline_out
```

Outputs:

```text
timeline_out/
  unified_timeline.csv
  unified_timeline.json
  report.html
  ingest_log.txt
```

## Example

```powershell
python -m timeweaver ingest C:\Cases\case-001\exports --timezone UTC --keyword powershell --keyword rundll32
```

## What It Supports In v0.1

- Recursive CSV ingestion
- Recursive JSON ingestion for arrays of objects and single objects
- Automatic timestamp-column detection
- UTC and local-time normalization
- Source, host, user, event type, process, path, and command-line hints
- Keyword tagging
- Deduplication
- CSV, JSON, and HTML output
- Collection log with skipped files and parsing notes

## Design Goals

- Read-only input handling
- Standard-library Python only
- Preserve original timestamps beside normalized timestamps
- Produce outputs that analysts can sort, grep, diff, and share

## CLI

```text
python -m timeweaver ingest INPUT [--out OUTPUT] [--timezone TZ] [--keyword WORD]
```

Arguments:

- `INPUT`: File or folder to ingest.
- `--out`: Output folder. Defaults to `timeline`.
- `--timezone`: IANA timezone used for local-time output and naive timestamp interpretation.
- `--keyword`: Repeatable suspicious keyword tag.
