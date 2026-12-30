# Lighthouse catch-up tool

Lighthouse stopped polling the three fictional Better Stays Slack incident channels at 01:02 UTC on December 7, 2026 after a token rotation. It missed 37 export records, and a restart starts reading from the current time. The brief asks for an importable corrected board, safe repeated recovery, an audit of additions/changes/skips, an 08:00 day-team handover, and a check that detects failure within minutes.

The tool uses only the Python standard library and runs without network access or credentials.

## Run from a clean checkout

From the `Part 2 - Lighthouse Catch-Up` directory, with Python 3.10 or later installed:

```bash
python3 src/lighthouse.py recover
python3 src/lighthouse.py check --as-of 2026-12-07T07:30:05Z
```

The first command reads the board, Slack messages and user directory under `data/`, then writes three files under `output/`:

| File | Purpose |
| --- | --- |
| `board.json` | Corrected candidate board in Lighthouse's import format. |
| `audit.json` | One disposition for every export record, counts, skip reasons, status transitions and outstanding board review flags. |
| `handover.md` | Priority actions and deadlines first, followed by open records by city with source context, contacts and linked IDs. |

The second command checks the supplied log at the scenario time. An exit code of `1` signifies the expected poller failure. The JSON alert identifies the last successful poll at 01:00:02 and first authentication failure at 01:02:02, even though the board page loaded at 07:30. Healthy checks return `0`, and unreadable or invalid inputs return `2`. Without `--as-of`, the check uses the current UTC time.

Use `python3 src/lighthouse.py recover --help` or `python3 src/lighthouse.py check --help` to select other input or output paths. The original build-pack copies in `data/` are fixtures. The generated `output/` directory is ignored by Git.

## Repository map and interview preparation

The [plain-language interview guide](interview-guide.md) introduces the case from scratch, explains the terminology and each decision, traces the Porto leak, includes likely interview questions and gives a short CLI demo and live-change exercise. The [technical source guide](dashboard/interview-guide.md) links to exact code, source files and tests.

| Python file | Responsibility |
| --- | --- |
| [src/lighthouse.py](src/lighthouse.py) | CLI, loading and validating inputs, reconciliation, edit handling, audit and safe local output |
| [src/records.py](src/records.py) | Exact Slack timestamps, channel-aware identity and affirmative resolution rules |
| [src/handover.py](src/handover.py) | Priority actions, source contacts, related reports and notes for every open incident |
| [src/health.py](src/health.py) | Independent log check and UTC cutoff |

The original fictional inputs are in [data/](data/README.md). [tests/](tests/) contains focused recovery, health, handover, dashboard, synthetic and empty-input regressions, the unchanged [80-case fixture contract](tests/better_stays_test_fixtures/README.md), and [synthetic fixtures](tests/fixtures/synthetic/README.md). `requirements-dev.txt` declares the test-only dependency. Generated `output/` files are reproducible and excluded from Git.

## Optional visual dashboard

Open [dashboard/index.html](dashboard/index.html) directly in a modern browser. It presents a read-only snapshot of the original and corrected incident boards, recovery audit, day-team handover, repeat-run result and poller health check. The incident and audit listings have search and filter controls, and incident threads can be expanded. The dashboard uses the bundled Flowbite 5.0.0 stylesheet ([MIT license](dashboard/vendor/FLOWBITE-LICENSE.md)) and ordinary HTML, CSS and JavaScript. It runs offline from the local files, with no server or database.

For the interview, expand any **Trace** section to inspect its local input and output files, exact Python excerpts and relevant tests. The recovery audit links every event to its exact timestamp in the corresponding Slack JSON file. Incident details link the board record and available Slack roots and replies. The local [source viewer](dashboard/source.html) opens captured files at the highlighted line, displays the editor location, and provides a raw-file link. The **Testing guide** tab and the complete [Markdown interview guide](dashboard/interview-guide.md) contain copyable CLI commands and expected results, plus Python excerpts in fenced code blocks.

The committed `dashboard/snapshot.js` contains data derived from the verified CLI outputs for the fictional exercise. View controls switch, search or filter this snapshot. Execute the following commands separately from the Part 2 directory if you want to refresh it after rerunning the Python tool:

```bash
python3 src/lighthouse.py recover
python3 src/lighthouse.py recover --board output/board.json --output-dir output/rerun
python3 src/lighthouse.py check --as-of 2026-12-07T07:30:05Z > output/health.json
node dashboard/refresh_snapshot.mjs
node dashboard/refresh_guide.mjs
```

