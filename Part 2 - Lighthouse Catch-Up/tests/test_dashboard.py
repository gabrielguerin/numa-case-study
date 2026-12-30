# Check that the optional offline dashboard displays the results of the Python tool.
import json
from pathlib import Path
import tempfile
import unittest

from src.lighthouse import check_health, read_json, recover_files


ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "data" / "lighthouse" / "board.json"
SLACK = ROOT / "data" / "slack_export"
LOG = ROOT / "data" / "lighthouse" / "lighthouse.log"


class DashboardTests(unittest.TestCase):
    def setUp(self):
        # The generated script wraps JSON in a browser global. Parse it without a browser.
        script = (ROOT / "dashboard" / "snapshot.js").read_text(encoding="utf-8")
        payload = script.split("window.lighthouseSnapshot = ", 1)[1]
        self.snapshot = json.loads(payload.strip().removesuffix(";"))
        # Source links and interview excerpts are generated from the same checked-in files.
        trace_script = (ROOT / "dashboard" / "trace-data.js").read_text(encoding="utf-8")
        trace_payload = trace_script.split("window.lighthouseTrace = ", 1)[1]
        self.trace = json.loads(trace_payload.strip().removesuffix(";"))
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name) / "first"
        self.audit = recover_files(BOARD, SLACK, self.output)

    def test_snapshot_matches_recovered_board_audit_and_handover(self):
        # A stale snapshot must be refreshed before the updated results are demonstrated.
        self.assertEqual(self.snapshot["original"], read_json(BOARD))
        self.assertEqual(self.snapshot["recovered"], read_json(self.output / "board.json"))
        self.assertEqual(self.snapshot["audit"], self.audit)
        self.assertEqual(self.snapshot["handover"], (self.output / "handover.md").read_text(encoding="utf-8"))

    def test_snapshot_matches_repeat_and_health_results(self):
        # Check captured verification results against an actual repeat run and log check.
        repeat = self.output.parent / "repeat"
        audit = recover_files(self.output / "board.json", SLACK, repeat)
        for key in ("input_events", "counts", "skip_reasons", "status_changes", "outstanding_reviews"):
            self.assertEqual(self.snapshot["repeat"][key], audit[key])
        for filename, key in (("board.json", "board_identical"), ("handover.md", "handover_identical")):
            identical = (self.output / filename).read_bytes() == (repeat / filename).read_bytes()
            self.assertEqual(self.snapshot["repeat"][key], identical)
            self.assertTrue(identical)
        health = check_health(LOG.read_text(encoding="utf-8"), "2026-12-07T07:30:05Z")
        self.assertEqual(self.snapshot["health"], health)

    def test_interview_trace_matches_local_source_and_fenced_code(self):
        # A changed Python definition, fixture or test must refresh its source snapshot and guide.
        for path, captured in self.trace["sources"].items():
            if not path.startswith("output/"):
                with self.subTest(path=path):
                    self.assertEqual(captured, (ROOT / path).read_text(encoding="utf-8"))
        guide = (ROOT / "dashboard" / "interview-guide.md").read_text(encoding="utf-8")
        test_paths = list((ROOT / "tests").glob("test_*.py"))
        test_count = sum(
            line.lstrip().startswith("def test_")
            for path in test_paths for line in path.read_text(encoding="utf-8").splitlines()
        )
        self.assertEqual(self.trace["testTotal"], test_count)
        # Two parameterized fixture functions expand into the indexed replay/monitor cases.
        fixture_index = read_json(ROOT / "tests/better_stays_test_fixtures/suite_index.json")
        case_count = (test_count - 2 + len(fixture_index["replay_cases"])
                      + len(fixture_index["monitoring_cases"]))
        self.assertEqual(self.trace["testCaseTotal"], case_count)
        self.assertIn(f"All {case_count} test cases pass", guide)
        for path in [*test_paths, *(ROOT / "src").glob("*.py")]:
            self.assertIn(path.relative_to(ROOT).as_posix(), self.trace["sources"])
        # The source guide must follow functions moved to their responsibility-specific files.
        for section, file in (("board", "src/records.py"), ("handover", "src/handover.py"),
                              ("health", "src/health.py")):
            self.assertIn(file, {reference["file"] for reference in self.trace["sections"][section]["snippets"]})
        self.assertEqual(set(self.trace["sections"]), {
            "overview", "board", "audit", "repeat", "handover", "health",
        })
        for section in self.trace["sections"].values():
            for reference in section["snippets"] + section["tests"]:
                with self.subTest(reference=reference["title"]):
                    lines = self.trace["sources"][reference["file"]].splitlines()
                    self.assertTrue(lines[reference["definition"] - 1].lstrip().startswith("def "))
                    self.assertTrue(1 <= reference["definition"] <= reference["start"] <= reference["end"] <= len(lines))
            for snippet in section["snippets"]:
                lines = self.trace["sources"][snippet["file"]].splitlines()
                excerpt = "\n".join(lines[snippet["start"] - 1:snippet["end"]])
                self.assertIn(f"```python\n{excerpt}\n```", guide)

    def test_trace_locations_identify_each_audit_event_and_board_record(self):
        # Each visual audit link must point to the exact timestamp in the correct city export.
        sources = self.trace["sources"]
        self.assertEqual(json.loads(sources["output/audit.json"]), self.audit)
        self.assertEqual(json.loads(sources["output/board.json"]), read_json(self.output / "board.json"))
        self.assertEqual(sources["output/handover.md"], (self.output / "handover.md").read_text(encoding="utf-8"))
        locations = self.trace["locations"]
        self.assertEqual(len(locations["events"]), self.audit["input_events"])
        for event in self.audit["events"]:
            key = f"{event['channel']}:{event['slack_ts']}"
            with self.subTest(event=key):
                location = locations["events"][key]
                self.assertEqual(location["file"], f"data/slack_export/{event['channel']}.json")
                line = sources[location["file"]].splitlines()[location["line"] - 1]
                self.assertIn(f'"ts": "{event["slack_ts"]}"', line)
        # Board links must also identify the exact original or recovered incident record.
        for version in ("original", "recovered"):
            incidents = self.snapshot[version]["incidents"]
            self.assertEqual(len(locations[version]), len(incidents))
            for incident in incidents:
                with self.subTest(version=version, incident=incident["id"]):
                    location = locations[version][incident["id"]]
                    source_line = sources[location["file"]].splitlines()[location["line"] - 1]
                    self.assertIn(f'"id": "{incident["id"]}"', source_line)


if __name__ == "__main__":
    unittest.main()
