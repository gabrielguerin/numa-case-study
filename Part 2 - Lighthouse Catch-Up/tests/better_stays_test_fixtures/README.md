# Better Stays — Lighthouse test fixture pack

**80 executable-input scenarios**: 66 replay cases and 14 monitoring cases. Derived from the December 2026 case-study PDF, Marco's `lighthouse/NOTES.md`, the original board, three Slack exports, users map and outage log. No production service or credentials required.

## Quick start for the local coding agent

1. Unzip alongside your Python project, e.g. into `tests/better_stays_test_fixtures/`. Keep the JSON files unmodified. Inspect the project's existing CLI, validation, report, summary and monitoring functions.
2. Run the independent sanity check from the repository root:

   ```bash
   python tests/better_stays_test_fixtures/verify_pack.py
   ```

3. Use your existing pytest suite and integrate the JSON contract. The included `pytest_contract.py` is an optional ready-to-adapt parameterized test harness; it needs a small project-specific `lighthouse_fixture_adapter.py` (see below). Do not implement replay logic in the adapter or hard-code fixture expectations. Install pytest and project dependencies using the repository's existing instructions.
4. Run the high-value smoke/regression set first, then everything:

   ```bash
   python -m pytest -q tests/better_stays_test_fixtures/pytest_contract.py -k 'real_pack or overlapping or out_of_order or negated_resolution or future_resolution or missing_channel_file or invalid_json_file or first_invalid_auth or quiet_healthy_poll'
   python -m pytest -q tests/better_stays_test_fixtures/pytest_contract.py
   python -m pytest -q
   ```

   If the harness is outside the suggested directory, adjust paths. If you integrate the fixtures directly into your existing tests (preferred when a suite already exists), use `python -m pytest -q`. No particular application CLI flags or module names were assumed. The first command is runnable now; the pytest commands require your application and adapter/test integration.

5. Capture failing case IDs, expected vs actual output, actual CLI exit status and stderr/report; classify failures as real bugs, policy disagreements, or unsupported requirements. Never neutralize an assertion just to get green tests. Fix production code and rerun. Document intentional deviations from the proposed policies in the README and revise/add fixtures with an explicit reason.
6. Run from a fresh checkout with networking disabled. Verify the input files are unchanged, the output board is valid JSON and the second run makes no semantic changes. Commit fixtures first, then test integration and application fixes separately, if time permits.

## What the actual pack should produce

| Metric | First run | Same export rerun | Overlapping newer export (case 03) |
|---|---:|---:|---:|
| Source records | 49 | 49 | 51 |
| Added incidents | 10 | 0 | 1 |
| New thread replies | 24 | 0 | 1 |
| Skipped records | 15 | 49 | 49 |
| Existing incidents changed | 7 | 0 | 1 |
| Total board incidents | 20 | 20 | 21 |
| Open | 10 | 10 | 10 |
| Resolved | 10 | 10 | 11 |

The original board already represents 12 records in the export. Of the 37 remaining records, 10 are new roots, 24 new replies, 2 deliberately ignored messages and 1 orphan reply. That reconciles the story's “37 missed messages” without pretending that 37 new incidents were missed.

The complete expected board is stored in case 01. New IDs LH-0441 to LH-0450 follow global reporting order. The existing incident IDs remain stable. The expected open IDs at 08:00 are:

- Lisbon: LH-0432 oven, LH-0438 hot water, LH-0442 cleaning, LH-0445 smoke alarm, LH-0448 hot water follow-up, LH-0450 key box.
- Porto: LH-0439 heating, LH-0446 leak, LH-0447 associated Helpdesk bot leak.
- Seville: LH-0434 blocked sink.

Day-team summary must communicate the relevant next action, not merely incident counts: Porto leak still open, contact 2.14 and 3.14 before 09:00; Lisbon smoke alarm battery needs replacement (verify safety with operations); cleaning at 08:00; oven technician can come at 14:00, check guest informed; Seville guest *requests* plumber after 10:00, not confirmed; Lisbon key-box directions needed. Keep both leak records visible or cross-reference in the summary, but do not delete/merge either automatically. These are source-derived case-study facts, not real incidents.