The health command is expected to return exit code `1` for the supplied outage. The optional refresh scripts require Node.js and generate the static snapshot, captured source files, accurate line references and Markdown guide. If only Python source or test definitions change, rerun `node dashboard/refresh_guide.mjs` to update the references before running the dashboard tests. Opening the dashboard requires only a browser. The core case-study recovery and checking commands above remain the normal submission workflow.

Historical browser and source-link checks are recorded in the [work log](../work-log.md). The snapshot and generated line references are checked by the dashboard tests. The audit view includes outstanding board reviews and their repeat-run count.

## Recovery result

The supplied board has 10 incident records. The incident exports have 49 records, including 37 at or after the 01:02 failure. The first run accounts for every record:

| Disposition | Count |
| --- | ---: |
| Added incident roots | 10 |
| Added thread updates | 24 |
| Skipped, already represented | 12 |
| Skipped, channel membership events | 1 |
| Skipped, Standup reminder | 1 |
| Skipped, orphan thread reply | 1 |
| **Total** | **49** |

Seven incident statuses change to resolved, giving 20 incident records split between 10 open and 10 resolved. The 10 open records include two pairs of potentially related reports. The audit identifies the orphaned Seville invoice reply and flags ambiguous resolution language and explicit references to related incidents for review.

To repeat the recovery against the corrected board, write to a fresh output directory:

```bash
python3 src/lighthouse.py recover --board output/board.json --output-dir output/rerun
cmp output/board.json output/rerun/board.json
cmp output/handover.md output/rerun/handover.md
```

Both comparisons succeed with the supplied export. The second audit reports all 49 export records as skipped, including 46 already represented, two noise events and one orphan. There are zero new incidents, updates or status transitions. The same four board review flags remain visible, including in `outstanding_reviews`. For a newer export, specify `--slack-dir` and its actual `--cutoff` (for example `--cutoff 2026-12-07T08:00:00Z`). An output path that would overwrite an input file is rejected.

## Technical decisions and assumptions

