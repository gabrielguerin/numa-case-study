"""Run the supplied Better Stays contracts through the real local CLI."""

from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
import sys

try:
    import pytest
except ModuleNotFoundError:
    # The original standard-library unittest workflow remains available.
    from unittest import SkipTest
    raise SkipTest("Install pytest to run the Better Stays fixture contract")

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "tests" / "better_stays_test_fixtures"
sys.path.insert(0, str(PACK))
from fixture_tools import load_index, load_case, materialize_replay, snapshot_inputs

INDEX = load_index()
REPLAYS = {entry["id"]: load_case(entry) for entry in INDEX["replay_cases"]}
MONITORS = {entry["id"]: load_case(entry) for entry in INDEX["monitoring_cases"]}
# Independently specified local policy outcomes; supplied JSON stays immutable.
POLICIES = json.loads((ROOT / "tests/fixtures/better_stays_policy.json").read_text())

# Translate report vocabulary only; every disposition still comes from the CLI.
SKIP_REASONS = {
    "channel_membership": "ignored_channel_event",
    "standup_reminder": "ignored_standup_bot",
    "orphan_reply": "orphan_thread",
    "unsupported_event_type": "unsupported_event",
    "unsupported_message_subtype": "unsupported_event",
}
ERRORS = {
    "invalid_board": r"Board must contain|Invalid or duplicate incident ID|Missing board fields|resolution time",
    "duplicate_board_id": r"duplicate incident ID",
    "duplicate_board_identity": r"Duplicate Slack event",
    "invalid_message": r"Invalid Slack timestamp|Invalid Slack text|message objects|predates|before its parent",
    "invalid_export": r"must contain a list of message objects",
    "invalid_json": r"Expecting|Unterminated",
    "missing_file": r"No such file or directory",
    "conflicting_identity": r"Conflicting Slack identity",
    "invalid_users": r"users.json must contain|Duplicate user ID",
    "invalid_encoding": r"utf-8.*decode",
}