## Fixture format

`suite_index.json` lists all fixture paths, case IDs, priorities and descriptions. Each replay JSON contains:

- `input.board`: original or synthetic board, or `board_from_case` for sequential cases. Materialize the **actual** predecessor output, not the golden expected data, for genuine end-to-end reruns.
- `input.channels`: a mapping keyed by the original three channel names; each value is the Slack export list. The array order is deliberately varied in some cases.
- `input.users`: users.json contents.
- `input.file_overrides`: optional instructions to delete a file, overwrite with deliberately invalid JSON text, or write raw hex bytes. Never parse/reserialize those malformed files before the CLI sees them.
- `as_of`: frozen Lisbon/UTC evaluation time.
- `expected.result`: success or error; `expected.exit_code`: 0 or nonzero. On success, compare the whole `expected.incidents` list (complete values, not just counts) and open IDs. On error, require the category and protect existing input/output bytes.
- `expected.report`: exact multisets of root adds, reply appends, skipped message identities and skip reasons. Warnings are required minimum warnings; extra useful warnings are allowed. An event identity is the original channel and Slack ts string; a changed entry also names the incident ID. The report may expose these in JSON, logs or structured return values: normalize field names, but do not invent diagnostics.
- `expected.counts`: aggregate checks where supplied; count unique existing incidents changed, not the number of replies appended. Reconciliation is added roots + appended replies + skipped records = source records.
- `expected.summary_requirements`: semantic facts for application-specific assertions or manual review. Check all open IDs and no resolved incidents in the open list. Separate manual-review flags may mention resolved IDs.

Monitoring cases embed log text verbatim or synthetic lines, as-of time and cadence. Assert actual health alert state, required reasons, last successful full poll and timestamp where provided. Alert output/transport can be a stub. A healthy outcome should have no active alarm reasons.

### Optional adapter contract

Place `lighthouse_fixture_adapter.py` on Python's import path (e.g. at the pack directory or the project root if the root is importable). Implement these two functions against your own code. The optional harness imports them only when tests run:

```python
def run_replay(input_dir, output_path, as_of):
    # Invoke your real CLI, ideally subprocess.run([...], capture_output=True,
    # text=True, timeout=30, check=False). Paths:
    # input_dir / "lighthouse/board.json"
    # input_dir / "slack_export/" (all three incidents files + users.json)
    # output_path = requested corrected-board path
    #
    # Return observed values, mapped to the fixture vocabulary:
    # {
    #   "returncode": int,
    #   "errors": [{"category": "..."}],  # on error
    #   "report": {"added": [...], "updates_appended": [...],
    #              "skipped": [...], "warnings": [...]},
    #   "counts": {...},                 # on success, case 01-03
    #   "summary": {"open_ids": [...], "manual_review_ids": [...]}
    # }
    # Read the actual written board from output_path, never fixture expected.
    raise NotImplementedError("Wire to your real CLI")

def run_monitor(log_path, config):
    # Call actual monitoring function or CLI using frozen config["as_of"],
    # config["poll_interval_seconds"], config["stale_after_seconds"].
    # Return observed fields: alert (bool), reasons (list),
    # last_successful_poll, first_failure (if available), warnings (list).
    raise NotImplementedError("Wire to your real monitor")
```

Keep tests offline and deterministic; don't read real Slack, import into Lighthouse or restart the poller. `fixture_tools.py` creates a fresh original-layout input tree and applies overrides. The harness asserts exact incident fields, multisets, report/counts, summary IDs and both invalid-input output conditions. It ignores top-level metadata (Lighthouse import ignores it). If your output adds legitimate optional fields or uses equivalent UTC timestamp representations, decide explicitly how to normalize these in the tests; preserve every existing incident field and exact original Slack identity. Do not normalize status or content differences away. The included validator verifies fixture consistency and can run without pytest; it is **not** a test of your application.

## Policies used for expected outcomes

The source notes are incomplete and contain a dangerous rule (“contains resolved”). The fixtures distinguish requirements from chosen policies; adjust deliberate differences with good reasoning, never silently.

