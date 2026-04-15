from __future__ import annotations

import csv
import json
import shutil
import uuid
import unittest
from pathlib import Path

from timeweaver.ingest import ingest_path
from timeweaver.output import write_outputs
from timeweaver.timezones import load_timezone


class TimeWeaverTests(unittest.TestCase):
    def make_workspace_temp(self) -> Path:
        base_dir = Path.cwd() / ".tmp_tests"
        base_dir.mkdir(exist_ok=True)
        temp_dir = base_dir / uuid.uuid4().hex
        temp_dir.mkdir()
        self.addCleanup(lambda: shutil.rmtree(temp_dir, ignore_errors=True))
        return temp_dir

    def test_ingests_csv_and_json_into_sorted_timeline(self) -> None:
        temp_dir = self.make_workspace_temp()
        case_dir = temp_dir / "case"
        case_dir.mkdir()

        with (case_dir / "events.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=["UtcTime", "Computer", "User", "Image", "CommandLine"],
            )
            writer.writeheader()
            writer.writerow(
                {
                    "UtcTime": "2026-04-14T18:12:04Z",
                    "Computer": "LAB-01",
                    "User": "alice",
                    "Image": r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
                    "CommandLine": "powershell.exe -enc SQBFAFgA",
                }
            )

        (case_dir / "history.json").write_text(
            json.dumps(
                [
                    {
                        "visit_time": "2026-04-14 13:10:00",
                        "user": "alice",
                        "url": "https://example.invalid/invoice.zip",
                    }
                ]
            ),
            encoding="utf-8",
        )

        result = ingest_path(
            case_dir,
            local_tz=load_timezone("America/Chicago"),
            keywords=["powershell", "invoice"],
            dedupe=True,
        )

        self.assertEqual(len(result.events), 2)
        self.assertEqual(result.events[0].utc_time, "2026-04-14T18:10:00Z")
        self.assertIn("keyword:invoice", result.events[0].tags)
        self.assertIn("powershell:encoded", result.events[1].tags)

    def test_writes_all_outputs(self) -> None:
        temp_dir = self.make_workspace_temp()
        case_dir = temp_dir / "case"
        output_dir = temp_dir / "out"
        case_dir.mkdir()
        (case_dir / "events.csv").write_text(
            "timestamp,user,message\n2026-04-14T18:12:04Z,bob,Logged on\n",
            encoding="utf-8",
        )

        result = ingest_path(
            case_dir,
            local_tz=load_timezone("UTC"),
            keywords=[],
            dedupe=True,
        )
        write_outputs(result, output_dir)

        self.assertTrue((output_dir / "unified_timeline.csv").exists())
        self.assertTrue((output_dir / "unified_timeline.json").exists())
        self.assertTrue((output_dir / "report.html").exists())
        self.assertTrue((output_dir / "ingest_log.txt").exists())


if __name__ == "__main__":
    unittest.main()
