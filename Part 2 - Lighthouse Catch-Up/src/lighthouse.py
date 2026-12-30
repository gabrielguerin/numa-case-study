"""Recover Lighthouse from a local Slack export and an existing board."""

import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile

# Keep both documented entry points working: `python3 src/lighthouse.py` and imports
# from the test suite. Direct execution starts with src/ on Python's search path.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.health import check_health, parse_log_time, utc_text
from src.handover import build_handover
from src.records import (
    CHANNELS, POSSIBLE_REOPEN, RELATED_REPORT, RESOLVED_WORD, confirms_resolution, event_key,
    iso_time, nonblank, slack_time,
)


# Board validation and lookup.


def board_index(board):
    """Index roots and replies together, so no event can be represented twice."""
    if not isinstance(board, dict) or not isinstance(board.get("incidents"), list):
        raise ValueError("Board must contain an incidents list")

    index = {}
    ids = set()
    highest_id = 0
    for incident in board["incidents"]:
        # Track numeric IDs so the next root can follow the highest existing ID.
        if not isinstance(incident, dict):
            raise ValueError("Board incidents must be objects")
        incident_id = incident.get("id", "")
        match = re.fullmatch(r"LH-(\d+)", incident_id) if isinstance(incident_id, str) else None
        if not match or int(match[1]) in ids:
            raise ValueError(f"Invalid or duplicate incident ID: {incident_id!r}")
        number = int(match[1])
        ids.add(number)
        highest_id = max(highest_id, number)
        if incident.get("status") not in ("open", "resolved"):
            raise ValueError(f"Invalid status for {incident_id}")
        # Check the fields needed for recovery and the day-team handover.
        if (
            "resolved_at" not in incident
            or not isinstance(incident.get("updates"), list)
            or not isinstance(incident.get("reported_at"), str)
            or not isinstance(incident.get("reported_by"), str)
        ):
            raise ValueError(f"Missing board fields for {incident_id}")

        # The importer trusts status and display times, so reject inconsistent records.
        resolved_at = incident["resolved_at"]
        if incident["status"] == "resolved":
            if not isinstance(resolved_at, str):
                raise ValueError(f"Missing resolution time for {incident_id}")
            try:
                resolved_time = datetime.strptime(resolved_at, "%Y-%m-%dT%H:%M:%SZ")
                if resolved_time.strftime("%Y-%m-%dT%H:%M:%SZ") != resolved_at:
                    raise ValueError("Noncanonical UTC time")
                if resolved_at < incident["reported_at"]:
                    raise ValueError("Resolution predates incident")
            except ValueError as error:
                raise ValueError(f"Invalid resolution time for {incident_id}: {resolved_at!r}") from error
        elif resolved_at is not None:
            raise ValueError(f"Open incident {incident_id} must have null resolved_at")

        # Roots and replies share one index. Each entry points to its owning incident
        # and the actual event object, allowing an edit to update the board in place.
        for record in [incident, *incident["updates"]]:
            if not isinstance(record, dict):
                raise ValueError(f"Board event must be an object: {incident_id}")
            if record is not incident and (
                not isinstance(record.get("at"), str) or not isinstance(record.get("by"), str)
            ):
                raise ValueError(f"Missing update fields for {incident_id}")
            key = event_key(incident.get("channel"), record.get("slack_ts"))
            if key in index:
                raise ValueError(f"Duplicate Slack event in board: {key}")
            display_field = "reported_at" if record is incident else "at"
            if record[display_field] != iso_time(record["slack_ts"]):
                raise ValueError(f"Invalid {display_field} for {incident_id}: {record[display_field]!r}")
            if not isinstance(record.get("text"), str):
                raise ValueError(f"Missing text in board event: {key}")
            if "slack_edited_ts" in record:
                slack_time(record["slack_edited_ts"])
            index[key] = (incident, record)
    return index, highest_id


# Slack event filtering and conversion to board fields.


def author_name(message, names):
    # Slack exports may identify humans by user ID and automated authors by bot ID.
    # Preserve the available attribution even when a user or directory name is blank.
    author = nonblank(message.get("user")) or nonblank(message.get("bot_id"))
    return nonblank(names.get(author)) or nonblank(message.get("username")) or author or "Unknown author"


