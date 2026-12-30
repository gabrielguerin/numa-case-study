"""Standard-library helpers for consuming the JSON fixtures, not a Lighthouse implementation."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

PACK = Path(__file__).resolve().parent


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_index():
    return read_json(PACK / "suite_index.json")


def load_case(entry):
    return read_json(PACK / entry["file"])


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def materialize_replay(case, input_dir: Path, *, previous_board=None):
    """Render a case as the original build-pack layout; use an actual predecessor board."""
    data = case["input"]
    if "board_from_case" in data:
        if previous_board is None:
            raise ValueError(f"{case['id']}: actual predecessor board is required")
        board = previous_board
    else:
        board = data["board"]
    write_json(input_dir / "lighthouse" / "board.json", board)
    write_json(input_dir / "slack_export" / "users.json", data["users"])
    for channel, messages in data["channels"].items():
        write_json(input_dir / "slack_export" / f"{channel}.json", messages)
    for override in data.get("file_overrides", []):
        path = (input_dir / override["path"]).resolve()
        if not path.is_relative_to(input_dir.resolve()):
            raise ValueError("Override outside fixture directory")
        operation = override["operation"]
        if operation == "delete":
            path.unlink()
        elif operation == "write_text":
            path.write_text(override["text"], encoding="utf-8")
        elif operation == "write_hex":
            path.write_bytes(bytes.fromhex(override["hex"]))
        else:
            raise ValueError(f"Unknown file override {operation}")
    return input_dir


def snapshot_inputs(input_dir: Path):
    """Detect modifications, additions and removals in the fixture input directory."""
    return {
        str(path.relative_to(input_dir)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in input_dir.rglob("*")
        if path.is_file()
    }
