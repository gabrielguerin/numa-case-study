"""Verify fixture structure and internal accounting, not implementation correctness."""
from collections import Counter
from decimal import Decimal
from tempfile import TemporaryDirectory
from pathlib import Path

from fixture_tools import load_index, load_case, materialize_replay, read_json

index = load_index()
cases = [load_case(x) for x in index["replay_cases"]]
monitor = [load_case(x) for x in index["monitoring_cases"]]
assert len({x["id"] for x in cases + monitor}) == len(cases + monitor)
seen = {}
def key(x): return x["channel"], x["slack_ts"]
for case in cases:
    data = case["input"]
    exp = case["expected"]
    assert case["priority"] in ("P0", "P1")
    if "board_from_case" in data:
        prev = seen[data["board_from_case"]]["expected"]
        assert prev["result"] == "success"
        current = {"incidents": prev["incidents"]}
    else:
        current = None
    with TemporaryDirectory() as d:
        path = Path(d)
        materialize_replay(case, path, previous_board=current)
        if exp["result"] == "error":
            assert exp["errors"] and exp["no_output_created_or_replaced"]
            assert exp["exit_code"] == "nonzero"
        else:
            board = read_json(path / "lighthouse/board.json")
            actual = exp["incidents"]
            ids = [x["id"] for x in actual]
            assert len(ids) == len(set(ids)) and ids == sorted(ids,key=lambda i:int(i.split("-")[1]))
            assert set(x["id"] for x in board["incidents"]) <= set(ids)
            roots = {key(x): x for x in actual}
            assert len(roots) == len(actual)
            used = set(roots)
            for x in actual:
                times = [Decimal(u["slack_ts"]) for u in x["updates"]]
                assert times == sorted(times), (case["id"], x["id"])
                for u in x["updates"]:
                    identity = (x["channel"], u["slack_ts"])
                    assert identity not in used
                    used.add(identity)
                assert (x["status"] == "resolved") == (x["resolved_at"] is not None)
            assert exp["summary"]["open_ids"] == [x["id"] for x in actual if x["status"] == "open"]
            rep = exp["report"]
            # Every incoming record has exactly one disposition, including duplicate occurrences.
            accounts = Counter(key(x) for k in ("added", "updates_appended", "skipped") for x in rep[k])
            incoming = Counter((c,m["ts"]) for c, arr in data["channels"].items() for m in arr)
            assert accounts == incoming, (case["id"], accounts, incoming)
            for entry in rep["added"]:
                assert roots[key(entry)]["id"] == entry["incident_id"]
            for entry in rep["updates_appended"]:
                inc = next(x for x in actual if x["id"] == entry["incident_id"])
                assert inc["channel"] == entry["channel"]
                assert entry["slack_ts"] in [u["slack_ts"] for u in inc["updates"]]
            if "counts" in exp:
                c = exp["counts"]
                assert c["source_records"] == sum(incoming.values())
                assert c["added_incidents"] == len(rep["added"])
                assert c["new_replies"] == len(rep["updates_appended"])
                assert c["skipped_records"] == len(rep["skipped"])
                assert c["total_incidents"] == len(actual)
                assert c["open_incidents"] == len(exp["summary"]["open_ids"])
                assert c["resolved_incidents"] == len(actual)-c["open_incidents"]
                before = {x["id"]: x for x in board["incidents"]}
                assert c["changed_existing_incidents"] == sum(x != before[x["id"]] for x in actual if x["id"] in before)
    seen[case["id"]] = case
for case in monitor:
    assert isinstance(case["input"]["log_text"], str)
    assert isinstance(case["expected"]["alert"], bool)
    assert bool(case["expected"]["reasons"]) == case["expected"]["alert"]
base = seen["01_real_pack"]["expected"]
assert base["counts"] == {"source_records":49,"added_incidents":10,"new_replies":24,"skipped_records":15,"changed_existing_incidents":7,"total_incidents":20,"open_incidents":10,"resolved_incidents":10}
print(f"Verified {len(cases)} replay cases and {len(monitor)} monitoring cases: JSON, materialization, reference links and expected-data accounting.")
print("This verifies fixture consistency only; no Lighthouse implementation or production tests were executed.")
