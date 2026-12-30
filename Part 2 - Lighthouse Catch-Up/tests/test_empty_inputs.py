"""Regression cases for incomplete Slack messages and offline dashboard generation."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from src.lighthouse import CHANNELS, main, read_json


ROOT = Path(__file__).resolve().parents[1]
PARENT = "1796605500.000001"
REPLY = "1796605501.000001"


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


class EmptyInputTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def inputs(self, events, board=None, users=None, directory=None):
        # Create complete case-study-format inputs in an isolated directory.
        data = (directory or self.directory) / "data"
        slack = data / "slack_export"
        lighthouse = data / "lighthouse"
        slack.mkdir(parents=True, exist_ok=True)
        lighthouse.mkdir(parents=True, exist_ok=True)
        board_path = lighthouse / "board.json"
        write_json(board_path, board if board is not None else {"incidents": []})
        write_json(slack / "users.json", users if users is not None else [])
        for channel in CHANNELS:
            write_json(slack / f"{channel}.json", events if channel == CHANNELS[0] else [])
        return board_path, slack

    def recover(self, board, slack, output):
        with redirect_stdout(StringIO()):
            self.assertEqual(main(["recover", "--board", str(board), "--slack-dir", str(slack),
                                   "--output-dir", str(output)]), 0)
        return read_json(output / "board.json"), read_json(output / "audit.json")

    def test_empty_user_falls_back_without_losing_message(self):
        # Identity comes from channel/ts even if no usable author was supplied.
        for user in ({}, {"user": None}, {"user": ""}, {"user": "  "}):
            with self.subTest(user=user):
                events = [
                    {"type": "message", "ts": PARENT, "text": "Guest needs a key.", **user},
                    {"type": "message", "ts": REPLY, "thread_ts": PARENT, "text": "Key delivered.", **user},
                ]
                board, slack = self.inputs(events)
                output = self.directory / "first"
                result, audit = self.recover(board, slack, output)
                incident = result["incidents"][0]
                self.assertEqual(incident["reported_by"], "Unknown author")
                self.assertEqual(incident["updates"][0]["by"], "Unknown author")
                self.assertEqual(incident["updates"][0]["text"], "Key delivered.")
                self.assertEqual(audit["counts"], {"add_incident": 1, "add_update": 1})
                self.assertIn("Unknown author", (output / "handover.md").read_text())

    def test_empty_user_uses_available_bot_username_or_directory_id(self):
        events = [
            {"type": "message", "ts": PARENT, "text": "Bot alert",
             "user": "", "bot_id": "B01", "subtype": "bot_message"},
            {"type": "message", "ts": REPLY, "thread_ts": PARENT, "text": "On site",
             "user": None, "username": "Weekend cover"},
            {"type": "message", "ts": "1796605502.000001", "text": "Follow-up", "user": "U01"},
        ]
        users = [{"id": "B01", "real_name": "Helpdesk incident alert"},
                 {"id": "U01", "real_name": "  ", "name": ""}]
        board, slack = self.inputs(events, users=users)
        result, audit = self.recover(board, slack, self.directory / "first")
        self.assertEqual(result["incidents"][0]["reported_by"], "Helpdesk incident alert")
        self.assertEqual(result["incidents"][0]["updates"][0]["by"], "Weekend cover")
        self.assertEqual(result["incidents"][1]["reported_by"], "U01")
        self.assertEqual(audit["counts"], {"add_incident": 2, "add_update": 1})

    def test_empty_text_root_reply_and_orphan_are_audited(self):
        for text, expected in (({}, ""), ({"text": None}, ""), ({"text": ""}, ""),
                               ({"text": " \t"}, " \t")):
            with self.subTest(text=text):
                events = [
                    {"type": "message", "ts": PARENT, "user": "U01", **text},
                    {"type": "message", "ts": REPLY, "thread_ts": PARENT, **text},
                    {"type": "message", "ts": "1796605502.000001",
                     "thread_ts": "1796605490.000001", **text},
                ]
                board, slack = self.inputs(events)
                output = self.directory / "first"
                result, audit = self.recover(board, slack, output)
                incident = result["incidents"][0]
                self.assertEqual(incident["text"], expected)
                self.assertEqual(incident["updates"][0]["text"], expected)
                self.assertEqual(incident["status"], "open")
                self.assertEqual(audit["counts"], {"add_incident": 1, "add_update": 1, "skip": 1})
                self.assertEqual(audit["status_changes"], [])
                self.assertEqual(audit["events"][-1]["reason"], "orphan_reply")
                self.assertEqual(audit["events"][-1]["text"], expected)
                for event in audit["events"][:2]:
                    self.assertIn("Empty message text; verify manually.", event["review"])
                self.assertEqual((output / "handover.md").read_text().count("(No message text)"), 2)
                repeated, repeat_audit = self.recover(output / "board.json", slack, self.directory / "repeat")
                self.assertEqual(repeated, result)
                self.assertEqual(repeat_audit["counts"], {"skip": 3})
                self.assertEqual(repeat_audit["status_changes"], [])

    def test_empty_text_cannot_overwrite_known_message_without_newer_edit(self):
        events = [{"type": "message", "ts": PARENT, "text": "Water leak"},
                  {"type": "message", "ts": REPLY, "thread_ts": PARENT, "text": "Resolved."}]
        board, slack = self.inputs(events)
        output = self.directory / "first"
        original, _ = self.recover(board, slack, output)
        self.assertEqual(original["incidents"][0]["status"], "resolved")
        events[1]["text"] = None
        _, slack = self.inputs(events)
        stale, audit = self.recover(output / "board.json", slack, self.directory / "stale")
        self.assertEqual(stale, original)
        self.assertEqual(audit["skip_reasons"]["conflicting_or_stale_text"], 1)
        events[1]["edited"] = {"ts": "1796605600.000001"}
        _, slack = self.inputs(events)
        edited, audit = self.recover(output / "board.json", slack, self.directory / "edited")
        self.assertEqual(edited["incidents"][0]["status"], "open")
        self.assertEqual(edited["incidents"][0]["updates"][0]["text"], "")
        self.assertEqual(audit["counts"], {"skip": 1, "edit_update": 1})
        self.assertEqual(audit["status_changes"][0]["reason"], "corrected_resolution_edit")

    def test_empty_thread_is_valid_when_parent_is_absent_or_self(self):
        events = [{"type": "message", "ts": PARENT, "text": "No replies yet."},
                  {"type": "message", "ts": REPLY, "thread_ts": REPLY, "text": "No replies either."}]
        board, slack = self.inputs(events)
        output = self.directory / "first"
        result, audit = self.recover(board, slack, output)
        self.assertEqual([incident["updates"] for incident in result["incidents"]], [[], []])
        self.assertEqual(audit["counts"], {"add_incident": 2})
        self.assertEqual((output / "handover.md").read_text().count("No thread update recorded"), 2)
        for parent in ("", None, "  "):
            with self.subTest(parent=parent):
                invalid = {"type": "message", "ts": "1796605502.000001",
                           "thread_ts": parent, "text": "Cannot identify its parent"}
                board, slack = self.inputs([*events, invalid])
                candidate, audit = self.recover(board, slack, self.directory / "invalid")
                self.assertEqual(candidate, result)
                self.assertEqual(audit["counts"], {"add_incident": 2, "skip": 1})
                self.assertEqual(audit["skip_reasons"], {"invalid_thread_parent": 1})
                self.assertEqual(audit["events"][-1]["parent_slack_ts"], parent)
                self.assertIn("Invalid thread parent; verify manually.", audit["events"][-1]["review"])


    def test_existing_board_with_empty_display_fields_preserves_records(self):
        # Empty strings in an already imported board remain valid and readable.
        existing = {"incidents": [{
            "id": "LH-0100", "channel": CHANNELS[0], "slack_ts": PARENT,
            "reported_at": "2026-12-07T01:05:00Z", "reported_by": "",
            "text": " ", "status": "open", "resolved_at": None,
            "updates": [{"slack_ts": REPLY, "at": "2026-12-07T01:05:01Z",
                         "by": " ", "text": ""}],
        }]}
        board, slack = self.inputs([], board=existing)
        output = self.directory / "first"
        result, audit = self.recover(board, slack, output)
        self.assertEqual(result, existing)
        self.assertEqual(audit["input_events"], 0)
        handover = (output / "handover.md").read_text()
        self.assertEqual(handover.count("Unknown author"), 2)
        self.assertEqual(handover.count("(No message text)"), 2)

    @unittest.skipUnless(shutil.which("node"), "Node.js is optional for building the browser snapshot")
    def test_dashboard_build_accepts_empty_messages_users_and_threads(self):
        # Build both browser artifacts in a disposable copy using the real refresh scripts.
        project = self.directory / "project"
        for folder in ("src", "tests", "dashboard", "data"):
            shutil.copytree(ROOT / folder, project / folder, ignore=shutil.ignore_patterns("__pycache__"))
        events = [
            {"type": "message", "ts": PARENT, "text": "", "user": ""},
            {"type": "message", "ts": REPLY, "thread_ts": PARENT, "text": None, "user": None},
            {"type": "message", "ts": "1796605502.000001"},
            {"type": "message", "ts": "1796605503.000001", "thread_ts": ""},
        ]
        board, slack = self.inputs(events, directory=project)
        output = project / "output"
        result, audit = self.recover(board, slack, output)
        self.recover(output / "board.json", slack, output / "rerun")
        with redirect_stdout(StringIO()) as health:
            self.assertEqual(main(["check", "--log", str(project / "data/lighthouse/lighthouse.log"),
                                   "--as-of", "2026-12-07T01:00:03Z"]), 0)
        (output / "health.json").write_text(health.getvalue(), encoding="utf-8")
        for script in ("refresh_snapshot.mjs", "refresh_guide.mjs"):
            process = subprocess.run(["node", str(project / "dashboard" / script)],
                                     capture_output=True, text=True)
            self.assertEqual(process.returncode, 0, process.stderr)
        snapshot = (project / "dashboard/snapshot.js").read_text(encoding="utf-8")
        payload = json.loads(snapshot.split("window.lighthouseSnapshot = ", 1)[1].strip().removesuffix(";"))
        self.assertEqual(payload["recovered"], result)
        self.assertEqual(payload["audit"], audit)
        self.assertTrue(payload["repeat"]["board_identical"])
        self.assertTrue(payload["repeat"]["handover_identical"])
        self.assertEqual(payload["audit"]["input_events"], 4)
        self.assertEqual(payload["audit"]["skip_reasons"], {"invalid_thread_parent": 1})
        self.assertIn("Unknown author", payload["handover"])
        self.assertIn("(No message text)", payload["handover"])
        self.assertIn("No thread update recorded", payload["handover"])
        trace = (project / "dashboard/trace-data.js").read_text(encoding="utf-8")
        traced = json.loads(trace.split("window.lighthouseTrace = ", 1)[1].strip().removesuffix(";"))
        self.assertEqual(len(traced["locations"]["events"]), 4)


if __name__ == "__main__":
    unittest.main()