| Area | Expected policy | Why |
|---|---|---|
| Identity | Composite channel + exact string Slack ts; use decimal or split seconds/microseconds for sort; a self-thread is a root | Avoid collisions, float precision and accidental cross-city attachment |
| ID allocation | Keep existing IDs and allocate max numeric LH ID + 1 in global chronological order for new roots; channel name breaks exact ts ties | Deterministic output without renumbering |
| Chronology | Process accepted roots before associating replies; sort new updates by exact ts; generated ISO time uses UTC seconds like source board, retain complete Slack ts | Handle shuffled exports and late replies |
| Duplicates | Exact duplicates skip with reason; same text at different identity is distinct | Rerun safety without fuzzy merges |
| Unknown fields | Preserve existing incident/update fields; top-level metadata is non-authoritative for import | Whole-board replacement is destructive |
| Authors | Resolve real names from users.json, bot ID/username for known Helpdesk bot; unknown human ID retained and warned | Missing directory entry is not a lost incident |
| Filtering | Ignore join/leave and Standup reminder; accept Helpdesk bot; skip unsupported Slack event envelopes explicitly | Avoid treating system metadata as incidents |
| Resolution | Only clearly affirmative reply closes; negated, future, question or speculative text remains open. Preserve first confirmed resolution time; do not close from root text | Avoid dangerous false closures; notes need refinement |
| Reopening | Append later updates; no automatic reopen (not in notes); flag explicit possible reopening for manual review and handover | Avoid silently hiding newly active work; explicit reopen support is a valid alternative |
| Orphans | Skip and report; never invent a new root or revive a possibly expired one | Old lift invoice in real pack |
| Visible edit | Use exported current text with original ts/author; edited.ts is not event identity | Source includes edited leak reply |
| Edit after ingestion | Default fail closed on conflicting identity/content, including an explicit later edit; a version-aware edit policy is a valid alternative with additional tests | No silent overwrite/duplicate; original case only requires visible edit |
| Validation | Invalid shape/required field/type/identity or missing files: controlled nonzero exit; no corrected board written/replaced | Import does not validate. Quarantine policy only if explicitly designed and visible |
| Retention | No pruning on manual recovery; defer seven-day policy to Lighthouse | Recovery must not delete existing board records |
| Monitoring | Alert first explicit API error immediately; stale when last successful full poll age >= 240 seconds (two poll intervals); no evidence is unhealthy; quiet successful polls healthy; recover on full successful poll | Two-minute cadence; page-load and last message activity aren't ingestion checks |

These are fixture test-contract definitions, not claims that Marco specified them all. The real-pack expected results rely particularly on conservative resolution and preserving duplicate-looking incident roots. If ambiguous wording is marked for human review, that is preferable to treating it as resolved. Error category strings are normalized labels; equivalent specific diagnostics are acceptable. Never emit sensitive tokens or full guest content in operational error logs beyond authorized scope.

## Coverage map and recommended priority

| Cases | What they cover |
|---|---|
| 01–04 | Original end-to-end regression, rerun with actual output, overlapping later export and another rerun |
| 05–15 | Roots, thread references, out-of-order input, orphans, deduplication, cross-channel identities, chronological IDs, preservation |
| 16–29 | Bot handling, unknown author, Unicode, resolution false positives/true positives, repeat resolution, visible edit and late updates |
| 30–33 | Potential reopening, retention, valid empty exports/boards |
| 34–56 | Unsafe board/input structural and identity errors, malformed JSON, file absence, timestamp/text validation, user directory validity |
| 57–66 | Unsupported event, precision, older missing roots, repeated text, missing author, board update shape, root/reply conflict, impossible chronology, bad encoding |
| M01–M12 (including 3 M05 boundary cases) | Actual failure, first error, quiet success, hung poller, threshold boundaries, recovery, partial success, empty/malformed logs, future timestamps, other API failures |

Within the 2-hour build time, run cases 01–04 first; then focus on P0 functional and invalid-input cases, M01–M04 and M06/M08. P1 provides hardening if time allows. The index is machine-readable, so the agent can filter on priority. If implementation is intentionally small, list deferred P1 cases precisely rather than claim exhaustive coverage.

## Remaining failure modes / tests to add in the actual repository