# The child executes the actual script as __main__. An audit hook prevents accidental
# DNS or socket access even when running outside this workspace's network sandbox.
OFFLINE_CLI = """
import runpy
import sys
def deny_network(event, args):
    if event.startswith("socket."):
        raise RuntimeError("Network access attempted during offline fixture")
sys.addaudithook(deny_network)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def cli(*args):
    """Use a separate, network-blocked process with real CLI argument parsing."""
    return subprocess.run(
        [sys.executable, "-c", OFFLINE_CLI, str(ROOT / "src/lighthouse.py"), *map(str, args)],
        cwd=ROOT, capture_output=True, text=True, timeout=30, check=False,
    )


def multiset(records):
    return Counter(json.dumps(record, sort_keys=True, ensure_ascii=False) for record in records)


def expected_board(case, expected, before):
    """Assert the documented edit metadata extension using source evidence."""
    incidents = deepcopy(expected["incidents"])
    edits = {}
    for incident in before["incidents"]:
        for record in [incident, *incident["updates"]]:
            if "slack_edited_ts" in record:
                edits[incident["channel"], record["slack_ts"]] = record["slack_edited_ts"]
    for channel, messages in case["input"]["channels"].items():
        for message in messages:
            if message.get("edited"):
                edits[channel, message["ts"]] = message["edited"]["ts"]
    for incident in incidents:
        for record in [incident, *incident["updates"]]:
            key = incident["channel"], record["slack_ts"]
            if key in edits:
                record["slack_edited_ts"] = edits[key]
    return {**before, "incidents": incidents}


def assert_handover(text, expected, board):
    # Parse the actual city blocks, avoiding duplicate IDs in action/cross-reference lines.
    open_text = text.split("## Manual review", 1)[0]
    city_blocks = re.split(r"^## (Lisbon|Porto|Seville) \((\d+)\)\n", open_text, flags=re.M)
    blocks = {}
    for city, count, contents in zip(city_blocks[1::3], city_blocks[2::3], city_blocks[3::3]):
        entries = re.split(r"^- \*\*(LH-\d+)\*\* ", contents, flags=re.M)
        assert len(entries[1::2]) == int(count)
        for incident_id, detail in zip(entries[1::2], entries[2::2]):
            assert incident_id not in blocks
            blocks[incident_id] = detail
            incident = next(item for item in board["incidents"] if item["id"] == incident_id)
            assert incident["channel"] == f"incidents-{city.lower()}"
            assert (" ".join(incident["text"].split()) or "(No message text)") in detail
            assert (incident["reported_by"] or "Unknown author") in detail
            assert incident["reported_at"].replace("T", " ").removesuffix("Z") in detail
            for update in sorted(incident["updates"], key=lambda item: item["slack_ts"])[-2:]:
                assert (" ".join(update["text"].split()) or "(No message text)") in detail
                assert (update["by"] or "Unknown author") in detail
                assert update["at"].replace("T", " ").removesuffix("Z") in detail
    assert sorted(blocks) == sorted(expected["summary"]["open_ids"])
    # The priority section can repeat open records but must never portray a closed one as open.
    action_ids = re.findall(r"^- \*\*(LH-\d+)\*\*", city_blocks[0], flags=re.M)
    assert set(action_ids) <= set(blocks)
    assert f"**{len(blocks)} open incident records.**" in text
    if not blocks:
        assert "No open incidents" in text
    for incident_id in expected.get("summary_requirements", {}).get("manual_review_ids", []):
        assert "## Manual review" in text
        assert incident_id in text.split("## Manual review", 1)[1]
    for requirement in expected.get("summary_requirements", {}).get("must_surface", []):
        for fact in requirement["facts"]:
            assert fact.casefold() in blocks[requirement["incident_id"]].casefold()


def assert_success(case, expected, before, output, result):
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    board = json.loads((output / "board.json").read_text())
    assert board == expected_board(case, expected, before)
    audit = json.loads((output / "audit.json").read_text())
    events = audit["events"]
    report = expected["report"]
    for field, action in (("added", "add_incident"), ("updates_appended", "add_update"), ("edits", "edit_update")):
        actual = [{key: event[key] for key in ("channel", "slack_ts", "incident_id")}
                  for event in events if event["action"] == action]
        assert multiset(actual) == multiset(report.get(field, [])), field
    skipped = [
        {"channel": event["channel"], "slack_ts": event["slack_ts"],
         "reason": SKIP_REASONS.get(event["reason"], event["reason"])}
        for event in events if event["action"] == "skip"
    ]
    assert multiset(skipped) == multiset(report["skipped"])
    assert audit["counts"] == dict(Counter(event["action"] for event in events))
    expected_counts = {"add_incident": len(report["added"]), "add_update": len(report["updates_appended"]),
                       "edit_update": len(report.get("edits", [])), "skip": len(report["skipped"])}
    assert audit["counts"] == {key: value for key, value in expected_counts.items() if value}
    assert audit["skip_reasons"] == dict(Counter(event["reason"] for event in events if event["action"] == "skip"))
    source_ids = Counter((channel, message["ts"]) for channel, messages in case["input"]["channels"].items()
                         for message in messages)
    assert Counter((event["channel"], event["slack_ts"]) for event in events) == source_ids
    assert audit["input_events"] == sum(source_ids.values()) == len(events)
    assert len(events) == sum(audit["counts"].values())
    warnings = [{"channel": event["channel"], "slack_ts": event["slack_ts"], "reason": reason}
                for event in events for reason in event.get("warnings", [])]
    assert not (multiset(report["warnings"]) - multiset(warnings))
    review_ids = {event["incident_id"] for event in audit["outstanding_reviews"]}
    assert set(expected.get("summary_requirements", {}).get("manual_review_ids", [])) <= review_ids
    old = {item["id"]: item for item in before["incidents"]}
    new = {item["id"]: item for item in board["incidents"]}
    counts = {
        "source_records": len(events),
        "added_incidents": audit["counts"].get("add_incident", 0),
        "new_replies": audit["counts"].get("add_update", 0),
        "skipped_records": audit["counts"].get("skip", 0),
        "changed_existing_incidents": sum(old[i] != new[i] for i in old),
        "total_incidents": len(new),
        "open_incidents": sum(item["status"] == "open" for item in new.values()),
        "resolved_incidents": sum(item["status"] == "resolved" for item in new.values()),
    }
    for key, value in expected.get("counts", {}).items():
        assert counts[key] == value, key
    # Compare final status and resolution time of every reported transition to the board.
    states = {i: (item["status"], item["resolved_at"]) for i, item in old.items()}
    for item in report["added"]:
        states[item["incident_id"]] = ("open", None)
    for change in audit["status_changes"]:
        incident_id = change["incident_id"]
        assert change["before"] != change["after"]
        assert change["reason"] in {"confirmed_resolution", "corrected_resolution_edit", "earlier_resolution_confirmation"}
        assert states[incident_id] == (change["before"]["status"], change["before"]["resolved_at"])
        states[incident_id] = (change["after"]["status"], change["after"]["resolved_at"])
        assert any(event["channel"] == change["channel"] and event["slack_ts"] == change["slack_ts"]
                   and event["incident_id"] == incident_id for event in events if "incident_id" in event)
    assert states == {i: (item["status"], item["resolved_at"]) for i, item in new.items()}
    assert_handover((output / "handover.md").read_text(), expected, board)
    return board


def assert_policy_diagnostics(case_id, output):
    """Check observable safety evidence for deliberately permissive local policies."""
    audit = json.loads((output / "audit.json").read_text())
    if case_id in ("44_missing_message_text", "45_non_string_text"):
        assert audit["events"][0]["review"] == ["Empty message text; verify manually."]
        assert audit["outstanding_reviews"][0]["incident_id"] == "LH-0001"
    if case_id == "46_bad_parent_ts":
        event = audit["events"][0]
        assert event["parent_slack_ts"] == "invalid"
        assert event["author"] == "Ana Costa"
        assert event["text"] == "New issue"
        assert event["review"] == ["Invalid thread parent; verify manually."]
    if case_id == "52_edit_of_already_ingested_message":
        event = audit["events"][0]
        assert event["reason"] == "newer_slack_edit"
        assert event["previous_text"] == "Working on it"
        assert event["corrected_text"] == "Changed since last run"
        assert event["edited_at"] == "1796605440.000001"
    if case_id == "63_conflict_with_board_root":
        event = audit["events"][0]
        assert event["board_text"] == "New issue"
        assert event["export_text"] == "Different root"


def run_success(case_id, work):
    case = REPLAYS[case_id]
    expected = POLICIES.get(case_id, case["expected"])
    predecessor = case["input"].get("board_from_case")
    previous = run_success(predecessor, work / "predecessor") if predecessor else None
    inputs = materialize_replay(case, work / "inputs", previous_board=previous)
    snapshot = snapshot_inputs(inputs)
    before = json.loads((inputs / "lighthouse/board.json").read_text())
    output = work / "output"
    result = cli("recover", "--board", inputs / "lighthouse/board.json",
                 "--slack-dir", inputs / "slack_export", "--output-dir", output)
    assert snapshot_inputs(inputs) == snapshot
    board = assert_success(case, expected, before, output, result)
    assert_policy_diagnostics(case_id, output)
    if predecessor and not expected["report"]["added"] and not expected["report"]["updates_appended"]:
        assert board == previous
        for filename in ("board.json", "handover.md"):
            assert (output / filename).read_bytes() == (work / "predecessor/output" / filename).read_bytes()
    return board


def cases_by_priority(entries):
    """Expose fixture priority in pytest IDs so P0 can run before P1."""
    return [pytest.param(entry["id"], id=f"{entry['priority']}-{entry['id']}")
            for entry in sorted(entries, key=lambda entry: entry["priority"])]


@pytest.mark.parametrize("case_id", cases_by_priority(INDEX["replay_cases"]))
def test_fixture_replay(case_id, tmp_path):
    case = REPLAYS[case_id]
    expected = POLICIES.get(case_id, case["expected"])
    if case_id == "01_real_pack":
        # The golden case must also match the authoritative source copy.
        assert case["input"]["board"] == json.loads((ROOT / "data/lighthouse/board.json").read_text())
        for channel, messages in case["input"]["channels"].items():
            assert messages == json.loads((ROOT / f"data/slack_export/{channel}.json").read_text())
        assert case["input"]["users"] == json.loads((ROOT / "data/slack_export/users.json").read_text())
    if expected["result"] == "success":
        run_success(case_id, tmp_path)
        return
    # Exercise both absent output and a previously valid three-file recovery.
    for exists in (False, True):
        work = tmp_path / str(exists)
        inputs = materialize_replay(case, work / "inputs")
        snapshot = snapshot_inputs(inputs)
        output = work / "output"
        if exists:
            valid = materialize_replay(REPLAYS["05_root_without_thread_ts"], work / "valid")
            result = cli("recover", "--board", valid / "lighthouse/board.json",
                         "--slack-dir", valid / "slack_export", "--output-dir", output)
            assert result.returncode == 0, result.stderr
        prior = snapshot_inputs(output)
        result = cli("recover", "--board", inputs / "lighthouse/board.json",
                     "--slack-dir", inputs / "slack_export", "--output-dir", output)
        assert snapshot_inputs(inputs) == snapshot
        assert snapshot_inputs(output) == prior
        assert result.returncode == 2, (result.stdout, result.stderr)
        assert not result.stdout
        assert "Traceback" not in result.stderr
        for error in expected["errors"]:
            assert re.search(ERRORS[error["category"]], result.stderr, re.I), result.stderr
        if not exists:
            assert not output.exists()


@pytest.mark.parametrize("case_id", cases_by_priority(INDEX["monitoring_cases"]))
def test_fixture_monitor(case_id, tmp_path):
    case = MONITORS[case_id]
    config, expected = case["input"], case["expected"]
    assert config["expected_channels"] == 3
    assert config["stale_after_seconds"] == 2 * config["poll_interval_seconds"]
    log = tmp_path / "lighthouse.log"
    log.write_text(config["log_text"], encoding="utf-8")
    result = cli("check", "--log", log, "--as-of", config["as_of"],
                 "--stale-after-seconds", config["stale_after_seconds"])
    assert result.returncode == (1 if expected["alert"] else 0), result.stderr
    assert result.stderr == ""
    actual = json.loads(result.stdout)
    assert actual["healthy"] is not expected["alert"]
    assert actual["as_of"] == config["as_of"]
    assert set(expected["reasons"]) == set(actual["reasons"])
    if not expected["alert"]:
        assert actual["reasons"] == []
    assert actual["last_successful_poll"] == expected["last_successful_poll"]
    if "first_failure" in expected:
        assert actual["first_failure_at"] == expected["first_failure"]
    warnings = [expected["warning"]] if "warning" in expected else []
    if case_id == "M01_actual_outage":
        # The authoritative log explicitly labels omitted repeated lines.
        assert config["log_text"] == (ROOT / "data/lighthouse/lighthouse.log").read_text()
        warnings.append("log_excerpt_omitted_lines")
    assert actual["warnings"] == warnings
    assert log.read_text(encoding="utf-8") == config["log_text"]