The authoritative inputs are the [build-pack files](data/README.md) and [Marco's notes](data/lighthouse/NOTES.md). Recovery works on a copy of the input board.

- **Event identity and order.** The pair of Slack channel and exact `slack_ts` identifies a root or reply, even if the same timestamp appears in another channel. The tool sorts all channels together using exact decimal timestamps. It checks existing IDs and event identities for duplicates before creating a candidate board. New incident IDs begin above the highest existing numeric ID, and existing IDs and their original list order stay stable even when a newer export contains an older previously unseen message. Duplicate records within the export are audited as `duplicate_in_export`. Conflicting versions of a new identity abort recovery before output publication.
- **Complete export overlap.** The tool reconciles the entire export against the board, including pre-failure roots and replies. A root has no `thread_ts` or has `thread_ts` equal to `ts`. A supplied invalid parent is skipped with `invalid_thread_parent`, its raw value and source context, and a manual-review flag. Recovery proceeds with the remaining records. Replies attach to their parent in the same channel, including older incidents already present on the board. A reply timestamp preceding its parent or an identity appearing as both a root and a reply is rejected. An absent parent produces an audited orphan, preserving the original reply's text and author for review. It does not create an invented root.
- **Events and authors.** Helpdesk incident alerts are valid incident roots. Channel joins, leaves and the named Standup reminder bot are skipped as Marco specified. Unsupported event and message subtypes are audited. User and bot names come from `users.json`, with the available identifier or username as a fallback for an unknown author. Duplicate user IDs are rejected, while unknown or missing authors have explicit audit warnings.
- **Empty content and attribution.** Slack messages with absent or null text are normalized to an empty string. Blank and whitespace-only text is retained and flagged for review across subsequent runs. It cannot confirm resolution. Missing or blank authors fall back to a known bot, username, directory ID or `Unknown author`. The dashboard and handover display `(No message text)` and `Unknown author` when needed. A valid root with no thread updates remains an incident. An empty or malformed supplied thread timestamp is audited and skipped without stopping the run. The existing board still requires valid record identities, timestamps, status, and string display fields.
- **Related reports.** Marco treats every top-level post as an incident. The distinct 1.07 Baixa reports (`LH-0438` and `LH-0448`) and the 2.14 Porto report plus helpdesk alert (`LH-0446` and `LH-0447`) retain separate identities. Explicit references to a related report are flagged for a support lead to review. The handover suggests reciprocal links when a cross-reference and the same apartment-number text in the same city support them. The handover counts incident records rather than deduced unique guest issues.
- **Edits.** The Slack timestamp stays the same when a message is edited. A confirmed newer `edited.ts` updates its text in place and is retained as `slack_edited_ts` for version comparison. Conflicting or stale text without newer edit evidence is recorded in the audit. This also ensures a replay of an older export cannot silently undo a recognized edit.
- **Resolution.** Marco's rule closes a thread when an update contains the word `resolved`. I accept only a standalone `Resolved` or a narrow affirmative sentence in the last sentence mentioning that word. This rejects negation, future plans, questions, reported mistakes and uncertain statements such as `No evidence that the problem is resolved`. The earliest qualifying reply determines the resolution time, including an earlier reply discovered in a newer export. A historical confirmed closure survives unless its source is retracted by a newer edit. Ambiguous language is flagged for human verification. Explicit possible reopening of a resolved record is flagged in the audit and a separate handover manual-review section; the day lead verifies its status. A separate `outstanding_reviews` list is derived from all retained board records so even a partial export retains visibility. The list is a review aid and has no acknowledgment workflow. Keep earlier audits for skipped events that are absent from later exports.
- **Board compatibility.** The candidate keeps the `incidents` list and the existing record format, plus recognized edit metadata. Board validation rejects unknown channels, incompatible display timestamps and inconsistent open/resolved dates. Existing unknown fields and source export metadata (`exported_at`, `last_event_received`) are retained. The metadata describes the original snapshot, and Marco notes that the importer uses only the `incidents` list. Times displayed in the board use UTC seconds, while the original Slack timestamp preserves fractional precision.
- **Handover.** Basic source-text cues guide the priority list, with active water leaks, safety and access ahead of service issues and appointments. Source contacts are shown, and the day lead verifies actual owners, risks and due actions against Slack. The original build pack ends at 07:30 UTC. Custom exports can specify their end with `--cutoff`; without it, their true cutoff is shown as unknown. A supplied cutoff earlier than an exported event is rejected.
- **Safe outputs.** The input board is validated and deep-copied. All reconciliation completes before output is written. Each output file is atomically replaced, with the candidate board written after supporting reports. Use separate output directories for parallel or different recovery attempts and use a candidate only after a successful command and review of its matching audit. The three files together are not a transactional import.

### Limitations

The tool expects the supplied Slack export layout and canonical six-digit fractional Slack timestamps. It accepts ordinary messages, bot messages and file-share messages, and audits other event subtypes. It does not fetch files, replay Slack API calls, handle deletions or nested Slack edit event envelopes, infer semantic duplicates, reconstruct expired parents, automatically remove seven-day-old resolved incidents, or perform a Lighthouse import. Preserving historical board entries protects information during this recovery. The English resolution heuristic handles the documented examples, with limited support for natural language, multilingual replies and nuanced reopening. Support staff should review uncertain or conflicting records. The handover shows up to two recent updates per open record and source contacts, and proposes links via apartment-number and cross-reference cues. It cannot infer every deadline, owner, related incident or urgency, so the day lead verifies them. Its scope ends at the stated export cutoff.

## Operational ownership and monitoring

The Automation & Business Application Specialist owns the tool, runbook, tests and Lighthouse integration. Mia owns the guest-support workflow, and IT owns Slack app credentials and secure rotation. Appoint and train an IT or support-tools backup to run the procedure and verify the outcome when the specialist is unavailable. Use a company-managed service identity and IT vault for tokens, replacing dependencies on Marco's personal account.

Schedule the `check` command independently of Lighthouse, ideally every minute, with the live poller log. A full `poll ok channels=3` is the heartbeat even when `new=0`. An explicit Slack error or incomplete poll fails the check immediately, a missing successful poll fails it, and a last successful poll five minutes old also fails it. A later full successful poll clears earlier errors. Use `--stale-after-seconds 240` to enforce the two-poll, four-minute threshold in the new fixture pack (the existing default is 300 seconds). The JSON report lists every active reason, preserves the original primary alert, and reports malformed lines, future timestamps and explicit log-excerpt omissions as warnings. Monitor the checker itself, route its nonzero exit status to an active on-call owner and `#support-tools`, deduplicate repeated alerts, and escalate prolonged or critical failure to IT and Mia. This complements the page-load uptime check.

## Recovery runbook for Lighthouse

1. **Stabilize operations.** Tell the night/day leads that Slack is the incident source until the board is verified. Use the generated handover, confirm it against subsequent Slack messages and keep agents posting updates. Coordinate with IT to restore valid Slack authorization, without exposing credentials.
2. **Preserve state.** Stop the poller before exporting and importing, as Marco instructed. Take a timestamped backup using `lighthouse export > backup-board.json`, retain the original in a secure location, and obtain an export of all three channels covering the outage and recent overlapping history, including thread replies to older incidents. Record the export cutoff.
3. **Prepare a candidate.** Run recovery against that fresh board backup and Slack export in a new output directory, passing the export cutoff. Review every audit reason, especially orphan replies, potential related reports, edits and resolution changes. Validate unique IDs, count reconciliation, open incidents and recent updates with the shift lead. Use the handover while any automated restoration remains incomplete.
4. **Import only after verification.** The import replaces the complete board and has no built-in undo. Test the candidate against a staging instance first. With the poller stopped and the relevant backups preserved, use `lighthouse import output/board.json`, then restart the poller with the corrected credential. Monitor the result.
5. **Account for the cutover gap.** The supplied export ends at 07:30, and the poller starts reading at the moment it restarts. Collect and reconcile messages posted between the export cutoff and the actual restart, including updates to existing threads. Keep Slack-based handover active until that window and any corrections are verified. If an additional import is needed, stop the poller, export its current state, preserve it, and reconcile with the extended export before importing again. A durable cursor or supported replay facility is required for a provably gap-free automated cutover.
6. **Verify service health.** Compare an actual board export with the reviewed candidate plus any subsequent ingested messages. Confirm a new incident and thread update arrive correctly from each channel, including a helpdesk alert. Confirm a full successful poll and working alert delivery, and obtain the day lead's acceptance of the handover. Record the final cutoff, audit and counts in the incident record.

### Undo a run

Locally, keep the original input board and rerun into a separate output directory. For an actual import, stop the poller, take an export of the current board to preserve updates since the recovery, and reimport the validated pre-run backup. Restart, account for messages since the backup from Slack (including the stop/restart gap), and verify the restored board and polling. Preserve all snapshots and audits until the incident is closed. Restoring a backup alone may omit more recent events.

### Before production

- Test import/export compatibility and edit metadata in a staging environment, including thread updates, stable IDs, unrelated messages, duplicate replay, malformed data and the exact behavior of an unsuccessful import.
- Implement a persisted per-channel cursor and controlled replay from a known watermark, so a restart never loses messages. Add authenticated polling health, heartbeat alerting, monitoring of the checker itself, and an independent count/reconciliation check against Slack.
- Establish service-account ownership, least-privilege app credentials, vault-backed rotation with post-rotation smoke tests, named backup ownership and a documented on-call procedure.
- Agree on a reliable explicit resolution convention and related-incident review workflow with guest support. Validate the rules on more representative data and formalize retention, data access, audit retention and privacy controls before handling real guest information.
- Verify backup and restoration drills, import concurrency controls, alert delivery and process ownership. Release the tool with versioned changes, tested deployment and clear rollback instructions.

## Testing and verification

For the quickest review, run `python3 -m pytest -q` after installing the test-only dependency. Use the full sequence below to check the fixture pack and run the golden case, priority suites and complete suite separately.

**Every Python change must include tests for at least two relevant use cases in the same increment.** Run the affected tests, then the whole suite, and fix failures before committing. The application still requires only the standard library. The test suite also requires pytest; install it beforehand if necessary (`python3 -m pip install -r requirements-dev.txt`). Run these commands offline from this directory:

```bash
python3 tests/better_stays_test_fixtures/verify_pack.py
python3 -m pytest -q tests/test_better_stays.py -k 01_real_pack
python3 -m pytest -q tests/test_better_stays.py -k P0
python3 -m pytest -q tests/test_better_stays.py -k P1
python3 -m pytest -q
```

The complete suite contains 137 cases: 57 original-style unittest cases (24 recovery, eight health, six handover, four dashboard, eight synthetic and seven empty-input), plus 66 replay and 14 monitoring parameterizations from the [supplied Better Stays pack](tests/better_stays_test_fixtures/README.md). The optional Node.js dashboard build is included when Node.js is installed. The original standard-library-only command remains available (`python3 -m unittest discover -s tests -v`) for the 57 base tests; it does not collect the pytest parameterizations.

The [fixture integration](tests/test_better_stays.py) materializes each JSON case into temporary local files, runs the actual CLI in a separate process with network operations blocked by a Python audit hook, and compares the complete board, exact event disposition multiset, counts, status transitions, handover sections, warnings and diagnostics. The dependent cases consume actual predecessor outputs; error cases execute both without an output directory and over a prior valid three-file output. Input and output bytes are hashed before and after each run. Monitoring uses each case's explicit `--as-of` and 240-second threshold. The real pack also matches the committed original source copies.

The [synthetic test database](tests/fixtures/synthetic/README.md) provides 32 additional Slack records across three cities and nine health checkpoints. Its full original export now fails closed because a new reply has two incompatible parents. The tests verify that rejection in both input orders, then exercise the other 31 records using a temporary reviewed copy and the independent expected board, preserving the original fixture files. Once the board has a known association, a replay of the original conflicting record is audited while preserving the trusted relationship.

### Fixture policy decisions

The supplied 80 JSON files are unchanged. [Local policy expectations](tests/fixtures/better_stays_policy.json) explicitly record the outcomes for seven cases that differ from the pack's proposed defaults.

| Cases | Local behavior and rationale |
| --- | --- |
| 01–04, 28 | Preserve `slack_edited_ts` from source evidence to support safe version comparisons on later replays. The contract checks this extra field independently. |
| 14 | Preserve the incoming order of existing incidents and append newly allocated IDs. Reordering historical records is unnecessary for the importer; every ID and record is still checked. |
| 44, 45 | Absent and null message text are retained as empty strings and flagged for review, as previously agreed for attachment-only or incomplete messages. Non-null non-string text remains invalid. |
| 46 | A malformed supplied parent produces an audited skip with raw parent, author, text and review flag. Other valid messages remain recoverable. |
| 52 | Apply a demonstrably newer edit in place, record original and corrected text and retain its version timestamp. |
| 61 | Keep a message with missing attribution as `Unknown author`, with an explicit warning. |
| 63 | Preserve existing board text when an overlapping export supplies different content without newer edit evidence. Audit both texts so reviewers can decide. Conflicting identities newly introduced by the export fail closed. |
| Monitoring | Support the pack's 240-second threshold through the CLI; retain 300 seconds as the documented default. The real log's explicit omission marker generates an additional observable warning. |

### Results and remaining risks

Under Python 3.13.12 and pytest 9.1.1, the pack checker verified all 80 fixtures; the golden integration passed, P0 passed 52/52, P1 passed 28/28, and the full suite passed 137/137 with 344 passing unittest subtests. A clean isolated source copy without any existing output directory passed the same 137 cases. The original standard-library discovery passed all 57 base tests. The first fixture run had 51 passes and 29 failures. These exposed indistinct duplicate dispositions, unsafe ambiguity for new export identities, duplicate directory IDs, impossible reply chronology, root/reply identity collisions, missing unknown-author and possible-reopen warnings, and missing configurable monitoring thresholds and reasons/warnings. The implementation and focused regressions now cover each. The differences listed above retain intentionally chosen historical policies.

Use the [Part 2 acceptance checklist](../review-checklist.md) and [technical source and testing guide](dashboard/interview-guide.md) for a step-by-step demonstration. Refresh the dashboard source guide and snapshot after source or output changes. The fixtures and tests provide local evidence, with additional production verification required for:

- **P0, IT and support-tools owner.** Staging import compatibility and rollback, fileset-level atomicity if the process dies between report and board publication, disk-full/I/O failures, hard-link/path aliasing, and import concurrency. Existing tests simulate replacement failure and input/output path collisions.
- **P0, IT and support-tools owner.** Slack pagination and completeness, durable per-channel cursors, late arrivals during cutover, retention and missing parents. Reconcile independently against the real service before trusting a valid-looking export.
- **P0, guest-support lead.** Resolution/reopening accuracy in natural language and multiple languages, author identity conflicts and action urgency, plus human acknowledgment and follow-up of manual review flags.
- **P1, support-tools owner.** Duplicate JSON object keys, extreme timestamps, malformed fields on skipped/unrecognized events, edit/delete envelope variants, untrusted content, large exports, concurrent executions and bounded memory. Fixture tests cover ordinary malformed JSON and encoding, but do not fuzz every nested type.
- **P1, IT.** Rotated or out-of-order logs, clock skew and log truncation, alert delivery, deduplication, escalation and checker self-monitoring. Confirm the monitoring contract against actual poller logs and the on-call configuration.

Historical verification and local commits are recorded in the [work log](../work-log.md). Gabriel's personal implementation review, live demonstration and actual staging import, rollback and alert delivery remain pending.

## AI use and verification

Gabriel selected Python, reviewed the brief, and approved the recovery plan and its staged approach. ChatGPT (Codex) helped analyze the fixture edge cases, implement the CLI and focused tests, produce the operational documentation, and run and inspect the verification described above. Gabriel reviewed the Part 1 rationale and messages and approved the Part 2 approach. His personal review of the Python implementation and live demonstration are the next review activities. The [exercise prompt history](prompts/) and [chronological work log](../work-log.md) record the work and actual checks as they happened.