def ignore_reason(message, names):
    # Keep Helpdesk bot alerts as incidents and skip the noise specified in Marco's notes.
    if message.get("type") != "message":
        return "unsupported_event_type"
    if message.get("subtype") in ("channel_join", "channel_leave"):
        return "channel_membership"
    if author_name(message, names).casefold() == "standup reminder":
        return "standup_reminder"
    if message.get("subtype") not in (None, "bot_message", "file_share"):
        return "unsupported_message_subtype"
    return None


def edit_time(message):
    # Slack preserves the original message timestamp and records edits separately.
    edited = message.get("edited")
    if edited is None:
        return None
    if not isinstance(edited, dict):
        raise ValueError("Slack edited metadata must be an object")
    timestamp = edited.get("ts")
    slack_time(timestamp)
    if slack_time(timestamp) < slack_time(message["ts"]):
        raise ValueError("Slack edit predates original message")
    return timestamp


def event_fields(message):
    # Roots and replies share these fields. Keep edit metadata for future replay checks.
    text = message.get("text")
    if not isinstance(text, str):
        raise ValueError(f"Invalid Slack text at {message['ts']}")
    fields = {"slack_ts": message["ts"], "text": text}
    edited_at = edit_time(message)
    if edited_at is not None:
        fields["slack_edited_ts"] = edited_at
    return fields


# Status transitions, existing-message edits and review flags.


def refresh_status(incident, audit_event, status_changes, invalidated=False):
    previous = (incident["status"], incident["resolved_at"])
    # Exact ordering also works when an older board stored replies out of order.
    resolution = min(
        (update for update in incident["updates"] if confirms_resolution(update["text"])),
        key=lambda update: slack_time(update["slack_ts"]), default=None,
    )
    # Preserve historical closures unless retracted, but accept newly discovered earlier proof.
    if previous[0] == "resolved" and not invalidated:
        if resolution is None or resolution["at"] >= previous[1]:
            return
    if resolution:
        incident["status"] = "resolved"
        incident["resolved_at"] = resolution["at"]
    else:
        incident["status"] = "open"
        incident["resolved_at"] = None
    current = (incident["status"], incident["resolved_at"])
    # Record actual transitions with both states, including edits that reopen an incident.
    if current != previous:
        reason = "confirmed_resolution"
        if invalidated:
            reason = "corrected_resolution_edit"
        elif previous[0] == "resolved":
            reason = "earlier_resolution_confirmation"
        status_changes.append({
            "incident_id": incident["id"],
            "channel": audit_event["channel"],
            "slack_ts": audit_event["slack_ts"],
            "reason": reason,
            "before": {"status": previous[0], "resolved_at": previous[1]},
            "after": {"status": current[0], "resolved_at": current[1]},
        })


def reconcile_existing(incident, record, message, audit_event, status_changes):
    """Only a confirmed newer edit may replace the content of a known event."""
    audit_event["incident_id"] = incident["id"]
    fields = event_fields(message)
    # Object identity distinguishes an incident root from one of its update records.
    is_root = record is incident
    parent = message.get("thread_ts", message["ts"])
    # A known event must keep its original thread relationship when replayed.
    if is_root != (parent == message["ts"]):
        raise ValueError(f"Conflicting Slack identity: root/reply collision at {message['ts']}")
    if slack_time(parent) > slack_time(message["ts"]):
        raise ValueError(f"Slack reply at {message['ts']} is before its parent {parent}")
    if parent != incident["slack_ts"]:
        audit_event.update(
            action="skip", reason="conflicting_thread",
            parent_slack_ts=parent, board_parent_slack_ts=incident["slack_ts"],
        )
        return

    # A newer edit timestamp is evidence that the exported text supersedes the board.
    previous_edit = record.get("slack_edited_ts")
    incoming_edit = fields.get("slack_edited_ts")
    newer_edit = incoming_edit is not None and (
        previous_edit is None or slack_time(incoming_edit) > slack_time(previous_edit)
    )
    if not newer_edit:
        reason = "already_present" if fields["text"] == record["text"] else "conflicting_or_stale_text"
        audit_event.update(action="skip", reason=reason)
        if reason == "conflicting_or_stale_text":
            audit_event.update(board_text=record["text"], export_text=fields["text"])
        return

    # Identify whether a correction removes the reply that originally closed this incident.
    invalidated = (
        not is_root
        and incident["status"] == "resolved"
        and incident["resolved_at"] == record["at"]
        and confirms_resolution(record["text"])
        and not confirms_resolution(fields["text"])
    )
    previous_text = record["text"]
    record.update(fields)
    audit_event.update(
        action="edit_incident" if is_root else "edit_update",
        reason="newer_slack_edit",
        previous_text=previous_text,
        corrected_text=record["text"],
        edited_at=incoming_edit,
    )
    if not is_root:
        refresh_status(incident, audit_event, status_changes, invalidated)