JSON fixtures test data and behavior; they cannot by themselves exercise real resources or runtime failures. Prioritize as follows.

| Risk | Why it matters | Additional test / mitigation |
|---|---|---|
| P0: unsafe output or import | Whole-board replacement has no undo | Test unwritable output dir, disk full/write/rename interruption, atomic temp+replace, preserving prior valid output; reject input/output same path including symlink; never import directly; save/export fresh backup, stop poller, compare IDs and counts before import, restart and verify |
| P0: export gaps / race | 07:30 cutoff vs restart leaves a new gap; export may be incomplete despite valid JSON | Validate export interval, channel completeness, partial/truncated valid arrays, pagination; reconcile with independent count and take fresh incremental export across cutover; verify no blind reliance on watermark. Simulate new post arriving during import and run catch-up again |
| P0: human false closures | Natural wording is not a rigorous state machine | Add domain-confirmed examples, multiple languages, quotes, double negatives, unrelated uses and reopen cases; explicitly log manual review and surface in handover. Never promise full language understanding |
| P0: CLI/process contract | Valid Python function doesn't prove clean checkout or correct script invocation | Test CLI help, invalid flags, relative/absolute paths, cwd other than repo, subprocess timeouts, I/O errors, no network/credentials. Test report and summary file failure independently of board publication |
| P1: existing edit/deletion lifecycle | Slack exports may include message_changed/message_deleted, threaded broadcast or conflicting versions | Test actual Slack export variants, edit versions ordered by edited.ts, deletion/tombstone policy, missing author/profile, malformed bot identity. Define and document manual handling |
| P1: retention and older threads | Seven-day cleanup can erase parents and high IDs; restoring old incidents may conflict | Clarify authoritative retention/ID counter, test retention boundaries (6d23h59m, exactly 7d, older), timezone/DST, backups and orphan reporting. Do not purge in catch-up by default |
| P1: summary quality | A correct JSON board doesn't guarantee useful handover | Assert per-incident facts/next actions (fixture case 01), channel grouping, unresolved counts and ambiguity; verify no resolved entry is portrayed as open; review actual rendered 08:00 summary |
| P1: monitor reliability | Log rotation, missing file, clock skew and full/partial success can hide failure | Simulate missing/unreadable logs, wrong timezone, rotated/stale logs, duplicate/out-of-order lines, per-channel health; verify alert recipient is current support-tools owner/backup, alert throttling and recovery notification. Test stub invocation once per outage |
| P1: operational scaling | Very large inputs or concurrent runs can exhaust memory or allocate duplicate IDs | Generate randomized shuffles and duplicates, property-test deterministic output/idempotence, large arrays, timeout/memory bounds and exclusive run lock |
| P1: schema/security | Valid JSON may contain duplicate keys, unusual numeric IDs or unsafe content | Reject duplicate keys if relevant; fuzz types, excessive nesting, oversized strings, path traversal/unknown channel filenames, redact logs and verify permissions; run static/lint/type checks |

### Acceptance checklist

- [ ] Original export and board exactly match case 01 inputs; run from fresh checkout.
- [ ] Golden expected incident list, reports, open IDs and key handover facts pass.
- [ ] Case 02/04 use actual previous outputs and introduce no changes or duplicate IDs.
- [ ] Errors are controlled, informative and preserve source/prior output; no accidental side-effect imports.
- [ ] Monitoring sees the first auth failure at 01:02:02, while a quiet healthy poll remains healthy.
- [ ] Manual-review orphans, possible reopen, and conflict conditions are explicitly reported.
- [ ] Remaining gaps are documented with owners/next tests; no claim that fixture checks prove production readiness.
- [ ] README explains input/output, rollback, poller stop/restart, monitoring ownership, cutover, limitations, and AI-assisted verification.

**Verification performed by the fixture author:** validated JSON and materialization, independently checked the original export event dispositions, reconciled first-run counts and open incident IDs, and ran the included fixture consistency checker. The supplied build pack contained no Lighthouse/Python implementation, so no actual application tests have been executed. The synthetic expected outcomes are a proposed safe contract where the case study does not prescribe exact behavior.
