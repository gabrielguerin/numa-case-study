"""Recover Lighthouse from a local Slack export and an existing board."""

import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile


CHANNELS = ("incidents-lisbon", "incidents-porto", "incidents-seville")
RESOLVED_WORD = re.compile(r"\bresolved\b", re.IGNORECASE)
UNCERTAIN_RESOLUTION = re.compile(
    r"\b(?:not|never|will|would|should|could|may|might|if|whether|when|once|"
    r"unless|yet|pending|expected|hopefully|cannot|can't|unconfirmed|reopened|"
    r"recurred|returned|again|ongoing|but|to be|no longer)\b|\?",
    re.IGNORECASE,
)
RELATED_REPORT = re.compile(
    r"\b(?:same as (?:my|our|the) (?:post|report|incident)|"
    r"see (?:my|the) (?:new |earlier )?(?:post|report|incident))\b",
    re.IGNORECASE,
)


def slack_time(value):
    """Use exact Slack timestamps for ordering and reject malformed identities."""
    if not isinstance(value, str) or not re.fullmatch(r"\d+\.\d{6}", value):
        raise ValueError(f"Invalid Slack timestamp: {value!r}")
    return Decimal(value)


def iso_time(value):
    # The board format displays seconds; slack_ts retains the exact identity.
    return datetime.fromtimestamp(int(slack_time(value)), timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def confirms_resolution(text):
    """Accept definite resolution statements, excluding questions and prospects."""
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    # A later statement about resolution can correct an earlier one in the same reply.
    for sentence in reversed(sentences):
        if RESOLVED_WORD.search(sentence):
            return not UNCERTAIN_RESOLUTION.search(sentence)
    return False


def event_key(channel, timestamp):
    if not isinstance(channel, str) or not channel:
        raise ValueError("An event must have a channel")
    slack_time(timestamp)
    return channel, timestamp


def board_index(board):
    """Index roots and replies together, so no event can be represented twice."""
    if not isinstance(board, dict) or not isinstance(board.get("incidents"), list):
        raise ValueError("Board must contain an incidents list")

    index = {}
    ids = set()
    highest_id = 0
    for incident in board["incidents"]:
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
        if (
            "resolved_at" not in incident
            or not isinstance(incident.get("updates"), list)
            or not isinstance(incident.get("reported_at"), str)
            or not isinstance(incident.get("reported_by"), str)
        ):
            raise ValueError(f"Missing board fields for {incident_id}")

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
            if not isinstance(record.get("text"), str):
                raise ValueError(f"Missing text in board event: {key}")
            if "slack_edited_ts" in record:
                slack_time(record["slack_edited_ts"])
            index[key] = (incident, record)
    return index, highest_id


def author_name(message, names):
    author = message.get("user") or message.get("bot_id")
    return names.get(author) or message.get("username") or author or "Unknown author"


def ignore_reason(message, names):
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
    text = message.get("text")
    if not isinstance(text, str):
        raise ValueError(f"Missing Slack text at {message['ts']}")
    fields = {"slack_ts": message["ts"], "text": text}
    edited_at = edit_time(message)
    if edited_at is not None:
        fields["slack_edited_ts"] = edited_at
    return fields


def refresh_status(incident, audit_event, status_changes, invalidated=False):
    # Preserve a confirmed board resolution unless its source update was edited.
    previous = (incident["status"], incident["resolved_at"])
    if previous[0] == "resolved" and not invalidated:
        return
    resolution = next(
        (update for update in incident["updates"] if confirms_resolution(update["text"])),
        None,
    )
    if resolution:
        incident["status"] = "resolved"
        incident["resolved_at"] = resolution["at"]
    else:
        incident["status"] = "open"
        incident["resolved_at"] = None
    current = (incident["status"], incident["resolved_at"])
    if current != previous:
        status_changes.append({
            "incident_id": incident["id"],
            "channel": audit_event["channel"],
            "slack_ts": audit_event["slack_ts"],
            "reason": "corrected_resolution_edit" if invalidated else "confirmed_resolution",
            "before": {"status": previous[0], "resolved_at": previous[1]},
            "after": {"status": current[0], "resolved_at": current[1]},
        })


def reconcile_existing(incident, record, message, audit_event, status_changes):
    """Only a confirmed newer edit may replace the content of a known event."""
    audit_event["incident_id"] = incident["id"]
    fields = event_fields(message)
    is_root = record is incident
    parent = message.get("thread_ts") or message["ts"]
    if parent != incident["slack_ts"] or is_root != (parent == message["ts"]):
        audit_event.update(
            action="skip", reason="conflicting_thread",
            parent_slack_ts=parent, board_parent_slack_ts=incident["slack_ts"],
        )
        return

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


def flag_review(message, audit_event):
    if audit_event["action"] not in ("add_update", "edit_update"):
        return
    text = message["text"]
    flags = []
    if RESOLVED_WORD.search(text) and not confirms_resolution(text):
        flags.append("Ambiguous resolution language; verify status manually.")
    if RELATED_REPORT.search(text):
        flags.append("Possible related incident; verify manually and retain separate source IDs.")
    if flags:
        audit_event["review"] = flags


def recover(board, events, names):
    """Return a corrected board and an audit without mutating either input."""
    corrected = deepcopy(board)
    index, highest_id = board_index(corrected)
    records = []
    status_changes = []

    # Global timestamp order gives deterministic new IDs, independent of file order.
    for channel, message in sorted(events, key=lambda item: (slack_time(item[1].get("ts")), item[0])):
        timestamp = message["ts"]
        key = event_key(channel, timestamp)
        audit_event = {"channel": channel, "slack_ts": timestamp}
        records.append(audit_event)
        ignored = ignore_reason(message, names)
        if ignored:
            audit_event.update(action="skip", reason=ignored)
            continue
        parent = message.get("thread_ts") or timestamp
        slack_time(parent)
        if key in index:
            incident, record = index[key]
            reconcile_existing(incident, record, message, audit_event, status_changes)
        elif parent == timestamp:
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
            parent_record = index.get((channel, parent))
            if parent_record is None or parent_record[0] is not parent_record[1]:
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
            incident["updates"].sort(key=lambda item: slack_time(item["slack_ts"]))
            index[key] = (incident, update)
            audit_event.update(action="add_update", reason="thread_reply", incident_id=incident["id"])
            refresh_status(incident, audit_event, status_changes)
        flag_review(message, audit_event)

    board_index(corrected)
    audit = {
        "input_events": len(records),
        "counts": dict(sorted(Counter(record["action"] for record in records).items())),
        "skip_reasons": dict(sorted(Counter(
            record["reason"] for record in records if record["action"] == "skip"
        ).items())),
        "status_changes": status_changes,
        "events": records,
    }
    return corrected, audit


def build_handover(board):
    """List open records with the latest source context, grouped by city."""
    open_incidents = [incident for incident in board["incidents"] if incident["status"] == "open"]
    lines = [
        "# Lighthouse day-team handover (08:00)",
        "",
        f"**{len(open_incidents)} open incident records.** All source times are UTC.",
        "Review reported actions and deadlines with the named contacts. Related reports may describe the same guest issue.",
        "",
    ]
    if not open_incidents:
        lines.append("No open incidents in the reconciled board.")
    for channel in sorted({incident["channel"] for incident in open_incidents}):
        incidents = [incident for incident in open_incidents if incident["channel"] == channel]
        city = channel.removeprefix("incidents-").title()
        lines.extend([f"## {city} ({len(incidents)})", ""])
        for incident in sorted(incidents, key=lambda item: slack_time(item["slack_ts"])):
            reporter = incident["reported_by"]
            reported_at = incident["reported_at"].replace("T", " ").removesuffix("Z")
            issue = " ".join(incident["text"].split())
            lines.append(f"- **{incident['id']}** ({reporter}, {reported_at}). {issue}")
            updates = sorted(incident["updates"], key=lambda item: slack_time(item["slack_ts"]))
            # Include the previous update so a later short message cannot obscure an action or deadline.
            for update in updates[-2:]:
                label = "Latest" if update is updates[-1] else "Previous"
                timestamp = update["at"].replace("T", " ").removesuffix("Z")
                text = " ".join(update["text"].split())
                lines.append(f"  - {label} ({update['by']}, {timestamp}). {text}")
            if not updates:
                lines.append("  - No thread update recorded. Verify with the reporter.")
            if any(RELATED_REPORT.search(update["text"]) for update in updates):
                lines.append("  - Review possible related report in the incident channel.")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def read_json(path):
    with path.open(encoding="utf-8") as source:
        return json.load(source)


def load_slack(slack_dir):
    users = read_json(slack_dir / "users.json")
    if not isinstance(users, list) or any(
        not isinstance(user, dict) or not isinstance(user.get("id"), str) for user in users
    ):
        raise ValueError("users.json must contain a list of user objects with IDs")
    names = {user["id"]: user.get("real_name") or user.get("name") or user["id"] for user in users}
    events = []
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
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(text)
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def write_json(path, value):
    write_text(path, json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def recover_files(board_path, slack_dir, output_dir):
    input_paths = {board_path.resolve(), (slack_dir / "users.json").resolve()}
    input_paths.update((slack_dir / f"{channel}.json").resolve() for channel in CHANNELS)
    for name in ("board.json", "audit.json", "handover.md"):
        if (output_dir / name).resolve() in input_paths:
            raise ValueError("Output must be separate from input files")

    board = read_json(board_path)
    events, names = load_slack(slack_dir)
    corrected, audit = recover(board, events, names)
    output_dir.mkdir(parents=True, exist_ok=True)
    # Write supporting reports before the candidate import file.
    write_json(output_dir / "audit.json", audit)
    write_text(output_dir / "handover.md", build_handover(corrected))
    write_json(output_dir / "board.json", corrected)
    return audit


def parse_log_time(value):
    timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if timestamp.tzinfo is None:
        raise ValueError("Health check requires a timestamp with a time zone")
    return timestamp.astimezone(timezone.utc)


def utc_text(timestamp):
    return timestamp.isoformat().replace("+00:00", "Z") if timestamp is not None else None


def check_health(log, as_of):
    """Alert on poll failures or a missing full, successful poll within five minutes."""
    cutoff = parse_log_time(as_of)
    successes = []
    failures = []
    for line in log.splitlines():
        parts = line.split(maxsplit=2)
        if len(parts) != 3:
            continue
        raw_timestamp, level, detail = parts
        # A successful poll may have zero messages; HTTP uptime is unrelated to ingestion.
        if level == "INFO" and detail.startswith("poll ok"):
            channel_count = re.search(r"\bchannels=(\d+)\b", detail)
            timestamp = parse_log_time(raw_timestamp)
            if timestamp > cutoff:
                continue
            if channel_count and int(channel_count[1]) == len(CHANNELS):
                successes.append(timestamp)
            else:
                failures.append((timestamp, f"Incomplete poll: {detail}"))
        elif level == "ERROR" and (
            "Slack API error" in detail or "poll failed" in detail or "poll skipped" in detail
        ):
            timestamp = parse_log_time(raw_timestamp)
            if timestamp <= cutoff:
                failures.append((timestamp, detail))

    last_success = max(successes, default=None)
    outstanding_errors = sorted(
        (timestamp, detail) for timestamp, detail in failures
        if last_success is None or timestamp >= last_success
    )
    result = {
        "as_of": utc_text(cutoff),
        "last_successful_poll": utc_text(last_success),
    }
    if outstanding_errors:
        first_failure, detail = outstanding_errors[0]
        result.update(
            healthy=False,
            alert="poll_error",
            first_failure_at=utc_text(first_failure),
            detail=detail,
        )
    elif last_success is None:
        result.update(healthy=False, alert="no_successful_poll")
    elif cutoff - last_success >= timedelta(minutes=5):
        result.update(healthy=False, alert="stale_poll")
    else:
        result.update(healthy=True, alert=None)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    recovery = commands.add_parser("recover", help="Recover a board and audit the result")
    recovery.add_argument("--board", type=Path, default=Path("data/lighthouse/board.json"))
    recovery.add_argument("--slack-dir", type=Path, default=Path("data/slack_export"))
    recovery.add_argument("--output-dir", type=Path, default=Path("output"))
    health = commands.add_parser("check", help="Check the Slack poller log")
    health.add_argument("--log", type=Path, default=Path("data/lighthouse/lighthouse.log"))
    health.add_argument("--as-of", help="Time to check, e.g. 2026-12-07T07:30:05Z (defaults to UTC now)")
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            as_of = args.as_of or datetime.now(timezone.utc).isoformat()
            result = check_health(args.log.read_text(encoding="utf-8"), as_of)
            # A nonzero status is the alert stub, suitable for a scheduled check.
            print(json.dumps(result, indent=2))
            return 0 if result["healthy"] else 1
        audit = recover_files(args.board, args.slack_dir, args.output_dir)
        print(f"Recovered {audit['input_events']} export records: {audit['counts']}")
        print(f"Board, audit and handover written to {args.output_dir}")
        return 0
    except (OSError, ValueError, KeyError) as error:
        print(f"Lighthouse {args.command} failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
