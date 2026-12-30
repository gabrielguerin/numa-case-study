# Tests for reconciliation, repeatability, validation and input-file safety.

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from src.lighthouse import confirms_resolution, load_slack, read_json, recover, recover_files

# Shared fixture paths and channel names for the real export and synthetic edge cases.
DATA = Path(__file__).resolve().parents[1] / "data"
BOARD = DATA / "lighthouse" / "board.json"
SLACK = DATA / "slack_export"
PORTO = "incidents-porto"
LISBON = "incidents-lisbon"
SEVILLE = "incidents-seville"


def message(timestamp, text, *, parent=None, edited=None):
    # Construct minimal Slack messages, optionally adding a thread parent or edit timestamp.
    value = {"type": "message", "ts": timestamp, "user": "U01", "text": text}
    if parent is not None:
        value["thread_ts"] = parent
    if edited is not None:
        value["edited"] = {"ts": edited, "user": "U01"}
    return value


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        # Reload the original fixtures before each test so cases are independent.
        self.board = read_json(BOARD)
        self.events, self.names = load_slack(SLACK)

    def test_fixture_recovery_reconciles_every_export_event(self):
        # Keep a snapshot to verify the in-memory input board is preserved.
        original = deepcopy(self.board)
        corrected, audit = recover(self.board, self.events, self.names)
        self.assertEqual(self.board, original)
        self.assertEqual(len(corrected["incidents"]), 20)
        self.assertEqual(audit["input_events"], 49)
        self.assertEqual(audit["counts"], {"add_incident": 10, "add_update": 24, "skip": 15})
        # Account for every skipped record and verify the actual reasons from the export.
        self.assertEqual(audit["skip_reasons"], {
            "already_present": 12, "channel_membership": 1,
            "orphan_reply": 1, "standup_reminder": 1,
        })
        self.assertEqual(len(audit["status_changes"]), 7)
        # Existing IDs stay stable and new ones continue in reported order.
        self.assertEqual([item["id"] for item in corrected["incidents"]], [
            f"LH-{number:04d}" for number in range(431, 451)
        ])
        self.assertEqual(corrected["incidents"][10]["slack_ts"], "1796607000.002400")
        self.assertEqual(corrected["incidents"][-1]["slack_ts"], "1796628300.005600")
        self.assertEqual(sum(item["status"] == "open" for item in corrected["incidents"]), 10)
        # A missing thread parent should leave actionable source details in the audit.
        orphan = next(event for event in audit["events"] if event["reason"] == "orphan_reply")
        self.assertEqual(orphan["parent_slack_ts"], "1795770720.006300")
        self.assertIn("Invoice for the lift repair", orphan["text"])
        self.assertEqual(orphan["author"], "Diego Romero")
        self.assertEqual(corrected["incidents"][0], original["incidents"][0])

    def test_fixture_retains_leak_updates_and_distinct_related_reports(self):
        # Check the incident that triggered the outage investigation and its related bot alert.
        corrected, audit = recover(self.board, self.events, self.names)
        by_id = {incident["id"]: incident for incident in corrected["incidents"]}
        leak = by_id["LH-0446"]
        self.assertEqual(leak["status"], "open")
        self.assertIsNone(leak["resolved_at"])
        self.assertEqual(len(leak["updates"]), 4)
        self.assertEqual(leak["updates"][1]["slack_edited_ts"], "1796617260.000000")
        self.assertIn("before 09:00", leak["updates"][-1]["text"])
        # Related source reports keep distinct IDs and their original attribution.
        duplicate_report = by_id["LH-0447"]
        self.assertEqual(duplicate_report["reported_by"], "Helpdesk incident alert")
        self.assertIn("88259", duplicate_report["text"])
        self.assertIn("Same as my post above", duplicate_report["updates"][0]["text"])
        self.assertEqual(len([event for event in audit["events"] if event.get("review")]), 4)
        self.assertEqual(by_id["LH-0433"]["status"], "resolved")
        self.assertIn("14:00", by_id["LH-0432"]["updates"][-1]["text"])

    def test_resolution_requires_a_definitive_statement(self):
        # Positive examples include a later confirmation within the same reply.
        for text in (
            "Resolved", "Guest is inside. Resolved.", "The issue has been resolved.",
            "Not resolved yet. Guest confirms it is resolved.",
        ):
            with self.subTest(text=text):
                self.assertTrue(confirms_resolution(text))
        # Negation, future plans, questions and later corrections must leave incidents open.
        for text in (
            "Not resolved yet: ceiling still wet.",
            "Will be resolved at 06:00 when it restarts.",
            "Is it resolved?", "Unresolved", "If resolved, please close the ticket.",
            "Resolved but the issue returned", "Cannot confirm it has been resolved.",
            "Resolved. Correction: not resolved yet.",
        ):
            with self.subTest(text=text):
                self.assertFalse(confirms_resolution(text))
        # Recover an earlier export, then a later one containing the actual confirmation.
        partial = [event for event in self.events if event[1]["ts"] < "1796623800.004900"]
        board, _ = recover(self.board, partial, self.names)
        heating = next(item for item in board["incidents"] if item["slack_ts"] == "1796609100.002800")
        self.assertEqual(heating["status"], "open")
        completed, _ = recover(board, self.events, self.names)
        heating = next(item for item in completed["incidents"] if item["id"] == heating["id"])
        self.assertEqual(heating["status"], "resolved")

    def test_repeated_recovery_is_identical(self):
        # Replay against the candidate with reversed input order to check for duplicate changes.
        corrected, _ = recover(self.board, self.events, self.names)
        repeated, audit = recover(corrected, list(reversed(self.events)), self.names)
        self.assertEqual(repeated, corrected)
        self.assertEqual(audit["counts"], {"skip": 49})
        self.assertEqual(audit["skip_reasons"]["already_present"], 46)
        self.assertEqual(audit["status_changes"], [])

    def test_global_order_and_channel_specific_identity(self):
        # Two channels share a timestamp; the reply arrives before its parent in the input list.
        root_ts = "1796605500.000001"
        reply_ts = "1796605500.000002"
        later_ts = "1796605500.000003"
        events = [
            (PORTO, message(reply_ts, "Resolved.", parent=root_ts)),
            (SEVILLE, message(later_ts, "Later incident")),
            (PORTO, message(root_ts, "Porto issue")),
            (LISBON, message(root_ts, "Lisbon issue")),
        ]
        result, audit = recover({"incidents": []}, events, {})
        incidents = result["incidents"]
        # Global chronological order uses the channel name as a deterministic tie breaker.
        self.assertEqual([item["channel"] for item in incidents], [LISBON, PORTO, SEVILLE])
        self.assertEqual([item["id"] for item in incidents], ["LH-0001", "LH-0002", "LH-0003"])
        self.assertEqual([item["status"] for item in incidents], ["open", "resolved", "open"])
        self.assertEqual(incidents[0]["reported_by"], "U01")
        self.assertEqual(audit["counts"], {"add_incident": 3, "add_update": 1})

    def test_newer_edits_change_existing_event_and_stale_export_cannot_undo(self):
        # Start with a resolved thread, then edit its root and retract its resolution.
        root_ts = "1796605500.000001"
        reply_ts = "1796605500.000002"
        original = [
            (PORTO, message(root_ts, "Water issue")),
            (PORTO, message(reply_ts, "Resolved.", parent=root_ts)),
        ]
        board, _ = recover({"incidents": []}, original, self.names)
        edited = [
            (PORTO, message(root_ts, "Water leak", edited="1796605501.000001")),
            (PORTO, message(reply_ts, "Not resolved yet", parent=root_ts, edited="1796605501.000002")),
        ]
        changed, audit = recover(board, edited, self.names)
        incident = changed["incidents"][0]
        self.assertEqual(incident["id"], "LH-0001")
        self.assertEqual(incident["text"], "Water leak")
        self.assertEqual(incident["updates"][0]["text"], "Not resolved yet")
        self.assertEqual(incident["status"], "open")
        self.assertEqual(audit["counts"], {"edit_incident": 1, "edit_update": 1})
        self.assertEqual(audit["status_changes"][0]["before"]["status"], "resolved")
        self.assertEqual(audit["status_changes"][0]["after"]["status"], "open")
        self.assertEqual(audit["status_changes"][0]["reason"], "corrected_resolution_edit")
        # An older export must preserve the newer edits and expose conflicting text for review.
        stale_board, stale_audit = recover(changed, original, self.names)
        self.assertEqual(stale_board, changed)
        self.assertEqual(stale_audit["skip_reasons"], {"conflicting_or_stale_text": 2})
        self.assertEqual(stale_audit["events"][1]["board_text"], "Not resolved yet")
        self.assertEqual(stale_audit["events"][1]["export_text"], "Resolved.")

    def test_rejects_duplicate_board_identity(self):
        # Different incident IDs still cannot refer to the same Slack event.
        duplicated = deepcopy(self.board)
        duplicate = deepcopy(duplicated["incidents"][0])
        duplicate["id"] = "LH-9999"
        duplicated["incidents"].append(duplicate)
        with self.assertRaisesRegex(ValueError, "Duplicate Slack event"):
            recover(duplicated, self.events, self.names)

        # Numeric IDs collide even if one spelling has additional leading zeros.
        duplicated = deepcopy(self.board)
        duplicated["incidents"][1]["id"] = "LH-431"
        with self.assertRaisesRegex(ValueError, "duplicate incident ID"):
            recover(duplicated, self.events, self.names)

    def test_rejects_invalid_board_shape(self):
        # Reject malformed incident objects and replies missing required display fields.
        with self.assertRaisesRegex(ValueError, "must be objects"):
            recover({"incidents": [None]}, self.events, self.names)
        broken = deepcopy(self.board)
        del broken["incidents"][0]["updates"][0]["at"]
        with self.assertRaisesRegex(ValueError, "Missing update fields"):
            recover(broken, self.events, self.names)

    def test_conflicting_thread_is_audited(self):
        # A replay claiming a different parent must preserve the original thread relationship.
        root_ts = "1796605500.000001"
        other_ts = "1796605500.000002"
        reply_ts = "1796605500.000003"
        events = [
            (PORTO, message(root_ts, "First")),
            (PORTO, message(other_ts, "Second")),
            (PORTO, message(reply_ts, "Update", parent=root_ts)),
        ]
        board, _ = recover({"incidents": []}, events, self.names)
        corrected, audit = recover(board, [(PORTO, message(reply_ts, "Update", parent=other_ts))], self.names)
        self.assertEqual(corrected, board)
        self.assertEqual(audit["skip_reasons"], {"conflicting_thread": 1})
        self.assertEqual(audit["events"][0]["parent_slack_ts"], other_ts)
        self.assertEqual(audit["events"][0]["board_parent_slack_ts"], root_ts)

    def test_file_recovery_preserves_inputs_and_rejects_input_overwrite(self):
        # Use a temporary output directory and compare the source board byte for byte.
        original = BOARD.read_bytes()
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            audit = recover_files(BOARD, SLACK, output)
            self.assertEqual(audit, json.loads((output / "audit.json").read_text(encoding="utf-8")))
            self.assertEqual(len(read_json(output / "board.json")["incidents"]), 20)
            self.assertEqual(BOARD.read_bytes(), original)
            # A second run targeting its own input board must fail before modifying the file.
            corrected = (output / "board.json").read_bytes()
            with self.assertRaisesRegex(ValueError, "Output must be separate"):
                recover_files(output / "board.json", SLACK, output)
            self.assertEqual((output / "board.json").read_bytes(), corrected)


if __name__ == "__main__":
    # Also allow direct execution of this test module.
    unittest.main()
