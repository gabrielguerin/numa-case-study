# Tests for reconciliation, repeatability, validation and input-file safety.

from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.lighthouse import confirms_resolution, load_slack, main, read_json, recover, recover_files, write_text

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

    def test_fixture_audit_maps_every_event_to_its_source_and_board(self):
        # Check each event individually so aggregate counts cannot hide a misplaced reply.
        original_events = deepcopy(self.events)
        original_names = deepcopy(self.names)
        corrected, audit = recover(self.board, self.events, self.names)
        self.assertEqual(self.events, original_events)
        self.assertEqual(self.names, original_names)
        self.assertEqual(
            {key: value for key, value in corrected.items() if key != "incidents"},
            {key: value for key, value in self.board.items() if key != "incidents"},
        )
        self.assertEqual(
            Counter((entry["channel"], entry["slack_ts"]) for entry in audit["events"]),
            Counter((channel, message["ts"]) for channel, message in self.events),
        )
        by_id = {incident["id"]: incident for incident in corrected["incidents"]}
        # Existing records outside the export window must also survive recovery intact.
        for original in self.board["incidents"]:
            recovered = by_id[original["id"]]
            for key, value in original.items():
                if key not in ("status", "resolved_at", "updates"):
                    self.assertEqual(recovered[key], value)
            for update in original["updates"]:
                self.assertIn(update, recovered["updates"])
        sources = {(channel, message["ts"]): message for channel, message in self.events}
        for entry in audit["events"]:
            with self.subTest(event=entry["slack_ts"]):
                self.assertIn("reason", entry)
                if "incident_id" not in entry:
                    self.assertEqual(entry["action"], "skip")
                    continue
                incident = by_id[entry["incident_id"]]
                source = sources[(entry["channel"], entry["slack_ts"])]
                self.assertEqual(incident["channel"], entry["channel"])
                self.assertEqual(incident["slack_ts"], source.get("thread_ts") or source["ts"])
                records = [incident, *incident["updates"]]
                matching = [record for record in records if record["slack_ts"] == source["ts"]]
                self.assertEqual(len(matching), 1)
                record = matching[0]
                self.assertEqual(record["text"], source["text"])
                timestamp = datetime.fromtimestamp(int(source["ts"].split(".")[0]), timezone.utc)
                expected_time = timestamp.strftime("%Y-%m-%dT%H:%M:%SZ")
                author = self.names[source.get("user") or source["bot_id"]]
                if record is incident:
                    self.assertEqual(record["reported_at"], expected_time)
                    self.assertEqual(record["reported_by"], author)
                else:
                    self.assertEqual(record["at"], expected_time)
                    self.assertEqual(record["by"], author)
                if "edited" in source:
                    self.assertEqual(record["slack_edited_ts"], source["edited"]["ts"])

        # Resolution audit entries must identify the exact closing reply and resulting time.
        expected = {
            "LH-0441": "01:38:00", "LH-0440": "02:10:00", "LH-0444": "03:05:00",
            "LH-0449": "04:55:00", "LH-0443": "06:10:00", "LH-0433": "06:20:00",
            "LH-0436": "07:28:00",
        }
        self.assertEqual(
            {change["incident_id"]: change["after"]["resolved_at"] for change in audit["status_changes"]},
            {incident_id: f"2026-12-07T{time}Z" for incident_id, time in expected.items()},
        )
        for change in audit["status_changes"]:
            incident = by_id[change["incident_id"]]
            self.assertEqual(change["before"], {"status": "open", "resolved_at": None})
            self.assertEqual(change["after"], {"status": "resolved", "resolved_at": incident["resolved_at"]})
            closing = next(update for update in incident["updates"] if update["slack_ts"] == change["slack_ts"])
            self.assertEqual(closing["at"], incident["resolved_at"])
        self.assertEqual(
            {entry["incident_id"] for entry in audit["events"] if entry.get("review")},
            {"LH-0443", "LH-0446", "LH-0447", "LH-0438"},
        )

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
            "Marked resolved by mistake", "No evidence that the problem is resolved.",
            "Resolved in the system by accident", "I think it is resolved.",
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

    def test_uncertain_resolution_leaves_open_incident_with_review(self):
        # Only a clear confirmation closes a thread, even when earlier updates sound final.
        root = "1796605500.000001"
        events = [(PORTO, message(root, "Water issue")),
                  (PORTO, message("1796605501.000001", "Marked resolved by mistake", parent=root)),
                  (PORTO, message("1796605502.000001", "No evidence that the problem is resolved.", parent=root))]
        board, audit = recover({"incidents": []}, events, {})
        self.assertEqual(board["incidents"][0]["status"], "open")
        self.assertEqual(audit["status_changes"], [])
        self.assertTrue(all(event.get("review") for event in audit["events"][1:]))
        events.append((PORTO, message("1796605503.000001", "The issue has been resolved.", parent=root)))
        board, audit = recover(board, events, {})
        self.assertEqual(board["incidents"][0]["status"], "resolved")
        self.assertEqual(len(audit["status_changes"]), 1)

    def test_repeated_recovery_is_identical(self):
        # Replay against the candidate with reversed input order to check for duplicate changes.
        corrected, first_audit = recover(self.board, self.events, self.names)
        repeated, audit = recover(corrected, list(reversed(self.events)), self.names)
        self.assertEqual(repeated, corrected)
        self.assertEqual(audit["counts"], {"skip": 49})
        self.assertEqual(audit["skip_reasons"]["already_present"], 46)
        self.assertEqual(audit["status_changes"], [])
        self.assertEqual(audit["outstanding_reviews"], first_audit["outstanding_reviews"])
        self.assertEqual(len([event for event in audit["events"] if event.get("review")]), 4)

    def test_outstanding_review_survives_partial_export_and_clears_after_edit(self):
        root = "1796605500.000001"
        reply = "1796605560.000001"
        events = [(PORTO, message(root, "Leak")),
                  (PORTO, message(reply, "Marked resolved by mistake", parent=root))]
        board, first = recover({"incidents": []}, events, {})
        replayed, partial = recover(board, [], {})
        self.assertEqual(replayed, board)
        self.assertEqual(partial["events"], [])
        self.assertEqual(partial["outstanding_reviews"], first["outstanding_reviews"])
        self.assertEqual(len(partial["outstanding_reviews"]), 1)
        edited = (PORTO, message(reply, "Resolved.", parent=root, edited="1796605620.000001"))
        corrected, audit = recover(board, [edited], {})
        self.assertEqual(corrected["incidents"][0]["status"], "resolved")
        self.assertEqual(audit["outstanding_reviews"], [])
        # A stale replay must use the current board text when reporting review needs.
        _, stale = recover(corrected, [events[1]], {})
        self.assertEqual(stale["outstanding_reviews"], [])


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

    def test_new_export_adds_late_records_without_renumbering(self):
        # An overlapping export supplies an older unseen root, older reply and duplicate reply.
        root_ts = "1796605500.000002"
        initial = [
            (PORTO, message(root_ts, "First known incident")),
            (PORTO, message("1796605500.000005", "Later update", parent=root_ts)),
        ]
        board, _ = recover({"incidents": []}, initial, {})
        board["source_metadata"] = {"snapshot": "original"}
        board["incidents"][0]["custom_field"] = "preserve this"
        new_root = "1796605500.000001"
        earlier_reply = (PORTO, message("1796605500.000003", "Earlier update", parent=root_ts))
        newer = initial + [(LISBON, message(new_root, "Older unseen incident", parent=new_root)),
                           earlier_reply, earlier_reply]
        result, audit = recover(board, newer, {})
        original, added = result["incidents"]
        self.assertEqual(result["source_metadata"], board["source_metadata"])
        self.assertEqual(original["custom_field"], "preserve this")
        self.assertEqual((original["id"], added["id"]), ("LH-0001", "LH-0002"))
        self.assertEqual(added["slack_ts"], new_root)
        self.assertEqual(added["reported_at"], "2026-12-07T01:05:00Z")
        self.assertEqual([update["text"] for update in original["updates"]], ["Earlier update", "Later update"])
        self.assertEqual(audit["counts"], {"add_incident": 1, "add_update": 1, "skip": 3})
        repeated, repeat_audit = recover(result, newer, {})
        self.assertEqual(repeated, result)
        self.assertEqual(repeat_audit["counts"], {"skip": 5})

    def test_late_earlier_confirmation_reconciles_resolution_time(self):
        root = "1796605500.000001"
        later = (PORTO, message("1796605620.000001", "Resolved.", parent=root))
        earlier = (PORTO, message("1796605560.000001", "Resolved.", parent=root))
        board, _ = recover({"incidents": []}, [(PORTO, message(root, "Leak")), later], {})
        corrected, audit = recover(board, [earlier], {})
        self.assertEqual(corrected["incidents"][0]["resolved_at"], "2026-12-07T01:06:00Z")
        self.assertEqual(audit["status_changes"][0]["reason"], "earlier_resolution_confirmation")
        self.assertEqual(audit["status_changes"][0]["before"]["resolved_at"], "2026-12-07T01:07:00Z")
        self.assertEqual(recover(corrected, [earlier, later], {})[0], corrected)
        self.assertEqual(recover(corrected, [later], {})[1]["status_changes"], [])

    def test_earlier_confirmation_from_edit_and_historical_closure(self):
        root = "1796605500.000001"
        original = [(PORTO, message(root, "Leak")),
                    (PORTO, message("1796605560.000001", "Checking", parent=root)),
                    (PORTO, message("1796605620.000001", "Resolved.", parent=root))]
        board, _ = recover({"incidents": []}, original, {})
        edit = (PORTO, message("1796605560.000001", "Resolved.", parent=root,
                              edited="1796605680.000001"))
        corrected, audit = recover(board, [edit], {})
        self.assertEqual(corrected["incidents"][0]["resolved_at"], "2026-12-07T01:06:00Z")
        self.assertEqual(audit["status_changes"][0]["reason"], "earlier_resolution_confirmation")
        # A board can retain a prior closure whose proof has aged out of the stored thread.
        board["incidents"][0]["updates"] = []
        updated, audit = recover(board, [(PORTO, message("1796605680.000001", "Checked", parent=root))], {})
        self.assertEqual(updated["incidents"][0]["resolved_at"], "2026-12-07T01:07:00Z")
        self.assertEqual(audit["status_changes"], [])

    def test_noise_and_supported_event_types_are_audited(self):
        # Exercise event types that are absent from the supplied three exports.
        events = [
            (PORTO, {**message("1796605500.000001", "Left"), "subtype": "channel_leave"}),
            (PORTO, {**message("1796605500.000002", "Reaction"), "type": "reaction_added"}),
            (PORTO, {**message("1796605500.000003", "Deleted"), "subtype": "message_deleted"}),
            (PORTO, {"type": "message", "ts": "1796605500.000004", "text": "Standup",
                     "bot_id": "B01", "subtype": "bot_message"}),
            (PORTO, {"type": "message", "ts": "1796605500.000005", "text": "Incident file",
                     "username": "Guest support", "subtype": "file_share"}),
            (PORTO, {"type": "message", "ts": "1796605500.000006", "text": "Incident bot",
                     "bot_id": "B02", "subtype": "bot_message"}),
        ]
        result, audit = recover({"incidents": []}, events, {"B01": "Standup reminder", "B02": "Helpdesk incident alert"})
        self.assertEqual(audit["skip_reasons"], {
            "channel_membership": 1, "unsupported_event_type": 1,
            "unsupported_message_subtype": 1, "standup_reminder": 1,
        })
        self.assertEqual(audit["counts"], {"add_incident": 2, "skip": 4})
        self.assertEqual([incident["reported_by"] for incident in result["incidents"]],
                         ["Guest support", "Helpdesk incident alert"])

    def test_orphan_replies_cannot_attach_to_wrong_channel_or_another_reply(self):
        root_ts = "1796605500.000001"
        reply_ts = "1796605500.000002"
        events = [
            (PORTO, message(root_ts, "Porto root")),
            (PORTO, message(reply_ts, "Valid update", parent=root_ts)),
            (LISBON, message("1796605500.000003", "Wrong channel", parent=root_ts)),
            (PORTO, message("1796605500.000004", "Parent is a reply", parent=reply_ts)),
        ]
        result, audit = recover({"incidents": []}, events, {})
        self.assertEqual(len(result["incidents"]), 1)
        self.assertEqual(len(result["incidents"][0]["updates"]), 1)
        self.assertEqual(audit["skip_reasons"], {"orphan_reply": 2})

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

        # The same identity cannot appear as both an incident root and a reply.
        duplicated = deepcopy(self.board)
        incident = duplicated["incidents"][0]
        incident["updates"][0]["slack_ts"] = incident["slack_ts"]
        with self.assertRaisesRegex(ValueError, "Duplicate Slack event"):
            recover(duplicated, self.events, self.names)

    def test_retracting_one_resolution_preserves_another_confirmation(self):
        # A second valid confirmation still closes the incident if the first is retracted.
        root_ts = "1796605500.000001"
        reply_ts = "1796605560.000001"
        events = [
            (PORTO, message(root_ts, "Resolved in root text only")),
            (PORTO, message(reply_ts, "Resolved", parent=root_ts)),
            (PORTO, message("1796605620.000001", "Resolved", parent=root_ts)),
        ]
        root_board, _ = recover({"incidents": []}, events[:1], {})
        self.assertEqual(root_board["incidents"][0]["status"], "open")
        board, _ = recover(root_board, events, {})
        self.assertEqual(board["incidents"][0]["resolved_at"], "2026-12-07T01:06:00Z")
        correction = (PORTO, message(reply_ts, "Not resolved yet", parent=root_ts,
                                     edited="1796605680.000001"))
        result, audit = recover(board, [correction], {})
        self.assertEqual(result["incidents"][0]["status"], "resolved")
        self.assertEqual(result["incidents"][0]["resolved_at"], "2026-12-07T01:07:00Z")
        self.assertEqual(audit["status_changes"][0]["reason"], "corrected_resolution_edit")

    def test_rejects_invalid_board_shape(self):
        # Reject malformed incident objects and replies missing required display fields.
        with self.assertRaisesRegex(ValueError, "must be objects"):
            recover({"incidents": [None]}, self.events, self.names)
        broken = deepcopy(self.board)
        del broken["incidents"][0]["updates"][0]["at"]
        with self.assertRaisesRegex(ValueError, "Missing update fields"):
            recover(broken, self.events, self.names)

    def test_rejects_invalid_board_channel_and_display_times(self):
        # A candidate must never import unknown channels or misleading display timestamps.
        for field, value in (("channel", "incidents-unknown"), ("channel", None),
                             ("reported_at", "yesterday"), ("reported_at", "2026-12-05T11:06:00Z")):
            broken = deepcopy(self.board)
            broken["incidents"][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                recover(broken, [], {})
        broken = deepcopy(self.board)
        broken["incidents"][0]["updates"][0]["at"] = "2026-12-05T99:00:00Z"
        with self.assertRaisesRegex(ValueError, "Invalid at"):
            recover(broken, [], {})
        self.assertEqual(recover(self.board, [], {})[0], self.board)

    def test_rejects_inconsistent_board_resolution_fields(self):
        for status, resolved_at in (("resolved", None), ("resolved", "bad date"),
                                    ("resolved", "2026-12-05T10:00:00Z"),
                                    ("open", "2026-12-05T16:00:00Z")):
            broken = deepcopy(self.board)
            broken["incidents"][0].update(status=status, resolved_at=resolved_at)
            with self.subTest(status=status, resolved_at=resolved_at), self.assertRaises(ValueError):
                recover(broken, [], {})
        self.assertEqual(recover(self.board, [], {})[0], self.board)

    def test_rejects_invalid_event_timestamps_and_edits(self):
        # Invalid precise timestamps or edit metadata cannot produce a partial candidate.
        malformed = [
            message("1796605500.1", "Short fractional timestamp"),
            message("invalid", "Invalid identity"),
            message("1796605500.000001", "Edit before original", edited="1796605499.000001"),
            {**message("1796605500.000001", "Invalid edit"), "edited": []},
            {**message("1796605500.000001", "Invalid text"), "text": 42},
        ]
        original = deepcopy(self.board)
        for event in malformed:
            with self.subTest(event=event), self.assertRaises(ValueError):
                recover(self.board, [(PORTO, event)], self.names)
            self.assertEqual(self.board, original)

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
        # Use temporary output directories and compare all source files byte for byte.
        originals = {path: path.read_bytes() for path in [BOARD, *SLACK.glob("*.json")]}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "first"
            with redirect_stdout(StringIO()):
                self.assertEqual(main(["recover", "--board", str(BOARD), "--slack-dir", str(SLACK),
                                       "--output-dir", str(output)]), 0)
            audit = read_json(output / "audit.json")
            self.assertEqual(audit["input_events"], 49)
            self.assertEqual(audit["counts"], {"add_incident": 10, "add_update": 24, "skip": 15})
            self.assertEqual(len(read_json(output / "board.json")["incidents"]), 20)
            repeat = Path(directory) / "repeat"
            repeat_audit = recover_files(output / "board.json", SLACK, repeat)
            self.assertEqual(repeat_audit["counts"], {"skip": 49})
            for filename in ("board.json", "handover.md"):
                self.assertEqual((output / filename).read_bytes(), (repeat / filename).read_bytes())
            # A second run targeting its own input board must fail before modifying the file.
            corrected = (output / "board.json").read_bytes()
            with redirect_stderr(StringIO()) as error:
                self.assertEqual(main(["recover", "--board", str(output / "board.json"),
                                       "--slack-dir", str(SLACK), "--output-dir", str(output)]), 2)
            self.assertIn("Output must be separate", error.getvalue())
            self.assertEqual((output / "board.json").read_bytes(), corrected)
            for path, original in originals.items():
                self.assertEqual(path.read_bytes(), original)

    def test_invalid_file_inputs_fail_without_writing_candidate(self):
        # A corrupt board, missing export or invalid user/channel list must fail before writing.
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            broken = base / "broken.json"
            broken.write_text("{", encoding="utf-8")
            invalid_users = base / "invalid-users"
            invalid_users.mkdir()
            (invalid_users / "users.json").write_text("{}", encoding="utf-8")
            invalid_channel = base / "invalid-channel"
            invalid_channel.mkdir()
            (invalid_channel / "users.json").write_text("[]", encoding="utf-8")
            (invalid_channel / f"{LISBON}.json").write_text("[null]", encoding="utf-8")
            output = base / "output"
            for board_path, slack_dir in (
                (broken, SLACK), (BOARD, base / "missing"),
                (BOARD, invalid_users), (BOARD, invalid_channel),
            ):
                with self.subTest(board=board_path, slack=slack_dir), redirect_stderr(StringIO()) as error:
                    result = main(["recover", "--board", str(board_path), "--slack-dir", str(slack_dir),
                                   "--output-dir", str(output)])
                    self.assertEqual(result, 2)
                    self.assertIn("Lighthouse recover failed", error.getvalue())
                    self.assertFalse(output.exists())

    def test_atomic_output_replacement_failure_retains_previous_file(self):
        # Simulate the last filesystem step failing after the temporary file was written.
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "board.json"
            target.write_text("previous board", encoding="utf-8")
            with patch.object(Path, "replace", side_effect=OSError("simulated failure")):
                with self.assertRaisesRegex(OSError, "simulated failure"):
                    write_text(target, "new board")
            self.assertEqual(target.read_text(encoding="utf-8"), "previous board")
            self.assertEqual(list(target.parent.iterdir()), [target])


if __name__ == "__main__":
    # Also allow direct execution of this test module.
    unittest.main()