def review_flags(incident, record):
    """Derive review needs from the text actually retained on the board."""
    text = record["text"]
    flags = []
    if not text.strip():
        flags.append("Empty message text; verify manually.")
    if record is not incident:
        if RESOLVED_WORD.search(text) and not confirms_resolution(text):
            flags.append("Ambiguous resolution language; verify status manually.")
        if RELATED_REPORT.search(text):
            flags.append("Possible related incident; verify manually and retain separate source IDs.")
        if incident["status"] == "resolved" and POSSIBLE_REOPEN.search(text):
            flags.append("Possible reopening; verify status manually.")
    return flags


def flag_review(incident, record, audit_event):
    # Overlapping records still need review even when no new board change is necessary.
    if audit_event["reason"] in ("conflicting_thread", "conflicting_or_stale_text"):
        return
    flags = review_flags(incident, record)
    if flags:
        audit_event["review"] = flags
    if record is not incident and incident["status"] == "resolved" and POSSIBLE_REOPEN.search(record["text"]):
        audit_event.setdefault("warnings", []).append("possible_reopen")


# Main reconciliation algorithm.


def recover(board, events, names):
    """Return a corrected board and an audit without mutating either input."""
    # Work on an independent copy to retain source state even if reconciliation fails.
    corrected = deepcopy(board)
    index, highest_id = board_index(corrected)
    records = []
    status_changes = []
    seen = {}
    existing_keys = set(index)

    # Global timestamp order gives deterministic new IDs, independent of file order.
    for channel, message in sorted(events, key=lambda item: (slack_time(item[1].get("ts")), item[0])):
        timestamp = message["ts"]
        key = event_key(channel, timestamp)
        audit_event = {"channel": channel, "slack_ts": timestamp}
        # Add one audit record per export event; the branches below fill in its disposition.
        records.append(audit_event)
        ignored = ignore_reason(message, names)
        if ignored:
            audit_event.update(action="skip", reason=ignored)
            continue
        # Fallback attribution retains the incident and tells reviewers why a name is missing.
        author_id = nonblank(message.get("user")) or nonblank(message.get("bot_id"))
        if author_id and author_id not in names:
            audit_event["warnings"] = ["unknown_user"]
        elif not author_id and not nonblank(message.get("username")):
            audit_event["warnings"] = ["missing_author"]
        # A valid Slack event can lack text (for example, an attachment-only post).
        # Normalize absent/null text once for all reconciliation and audit paths.
        if message.get("text") is None:
            message = {**message, "text": ""}
        # A missing thread_ts or one equal to ts identifies a top-level incident.
        # An invalid supplied reference is an audited record failure, not a new root.
        parent = message.get("thread_ts", timestamp)
        try:
            slack_time(parent)
        except ValueError:
            audit_event.update(
                action="skip", reason="invalid_thread_parent", parent_slack_ts=parent,
                author=author_name(message, names), text=message["text"],
                review=["Invalid thread parent; verify manually."],
            )
            continue
        # Exact consecutive copies are auditable; on a new identity, conflicting
        # input records have no trusted board version to reconcile against.
        if key in seen and message != seen[key] and key not in existing_keys:
            raise ValueError(f"Conflicting Slack identity in export: {key}")
        if key in seen and message == seen[key]:
            audit_event.update(action="skip", reason="duplicate_in_export")
            if key in index:
                incident, record = index[key]
                audit_event["incident_id"] = incident["id"]
                flag_review(incident, record, audit_event)
            continue
        seen[key] = message
        if key in index:
            # Reconcile the entire overlapping export, including events already on the board.
            incident, record = index[key]
            reconcile_existing(incident, record, message, audit_event, status_changes)
        elif parent == timestamp:
            # Create a new incident using the next available ID, leaving earlier IDs stable.
            highest_id += 1
            incident = {
                "id": f"LH-{highest_id:04d}",
                "channel": channel,
                **event_fields(message),
                "reported_at": iso_time(timestamp),
                "reported_by": author_name(message, names),
                "status": "open",
                "resolved_at": None,
                "updates": [],
            }
            corrected["incidents"].append(incident)
            index[key] = (incident, incident)
            audit_event.update(action="add_incident", reason="new_root", incident_id=incident["id"])
        else:
            # A reply cannot predate its parent, even if the parent is missing.
            if slack_time(parent) > slack_time(timestamp):
                raise ValueError(f"Slack reply at {timestamp} is before its parent {parent}")
            # Replies must attach to a root from the same channel, even if it predates the outage.
            parent_record = index.get((channel, parent))
            # A root has the same object in both index positions; a reply does not.
            if parent_record is None or parent_record[0] is not parent_record[1]:
                # Preserve orphan details in the audit so a human can find the missing parent.
                audit_event.update(
                    action="skip", reason="orphan_reply", parent_slack_ts=parent,
                    author=author_name(message, names), text=message.get("text"),
                )
                continue
            incident = parent_record[0]
            update = {
                **event_fields(message),
                "at": iso_time(timestamp),
                "by": author_name(message, names),
            }
            incident["updates"].append(update)
            # An overlapping export can introduce an older reply into an existing thread.
            incident["updates"].sort(key=lambda item: slack_time(item["slack_ts"]))
            index[key] = (incident, update)
            audit_event.update(action="add_update", reason="thread_reply", incident_id=incident["id"])
            refresh_status(incident, audit_event, status_changes)
        flag_review(*index[key], audit_event)

    # Validate again and include review needs from retained records outside this export.
    index, _ = board_index(corrected)
    outstanding_reviews = []
    for (channel, timestamp), (incident, record) in index.items():
        flags = review_flags(incident, record)
        if flags:
            outstanding_reviews.append({
                "incident_id": incident["id"], "channel": channel, "slack_ts": timestamp,
                "text": record["text"], "review": flags,
            })
    # Derive report totals from actual event dispositions so the counts reconcile.
    audit = {
        "input_events": len(records),
        "counts": dict(sorted(Counter(record["action"] for record in records).items())),
        "skip_reasons": dict(sorted(Counter(
            record["reason"] for record in records if record["action"] == "skip"
        ).items())),
        "status_changes": status_changes,
        "outstanding_reviews": outstanding_reviews,
        "events": records,
    }
    return corrected, audit


