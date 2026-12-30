"""End-to-end regression tests for the independently specified synthetic shift."""

from collections import Counter
from copy import deepcopy
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from src.lighthouse import confirms_resolution, main, read_json


DATA = Path(__file__).resolve().parent / "fixtures" / "synthetic"
BOARD = DATA / "lighthouse" / "board.json"
SLACK = DATA / "slack_export"
LOG = DATA / "lighthouse" / "lighthouse.log"


class SyntheticTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        # The old synthetic export deliberately included a new reply with two
        # incompatible parents. Keep that immutable source for the rejection test.
        # Model a reviewed export for the independent successful-recovery cases.
        self.slack = self.directory / "reviewed-export"
        shutil.copytree(SLACK, self.slack)
        path = self.slack / "incidents-porto.json"
        messages = read_json(path)
        conflicting = [message for message in messages
                       if message["ts"] == "1796605516.000001"
                       and message.get("thread_ts") == "1796604960.000001"]
        self.assertEqual(len(conflicting), 1)
        messages.remove(conflicting[0])
        path.write_text(json.dumps(messages), encoding="utf-8")

    def recovery(self, output, board=BOARD, slack=None):
        slack = self.slack if slack is None else slack
        # Exercise the same entry point and paths an operator would use.
        with redirect_stdout(StringIO()):
            self.assertEqual(main(["recover", "--board", str(board),
                                   "--slack-dir", str(slack), "--output-dir", str(output)]), 0)
        return read_json(output / "board.json"), read_json(output / "audit.json")

    def test_every_synthetic_event_and_candidate_record(self):
        original = {path: path.read_bytes() for path in DATA.rglob("*") if path.is_file()}
        output = self.directory / "first"
        board, audit = self.recovery(output)
        expected = [row for row in read_json(DATA / "expected_audit.json")
                    if row["scenario"] != "conflicting parent"]
        for row in expected:
            if row["scenario"] == "duplicate reply":
                row["reason"] = "duplicate_in_export"
        source_count = sum(len(read_json(path)) for path in self.slack.glob("incidents-*.json"))
        self.assertEqual(len(expected), source_count)
        self.assertEqual(len({row["scenario"] for row in expected}), source_count)

        # Each manifest row names a scenario and specifies the disposition of one source record.
        # Check multiplicity too, so no additional input row can go untested.
        self.assertEqual(audit["input_events"], len(expected))
        self.assertEqual(len(audit["events"]), len(expected))
        self.assertEqual(audit["counts"], dict(Counter(row["action"] for row in expected)))
        self.assertEqual(audit["skip_reasons"], dict(Counter(
            row["reason"] for row in expected if row["action"] == "skip"
        )))
        review_scenarios = {
            "retracted resolution", "question stays open", "curly contraction stays open",
            "related report flag", "future resolution flag", "negation stays open",
            "straight contraction stays open",
        }
        for wanted, actual in zip(expected, audit["events"]):
            with self.subTest(scenario=wanted["scenario"]):
                fields = {key: value for key, value in wanted.items() if key != "scenario"}
                self.assertEqual({key: actual.get(key) for key in fields}, fields)
                self.assertEqual(actual.get("incident_id"), wanted.get("incident_id"))
                self.assertEqual(bool(actual.get("review")), wanted["scenario"] in review_scenarios)

        # The independently written candidate checks every root and update, authors, exact
        # timestamps, status, edit metadata, IDs, retained history and custom fields.
        self.assertEqual(board, read_json(DATA / "expected_board.json"))
        self.assertEqual(audit["status_changes"], [
            {
                "incident_id": "LH-9002", "channel": "incidents-porto",
                "slack_ts": "1796605080.000001", "reason": "corrected_resolution_edit",
                "before": {"status": "resolved", "resolved_at": "2026-12-07T00:58:00Z"},
                "after": {"status": "open", "resolved_at": None},
            },
            {
                "incident_id": "LH-9007", "channel": "incidents-porto",
                "slack_ts": "1796605540.000001", "reason": "confirmed_resolution",
                "before": {"status": "open", "resolved_at": None},
                "after": {"status": "resolved", "resolved_at": "2026-12-07T01:05:40Z"},
            },
        ])
        for path, contents in original.items():
            self.assertEqual(path.read_bytes(), contents, str(path))

    def test_ambiguous_new_parent_conflict_blocks_candidate(self):
        # The two versions are indistinguishable by Slack identity. Without an existing
        # board association, recovery must fail rather than let file order choose a parent.
        output = self.directory / "invalid"
        for messages_reversed in (False, True):
            with self.subTest(messages_reversed=messages_reversed):
                slack = self.directory / "ambiguous-export"
                shutil.copytree(SLACK, slack, dirs_exist_ok=True)
                if messages_reversed:
                    path = slack / "incidents-porto.json"
                    path.write_text(json.dumps(list(reversed(read_json(path)))), encoding="utf-8")
                with redirect_stderr(StringIO()) as error:
                    self.assertEqual(main(["recover", "--board", str(BOARD),
                                           "--slack-dir", str(slack), "--output-dir", str(output)]), 2)
                self.assertIn("Conflicting Slack identity", error.getvalue())
                self.assertFalse(output.exists())

    def test_synthetic_handover_and_repeat_run(self):
        first = self.directory / "first"
        board, _ = self.recovery(first)
        handover = (first / "handover.md").read_text(encoding="utf-8")
        self.assertIn("6 open incident records", handover)
        for section in ("Lisbon (2)", "Porto (1)", "Seville (3)"):
            self.assertIn(f"## {section}", handover)
        for incident in board["incidents"]:
            with self.subTest(incident=incident["id"]):
                self.assertEqual(incident["id"] in handover, incident["status"] == "open")
        for text in ("Guest asks for engineer at 09:00", "keypad unresponsive.",
                     "Guest is still waiting for the new code.", "No thread update recorded",
                     "Correction: not resolved yet.", "Weekend cover", "Unknown author"):
            self.assertIn(text, handover)
        self.assertNotIn("Guest contacted.", handover)

        repeat = self.directory / "repeat"
        repeated, audit = self.recovery(repeat, first / "board.json", SLACK)
        self.assertEqual(repeated, board)
        self.assertEqual(audit["counts"], {"skip": 32})
        self.assertEqual(audit["status_changes"], [])
        self.assertEqual(audit["skip_reasons"]["orphan_reply"], 3)
        self.assertEqual(audit["skip_reasons"]["conflicting_thread"], 1)
        self.assertEqual(audit["skip_reasons"]["conflicting_or_stale_text"], 2)
        for filename in ("board.json", "handover.md"):
            self.assertEqual((first / filename).read_bytes(), (repeat / filename).read_bytes())

    def test_newer_export_recovers_previously_orphaned_reply(self):
        first = self.directory / "first"
        original, _ = self.recovery(first)
        slack = self.directory / "newer-export"
        shutil.copytree(self.slack, slack)
        addition = read_json(DATA / "newer_export.json")
        path = slack / f"{addition['channel']}.json"
        path.write_text(json.dumps(read_json(path) + addition["messages"]), encoding="utf-8")

        later = self.directory / "later"
        board, audit = self.recovery(later, first / "board.json", slack)
        self.assertEqual(board["incidents"][:-1], original["incidents"])
        new = board["incidents"][-1]
        self.assertEqual(new["id"], "LH-9011")
        self.assertEqual(new["slack_ts"], addition["messages"][0]["ts"])
        self.assertEqual(new["status"], "open")
        self.assertEqual(new["reported_by"], "Bruno Teixeira")
        self.assertEqual(len(new["updates"]), 1)
        self.assertEqual(new["updates"][0]["text"], addition["messages"][1]["text"])
        self.assertEqual(new["updates"][0]["slack_ts"], addition["messages"][1]["ts"])
        self.assertEqual(audit["counts"], {"add_incident": 1, "add_update": 1, "skip": 31})
        self.assertEqual(audit["skip_reasons"]["orphan_reply"], 2)
        repeated, repeat_audit = self.recovery(self.directory / "later-repeat", later / "board.json", slack)
        self.assertEqual(repeated, board)
        self.assertEqual(repeat_audit["counts"], {"skip": 33})
        self.assertEqual(repeat_audit["status_changes"], [])

    def test_every_synthetic_health_checkpoint(self):
        scenarios = read_json(DATA / "expected_health.json")
        for scenario in scenarios:
            with self.subTest(scenario=scenario["scenario"]), redirect_stdout(StringIO()) as output:
                code = main(["check", "--log", str(LOG), "--as-of", scenario["as_of"]])
                result = json.loads(output.getvalue())
                self.assertEqual(code, 0 if scenario["alert"] is None else 1)
                self.assertEqual(result["healthy"], scenario["alert"] is None)
                for key in ("alert", "last_successful_poll", "first_failure_at"):
                    self.assertEqual(result.get(key), scenario.get(key))

    def test_contracted_negation_and_positive_resolution(self):
        # Common negative contractions must not close incidents, including curly apostrophes.
        for text in ("It hasn't been resolved.", "It hasn’t been resolved.",
                     "We couldn't get it resolved.", "It isn't resolved."):
            with self.subTest(text=text):
                self.assertFalse(confirms_resolution(text))
        for text in ("It's resolved.", "Guest says it’s resolved.",
                     "It wasn't resolved. Now it is resolved."):
            with self.subTest(text=text):
                self.assertTrue(confirms_resolution(text))

    def test_invalid_thread_parent_is_audited_without_inventing_incidents(self):
        # An explicitly malformed parent must never become a root or a valid overlap.
        for parent in ("", False, 0, [], None, "invalid"):
            for existing in (False, True):
                with self.subTest(parent=parent, existing=existing):
                    slack = self.directory / "invalid-export"
                    shutil.copytree(self.slack, slack, dirs_exist_ok=True)
                    path = slack / "incidents-lisbon.json"
                    messages = read_json(self.slack / path.name)
                    source = next(message for message in messages
                                  if message["ts"] == "1796604900.000001")
                    invalid = deepcopy(source) if existing else {
                        "type": "message", "ts": "1796605600.000001",
                        "text": "Malformed parent", "user": "U01",
                    }
                    invalid["thread_ts"] = parent
                    messages.append(invalid)
                    path.write_text(json.dumps(messages), encoding="utf-8")
                    output = self.directory / "invalid-output"
                    result, audit = self.recovery(output, BOARD, slack)
                    self.assertEqual(result, read_json(DATA / "expected_board.json"))
                    self.assertEqual(audit["input_events"], 32)
                    self.assertEqual(audit["skip_reasons"]["invalid_thread_parent"], 1)
                    skipped = next(event for event in audit["events"]
                                   if event["reason"] == "invalid_thread_parent")
                    self.assertEqual(skipped["parent_slack_ts"], parent)
                    self.assertEqual(skipped["slack_ts"], invalid["ts"])
                    self.assertNotIn("incident_id", skipped)
                    self.assertIn("Invalid thread parent; verify manually.", skipped["review"])

    def test_empty_export_with_existing_or_empty_board(self):
        # A quiet export is valid and must preserve an existing board or stay empty.
        slack = self.directory / "empty-export"
        shutil.copytree(SLACK, slack)
        for channel in slack.glob("incidents-*.json"):
            channel.write_text("[]", encoding="utf-8")
        empty = self.directory / "empty-board.json"
        empty.write_text('{"incidents": []}', encoding="utf-8")
        for board_path, open_count in ((BOARD, 1), (empty, 0)):
            with self.subTest(board=board_path.name):
                output = self.directory / f"empty-{open_count}"
                board, audit = self.recovery(output, board_path, slack)
                self.assertEqual(board, read_json(board_path))
                self.assertEqual(audit, {"input_events": 0, "counts": {}, "skip_reasons": {},
                                         "status_changes": [], "outstanding_reviews": [], "events": []})
                handover = (output / "handover.md").read_text(encoding="utf-8")
                self.assertIn(f"{open_count} open incident records", handover)


if __name__ == "__main__":
    unittest.main()
