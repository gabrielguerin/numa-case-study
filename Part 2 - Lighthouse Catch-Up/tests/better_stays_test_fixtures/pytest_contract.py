"""Optional contract tests. Supply the real CLI adapter described in README.md first.

Run with: python -m pytest -q path/to/pytest_contract.py
This is deliberately not auto-discovered by ordinary pytest collection.
"""
from collections import Counter
import json
from pathlib import Path

import pytest

from fixture_tools import load_index, load_case, materialize_replay, snapshot_inputs

INDEX = load_index()
REPLAYS = {e["id"]: load_case(e) for e in INDEX["replay_cases"]}
MONITORS = {e["id"]: load_case(e) for e in INDEX["monitoring_cases"]}


def adapter():
    # Keep the application-specific mapping outside this generic, immutable contract.
    import lighthouse_fixture_adapter
    return lighthouse_fixture_adapter


def multiset(entries):
    return Counter(json.dumps(x, sort_keys=True, ensure_ascii=False) for x in entries)


def check_success(result, output, exp):
    assert result["returncode"] == 0, result
    assert output.is_file(), "No corrected board produced"
    board = json.loads(output.read_text(encoding="utf-8"))
    # Whole incident comparison checks preserved text, update ordering, IDs, status,
    # author and timestamp values, plus any pre-existing unknown fields.
    assert board["incidents"] == exp["incidents"]
    for field in ("added", "updates_appended", "skipped"):
        assert multiset(result["report"][field]) == multiset(exp["report"][field]), field
    required_warnings = multiset(exp["report"]["warnings"])
    assert not (required_warnings - multiset(result["report"]["warnings"]))
    assert sorted(result["summary"]["open_ids"]) == sorted(exp["summary"]["open_ids"])
    if "counts" in exp:
        assert all(result["counts"][key] == value for key, value in exp["counts"].items())
    req = exp.get("summary_requirements", {})
    if req.get("manual_review_ids"):
        assert set(req["manual_review_ids"]) <= set(result["summary"]["manual_review_ids"])
    # The free-text facts in summary_requirements.must_surface need a separate
    # semantic/manual review or an application-specific structured assertion.
    return board


def execute_success(case_id, work):
    case = REPLAYS[case_id]
    work.mkdir(parents=True)
    predecessor = case["input"].get("board_from_case")
    previous = execute_success(predecessor, work / "predecessor") if predecessor else None
    inputs = materialize_replay(case, work / "inputs", previous_board=previous)
    before = snapshot_inputs(inputs)
    output = work / "corrected_board.json"
    result = adapter().run_replay(inputs, output, case["as_of"])
    assert snapshot_inputs(inputs) == before, "Input files modified"
    return check_success(result, output, case["expected"])


@pytest.mark.parametrize("case_id", list(REPLAYS), ids=list(REPLAYS))
def test_replay(case_id, tmp_path):
    case = REPLAYS[case_id]
    exp = case["expected"]
    if exp["result"] == "success":
        execute_success(case_id, tmp_path / "run")
        return
    # Invalid inputs must be safe with no existing output AND with a pre-existing
    # valid output file. In both paths, the CLI must fail nonzero before publishing.
    for exists in (False, True):
        work = tmp_path / str(exists)
        inputs = materialize_replay(case, work / "inputs")
        before = snapshot_inputs(inputs)
        output = work / "corrected_board.json"
        sentinel = b'{"incidents": []}\n'
        if exists:
            output.write_bytes(sentinel)
        result = adapter().run_replay(inputs, output, case["as_of"])
        assert result["returncode"] != 0, result
        assert snapshot_inputs(inputs) == before, "Input files modified"
        assert {x["category"] for x in exp["errors"]} <= {x["category"] for x in result["errors"]}
        if exists:
            assert output.read_bytes() == sentinel, "Prior output was overwritten"
        else:
            assert not output.exists(), "Invalid input published an output"


@pytest.mark.parametrize("case_id", list(MONITORS), ids=list(MONITORS))
def test_monitor(case_id, tmp_path):
    case = MONITORS[case_id]
    log = tmp_path / "lighthouse.log"
    log.write_text(case["input"]["log_text"], encoding="utf-8")
    result = adapter().run_monitor(log, case["input"])
    exp = case["expected"]
    assert result["alert"] is exp["alert"]
    assert set(exp["reasons"]) <= set(result["reasons"])
    if not exp["alert"]:
        assert not result["reasons"]
    for k in ("last_successful_poll", "first_failure"):
        if k in exp:
            assert result[k] == exp[k]
    if "warning" in exp:
        assert exp["warning"] in result["warnings"]