# Local input loading and safe output writing.


def read_json(path):
    with path.open(encoding="utf-8") as source:
        return json.load(source)


def load_slack(slack_dir):
    # Build a user/bot ID lookup for readable attribution in the board and reports.
    users = read_json(slack_dir / "users.json")
    if not isinstance(users, list) or any(
        not isinstance(user, dict) or not isinstance(user.get("id"), str) for user in users
    ):
        raise ValueError("users.json must contain a list of user objects with IDs")
    names = {}
    for user in users:
        user_id = user["id"]
        if user_id in names:
            raise ValueError(f"Duplicate user ID: {user_id!r}")
        names[user_id] = nonblank(user.get("real_name")) or nonblank(user.get("name")) or user_id
    events = []
    # Each export file represents one channel; attach that context to every message.
    for channel in CHANNELS:
        messages = read_json(slack_dir / f"{channel}.json")
        if not isinstance(messages, list) or any(not isinstance(message, dict) for message in messages):
            raise ValueError(f"{channel}.json must contain a list of message objects")
        events.extend((channel, message) for message in messages)
    return events, names


def write_text(path, text):
    """Replace each output atomically, leaving the previous file intact on write errors."""
    temporary_path = None
    try:
        # A temporary file in the same directory allows an atomic filesystem replacement.
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(text)
        temporary_path.replace(path)
    finally:
        # Clean up a temporary file if writing or replacement failed.
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def write_json(path, value):
    # Indentation aids manual inspection; UTF-8 preserves names and incident messages.
    write_text(path, json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def recover_files(board_path, slack_dir, output_dir, cutoff=None):
    # Resolve paths before comparison so alternate spellings and symlinks are checked.
    input_paths = {board_path.resolve(), (slack_dir / "users.json").resolve()}
    input_paths.update((slack_dir / f"{channel}.json").resolve() for channel in CHANNELS)
    for name in ("board.json", "audit.json", "handover.md"):
        if (output_dir / name).resolve() in input_paths:
            raise ValueError("Output must be separate from input files")

    # Complete reconciliation before creating outputs, so invalid input cannot produce a candidate.
    board = read_json(board_path)
    events, names = load_slack(slack_dir)
    corrected, audit = recover(board, events, names)
    # The original pack specifies the export end, which is later than its last message.
    if cutoff is None and slack_dir.resolve() == Path(__file__).resolve().parents[1] / "data/slack_export":
        cutoff = "2026-12-07T07:30:00Z"
    if cutoff is not None:
        cutoff_time = parse_log_time(cutoff)
        if any(slack_time(message["ts"]) > Decimal(str(cutoff_time.timestamp())) for _, message in events):
            raise ValueError("Export contains events after the supplied cutoff")
        cutoff = utc_text(cutoff_time)
    output_dir.mkdir(parents=True, exist_ok=True)
    # Write supporting reports before the candidate import file.
    write_json(output_dir / "audit.json", audit)
    write_text(output_dir / "handover.md", build_handover(corrected, cutoff))
    write_json(output_dir / "board.json", corrected)
    return audit


# Command-line entry point.


def main(argv=None):
    # The two subcommands share one CLI. Defaults are relative to the Part 2 directory.
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    recovery = commands.add_parser("recover", help="Recover a board and audit the result")
    recovery.add_argument("--board", type=Path, default=Path("data/lighthouse/board.json"))
    recovery.add_argument("--slack-dir", type=Path, default=Path("data/slack_export"))
    recovery.add_argument("--output-dir", type=Path, default=Path("output"))
    recovery.add_argument("--cutoff", help="Export end as a UTC timestamp (original pack: 07:30; custom exports: supply their end)")
    health = commands.add_parser("check", help="Check the Slack poller log")
    health.add_argument("--log", type=Path, default=Path("data/lighthouse/lighthouse.log"))
    health.add_argument("--as-of", help="Time to check, e.g. 2026-12-07T07:30:05Z (defaults to UTC now)")
    health.add_argument("--stale-after-seconds", type=int, default=300,
                        help="Maximum age of a full successful poll (default: 300 seconds)")
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            as_of = args.as_of or datetime.now(timezone.utc).isoformat()
            result = check_health(args.log.read_text(encoding="utf-8"), as_of, args.stale_after_seconds)
            # A nonzero status is the alert stub, suitable for a scheduled check.
            print(json.dumps(result, indent=2))
            return 0 if result["healthy"] else 1
        audit = recover_files(args.board, args.slack_dir, args.output_dir, args.cutoff)
        print(f"Recovered {audit['input_events']} export records: {audit['counts']}")
        print(f"Board, audit and handover written to {args.output_dir}")
        return 0
    except (OSError, ValueError, KeyError) as error:
        # Exit 2 identifies invalid inputs or execution errors, distinct from a health alert.
        print(f"Lighthouse {args.command} failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    # Run the CLI only when executed directly, allowing tests to import its functions.
    raise SystemExit(main())
