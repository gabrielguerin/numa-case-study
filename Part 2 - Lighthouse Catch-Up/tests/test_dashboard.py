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
        for key in ("input_events", "counts", "skip_reasons", "status_changes"):
            self.assertEqual(self.snapshot["repeat"][key], audit[key])
        for filename, key in (("board.json", "board_identical"), ("handover.md", "handover_identical")):
            identical = (self.output / filename).read_bytes() == (repeat / filename).read_bytes()
            self.assertEqual(self.snapshot["repeat"][key], identical)
            self.assertTrue(identical)
        health = check_health(LOG.read_text(encoding="utf-8"), "2026-12-07T07:30:05Z")
        self.assertEqual(self.snapshot["health"], health)


if __name__ == "__main__":
    unittest.main()
