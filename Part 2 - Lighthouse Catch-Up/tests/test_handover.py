# Tests for the day-team summary and its integration with file recovery.

from pathlib import Path
import tempfile
import unittest

from src.lighthouse import build_handover, load_slack, read_json, recover, recover_files


# Locate the supplied fixtures relative to this test file.
DATA = Path(__file__).resolve().parents[1] / "data"
BOARD = DATA / "lighthouse" / "board.json"
SLACK = DATA / "slack_export"


class HandoverTests(unittest.TestCase):
    def test_fixture_handover_contains_open_incidents_and_action_context(self):
        # Generate the handover from the actual recovered board.
        events, names = load_slack(SLACK)
        board, _ = recover(read_json(BOARD), events, names)
        handover = build_handover(board)
        self.assertIn("10 open incident records", handover)
        self.assertIn("## Lisbon (6)", handover)
        self.assertIn("## Porto (3)", handover)
        self.assertIn("## Seville (1)", handover)
        # Check each ID independently so a missing open incident or included resolved one fails.
        for incident in board["incidents"]:
            with self.subTest(id=incident["id"]):
                self.assertEqual(incident["id"] in handover, incident["status"] == "open")
        # The day team needs concrete deadlines and contacts from the thread history.
        self.assertIn("plumber booked for 09:00", handover)
        self.assertIn("please call 2.14 and 3.14 before 09:00", handover)
        self.assertIn("Cleaning for 2.08 confirmed for 08:00", handover)
        self.assertIn("Technician can come today at 14:00", handover)
        self.assertIn("Guest asks if the plumber can come after 10:00", handover)
        self.assertIn("Latest (Ana Costa, 2026-12-07 06:50:00)", handover)
        self.assertIn("Review possible related report", handover)
        self.assertIn("No thread update recorded", handover)

    def test_priority_actions_precede_city_groups_and_link_related_reports(self):
        events, names = load_slack(SLACK)
        board, _ = recover(read_json(BOARD), events, names)
        handover = build_handover(board, "2026-12-07T07:30:00Z")
        actions = handover.split("## First actions")[1].split("## Lisbon")[0]
        self.assertIn("Slack export cutoff: 2026-12-07T07:30:00Z", handover)
        self.assertIn("check Slack after the cutoff, confirm actions already due", handover)
        self.assertLess(actions.index("LH-0446"), actions.index("LH-0450"))
        self.assertLess(actions.index("LH-0450"), actions.index("LH-0442"))
        self.assertIn("LH-0446** (also LH-0447)", actions)
        self.assertIn("LH-0448** (also LH-0438)", actions)
        self.assertIn("Expected arrival 07:45 UTC", actions)
        self.assertIn("Day team: please call 2.14 and 3.14 before 09:00", actions)
        self.assertIn("Bruno Teixeira: Not resolved yet: ceiling still wet, plumber booked for 09:00", actions)
        self.assertIn("Inês Carvalho reported", actions)
        self.assertIn("Review possible related report: LH-0446", handover)
        self.assertIn("Review possible related report: LH-0448", handover)

    def test_custom_cutoff_is_explicit_and_cannot_precede_export(self):
        # Alternate exports have no assumed 07:30 end; a supplied time is validated.
        from shutil import copytree
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            slack = copytree(SLACK, root / "slack")
            recover_files(BOARD, slack, root / "unknown")
            self.assertIn("cutoff: not supplied", (root / "unknown/handover.md").read_text())
            recover_files(BOARD, slack, root / "later", "2026-12-07T09:00:00+01:00")
            self.assertIn("cutoff: 2026-12-07T08:00:00Z", (root / "later/handover.md").read_text())
            with self.assertRaisesRegex(ValueError, "after the supplied cutoff"):
                recover_files(BOARD, slack, root / "bad", "2026-12-07T07:00:00Z")
            self.assertFalse((root / "bad").exists())

    def test_no_open_incidents_has_explicit_empty_summary(self):
        # A board with only resolved incidents must clearly communicate an empty workload.
        result = build_handover({"incidents": [{"status": "resolved"}]})
        self.assertIn("0 open incident records", result)
        self.assertIn("No open incidents in the reconciled board", result)

    def test_normal_file_recovery_writes_handover(self):
        # Exercise the normal file-writing entry point in a disposable output directory.
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            recover_files(BOARD, SLACK, output)
            board = read_json(output / "board.json")
            # The saved summary must match the candidate board written by the same run.
            self.assertEqual(
                (output / "handover.md").read_text(encoding="utf-8"),
                build_handover(board, "2026-12-07T07:30:00Z")
            )

    def test_handover_uses_two_latest_updates_in_chronological_order(self):
        # An unordered thread must still show the latest two updates with their source contacts.
        board = {"incidents": [{
            "id": "LH-0001", "channel": "incidents-porto", "status": "open",
            "slack_ts": "1796605500.000001", "reported_by": "Ana",
            "reported_at": "2026-12-07T01:05:00Z", "text": "Water\nleak",
            "updates": [
                {"slack_ts": "1796605680.000001", "at": "2026-12-07T01:08:00Z",
                 "by": "Ana", "text": "Call guest"},
                {"slack_ts": "1796605560.000001", "at": "2026-12-07T01:06:00Z",
                 "by": "Bruno", "text": "Old update"},
                {"slack_ts": "1796605620.000001", "at": "2026-12-07T01:07:00Z",
                 "by": "Bruno", "text": "Plumber booked"},
            ],
        }]}
        handover = build_handover(board)
        self.assertIn("Water leak", handover)
        self.assertNotIn("Old update", handover)
        previous = "Previous (Bruno, 2026-12-07 01:07:00). Plumber booked"
        latest = "Latest (Ana, 2026-12-07 01:08:00). Call guest"
        self.assertIn(previous, handover)
        self.assertIn(latest, handover)
        self.assertLess(handover.index(previous), handover.index(latest))


if __name__ == "__main__":
    # Also allow direct execution of this test module.
    unittest.main()
