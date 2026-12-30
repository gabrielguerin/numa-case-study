# Synthetic Lighthouse test database

This fictional shift uses the original build pack's three cities, Slack export layout, board schema, agents, bot identities and UTC times. The independent database starts with three incident records and 32 exported records. It includes a further two-record export containing a late parent and a replayed reply. All records are invented. The original fixture tests continue to use `data/`.

The expected results were specified from Marco's notes and the documented recovery decisions before exercising the implementation.

| File | Contents |
| --- | --- |
| [lighthouse/board.json](lighthouse/board.json) | Pre-outage board with open, resolved and older historical incidents, nonconsecutive IDs and custom metadata. |
| [slack_export/](slack_export/) | Three message files and a user directory patterned after the build pack. |
| [expected_audit.json](expected_audit.json) | One named scenario and expected disposition per export record, including duplicate occurrences. |
| [expected_board.json](expected_board.json) | Complete expected candidate, including all retained and recovered incident fields. |
| [newer_export.json](newer_export.json) | Missing parent and repeated orphan reply to append to the Porto export. |
| [lighthouse/lighthouse.log](lighthouse/lighthouse.log) and [expected_health.json](expected_health.json) | Poller timeline and nine expected health checkpoints. |

## Coverage and regression results

The [synthetic test module](../../test_synthetic.py) checks every audit row against its scenario, independently compares the entire candidate board, verifies the handover and repeat-recovery output, and exercises newer, empty and malformed inputs.

| Area | Scenarios exercised |
| --- | --- |
| Core workflows | Human and Helpdesk bot roots, replies to pre-existing roots, repeated confirmations, open/resolved handovers, historical records and preserved custom metadata. |
| Event identity and ordering | Same timestamp in different channels, gaps in existing IDs, reverse-ordered export records, duplicate replies, orphan replies, wrong-channel and reply-to-reply parents, contradictory replayed parent. |
| Author and event handling | Unknown user, missing author, username fallback, user-directory name fallback, file share, join, leave, Standup reminder, unsupported event and unsupported message subtype. |
| Edits | Newer root edit, stale version, retracted resolution, related-report review flags and stable ID allocation. |
| Resolution and handover | Affirmative, negative, future, question and contracted-negation replies, resolution word in root text, multiline report, latest two updates, missing thread context and 09:00 deadline. |
| Newer exports | Previously orphaned reply recovered when its parent becomes available, existing records retained and subsequent replay harmless. |
| Invalid / empty export | Six invalid explicit parent values for both new and known events, plus a valid empty export against existing and empty boards. |
| Poller | No heartbeat, zero new messages, rate limiting, partial poll, full recovery, offset timezone, five-minute staleness boundary, timeout and second recovery. |

Two defects were reproduced by the new tests and fixed.

- Negative contractions with straight or curly apostrophes were missed by the resolution heuristic. Two open incidents were falsely closed in the synthetic shift and omitted from the day-team handover. The regression checks both apostrophe forms, multiple negative constructions, positive contractions and a later affirmative correction.
- Falsy `thread_ts` values were treated as absent and could create an invented root or accept a malformed overlap. Explicit parents pass timestamp validation. Invalid parents are retained in the audit as skipped records for manual review and recovery proceeds with valid records. Absent and self-referencing parent fields remain valid.

The first run produces 8 incidents (6 open, 2 resolved). Its 32 audit dispositions are 5 new roots, 11 updates, 1 root edit, 1 reply edit and 14 skips. It records two status transitions. A replay accounts for all 32 as skips with an identical candidate and handover. Adding the missing parent and repeated reply produces one new root and one new update, then a replay skips all 34 records. The nine health checkpoints use CLI exit codes and verify last success and first outstanding failure.

## Run locally

From the Part 2 directory, run the focused synthetic tests and the complete suite.

```bash
python3 -m unittest discover -s tests -p test_synthetic.py -v
python3 -m unittest discover -s tests -v
```

For direct CLI review of the synthetic data:

```bash
synthetic=tests/fixtures/synthetic
synthetic_output=$(mktemp -d)
python3 src/lighthouse.py recover --board "$synthetic/lighthouse/board.json" --slack-dir "$synthetic/slack_export" --output-dir "$synthetic_output/first"
python3 src/lighthouse.py recover --board "$synthetic_output/first/board.json" --slack-dir "$synthetic/slack_export" --output-dir "$synthetic_output/repeat"
cmp "$synthetic_output/first/board.json" "$synthetic_output/repeat/board.json"
cmp "$synthetic_output/first/handover.md" "$synthetic_output/repeat/handover.md"
python3 src/lighthouse.py check --log "$synthetic/lighthouse/lighthouse.log" --as-of 2026-12-07T01:02:00Z
python3 src/lighthouse.py check --log "$synthetic/lighthouse/lighthouse.log" --as-of 2026-12-07T01:06:00Z
```

The two health checks return 1 (rate limit) and 0 (full recovery). The automated tests cover the remaining checkpoints and input variations. Real Lighthouse import, actual Slack delivery and the documented natural-language and retention limitations still require separate staging verification.
