# Case study review and acceptance checklist

Use this checklist for the final review of both exercises against the original Better Stays brief. All boxes start unchecked so Gabriel can record his own verification. The expected values refer to the unmodified fictional build pack and the current implementation. Retain the command output or a short note for any failed check.

The first three Part 2 requirements (correct board, safe repeat runs and audit) take priority if time runs short. The dashboard is an optional presentation aid. The live-service checks in the last operational section require a staging environment and are outside the local exercise's execution scope.

## 1. Overall requirements and deliverables

- [ ] Read the original brief in `sources/` locally, including the full queue, tool inventory, build-pack list and time budget.
- [ ] Confirm the scenario is Monday, December 7, 2026, with a 07:30 start, 08:00 handover deadline and UTC times.
- [ ] Review the exercise time allocation (approximately 20 minutes reading, 40 minutes Part 1 and two hours Part 2) against the actual work log.
- [ ] Part 1 has a standalone document to submit. Part 2 has a Git repository with reviewable commit history.
- [ ] Source fixtures match the original build pack. They contain fictional data and no real credentials.
- [ ] Both AI-use notes accurately describe what AI helped with, what Gabriel personally checked and what remains unverified.
- [ ] The work log and verbatim exercise prompt logs accurately record the work. Inspect [work-log.md](work-log.md) and [prompts/](prompts/).

## 2. Part 1 — Run the morning

Review [case-study.md](<Part 1 - Run the Morning/case-study.md>) alongside sections 3 and 4 of the original brief.

### Requirements and priorities

- [ ] Every queue item Q1–Q8 appears exactly once in the ranked action queue, with a disposition and a concise rationale.
- [ ] The Eisenhower classifications and final execution order agree with the rationale. Dependencies, delegation and operational risk are considered in the order.
- [ ] The response distinguishes events known at 07:30 from Q7 arriving at 07:45 and Q8 arriving at 08:05.
- [ ] The plan is feasible for an overloaded morning, including delegation and parallel work where appropriate.

| Check | Item | Expected decision and supporting evidence |
| --- | --- | --- |
| [ ] | 1. Q2, Lighthouse | Do now. Recover the board safely, establish a Slack handover for 07:45 and address the 08:00 deadline. 37 messages were missed, including the Porto leak. |
| [ ] | 2. Q1, token rotation | Do now. Coordinate with IT for the rotated token and verify ingestion. Errors began at 01:02 after the 23:00 rotation. Treat the token as the likely cause until verified. |
| [ ] | 3. Q3, WhatsApp | Do now. Triage 64 unanswered chats and test the routing correction. R03 runs first, overrides R01/R02 and assigns all WhatsApp chats to Team Day. |
| [ ] | 4. Q6, offboarding | Escalate. Clara remains a helpdesk admin and R06 assigns invoices to her. Revoke access, reassign work and review former employees' dependencies. |
| [ ] | 5. Q8, Heating tag | Delegate. Confirm no duplicate tag and availability by noon. |
| [ ] | 6. Q4, shift notifier | Plan for later. Confirm today's roster manually, then repair the notifier bound to a copy of the rota in a former employee's Drive and transfer ownership. |
| [ ] | 7. Q7, cleanup | Delegate discovery now and plan the cleanup with Mia and Jonas. Consider duplicate tags, unsafe rules and dependencies such as Tidecast's Expedia inbox. |
| [ ] | 8. Q5, reporting | Plan for later. Agree on the waiting-on categories and deliver by next week. |

### Two messages before 09:00

- [ ] Exactly two messages are written as send-ready communications, addressed to Ana and Pedro, with plausible timestamps before 09:00.
- [ ] Ana's message identifies the outage, the 37 missed messages, the IT coordination, Slack as the interim source, 07:45 handover and the promised status update by 07:55.
- [ ] Ana's message explicitly calls out Porto apartments 2.14 and 3.14 and the need to contact them before 09:00 for plumber access.
- [ ] Pedro's message explains R03 in plain language, states the plan to test both routing windows and correct it, and requests backlog triage before 08:00.
- [ ] Pedro's message makes priority order, assignment, escalation and the promised routing confirmation clear.
- [ ] The proposed attachments are useful and factual. The supplied incident data supports the incident handover; the individual 64 WhatsApp chats require a real Front export. The AI-use note makes this distinction clear and the response does not imply that individual chat details were available in the pack.
- [ ] Read both messages as their recipients. They give actionable context, expectations and next steps and contain no invented source facts.

### PDF submission

- [ ] Follow the [Part 1 conversion instructions](<Part 1 - Run the Morning/README.md>) to produce the final PDF yourself.
- [ ] Open the exported PDF. The main answer fits in two pages; the short AI-use note is excluded from that limit.
- [ ] Tables and messages are fully visible, readable and correctly ordered, with no clipping, awkward page breaks or missing text.
- [ ] Review the final title, candidate name, spelling and wording. Confirm that the AI-use note reflects your actual review of the final version.

## 3. Part 2 — Setup and local execution

Read the [technical README](<Part 2 - Lighthouse Catch-Up/README.md>), [build-pack README](<Part 2 - Lighthouse Catch-Up/data/README.md>) and [Marco's notes](<Part 2 - Lighthouse Catch-Up/data/lighthouse/NOTES.md>).

Run the following commands from the repository root in a terminal. The review outputs go into a new temporary directory so the ordinary generated artifacts and source fixtures remain available.

```bash
cd "Part 2 - Lighthouse Catch-Up"
python3 --version
review_dir=$(mktemp -d)
printf 'Review output: %s\n' "$review_dir"
python3 src/lighthouse.py recover --output-dir "$review_dir/first"
echo "Recovery exit: $?"
ls "$review_dir/first"
```

- [ ] Python is 3.10 or later. No third-party Python packages, network access, API credentials or external services are required.
- [ ] The two ordinary commands in the README run from a clean checkout with the included fixture copies.
- [ ] Recovery returns exit `0` and produces `board.json`, `audit.json` and `handover.md` in the selected output directory.
- [ ] Both subcommands have useful help (`python3 src/lighthouse.py recover --help` and `python3 src/lighthouse.py check --help`). Alternate input/output paths and scenario time are documented.

## 4. Part 2 requirement 1 — Corrected import candidate

The original board contains 10 incident records. The three Slack exports contain 49 records, of which 37 are at or after the 01:02 failure. Inspect `"$review_dir/first/board.json"` and compare against `data/lighthouse/board.json` and `data/slack_export/`.

- [ ] The corrected board is valid JSON and includes the `incidents` list expected by Lighthouse's importer.
- [ ] It retains all 10 original incident IDs (`LH-0431` through `LH-0440`) and adds exactly 10 new roots (`LH-0441` through `LH-0450`).
- [ ] There are **20 incident records**, exactly **10 open and 10 resolved**.
- [ ] Exactly 24 previously missing thread replies have been attached to their correct roots, including updates to incidents reported before the outage.
- [ ] Every incident contains its ID, original channel, precise `slack_ts`, text, UTC report timestamp, reporter, status, resolution time and updates list. Each reply retains its own Slack timestamp, text, UTC time and author.
- [ ] Incident IDs are unique numerically and each `(channel, slack_ts)` identity appears once across all roots and replies. The same timestamp in another channel is permitted.
- [ ] New IDs follow global Slack timestamp order, across all three channels, with a deterministic channel tie break. Existing IDs stay stable.
- [ ] Slack timestamps retain all six fractional digits; human-readable board times use UTC seconds.
- [ ] Source metadata and existing unknown fields are preserved. The candidate's snapshot metadata describes the original board export; Marco's importer reads the `incidents` list.
- [ ] User and bot names match the supplied user directory, with a reasonable ID or username fallback when unknown.

### Representative source cases

| Check | Case | Expected candidate behavior |
| --- | --- | --- |
| [ ] | Porto leak, `LH-0446` | Open with four replies, including the newer Slack edit and the 06:50 day-team instructions for both apartments. The 05:10 "Not resolved yet" reply does not close it. |
| [ ] | Related Porto alert, `LH-0447` | Helpdesk alert #88259 remains a separate incident, with a related-report review flag. |
| [ ] | Related Lisbon reports, `LH-0438`/`LH-0448` | Both 1.07 Baixa reports retain their original identities and remain open. The cross-reference is flagged. |
| [ ] | Lisbon oven, `LH-0432` | The existing incident receives its newer technician update for Monday 14:00. |
| [ ] | Definite resolution, `LH-0433` | Existing incident is resolved from the confirmed thread update at 06:20 UTC. |
| [ ] | Orphan invoice reply, Seville | No invented root is created. The audit preserves the missing parent timestamp, original text and Diego Romero's name. |
| [ ] | Channel membership and Standup reminder | Noise events are skipped and never become incident records. |
| [ ] | Helpdesk incident alerts | Genuine incident alerts are included with bot attribution, including conversations #88247 and #88259. |

## 5. Part 2 requirement 2 — Safe and repeatable recovery

```bash
python3 src/lighthouse.py recover \
  --board "$review_dir/first/board.json" --output-dir "$review_dir/repeat"
echo "Repeat exit: $?"
cmp "$review_dir/first/board.json" "$review_dir/repeat/board.json"
echo "Board comparison exit: $?"
cmp "$review_dir/first/handover.md" "$review_dir/repeat/handover.md"
echo "Handover comparison exit: $?"
```

- [ ] Replaying the same export against the corrected board returns `0`.
- [ ] Both `cmp` operations return `0`; the repeated board and handover are byte-identical.
- [ ] Repeated audit reports 49 input events and 49 skips, including 46 already represented, one membership event, one Standup reminder and one orphan.
- [ ] The repeated audit has zero new incident roots, thread updates, edits or status changes.
- [ ] A newer export containing an overlapping history adds only genuinely new roots/replies or confirmed newer edits; the prior records and IDs remain stable.
- [ ] Newer Slack edits update the matching event in place. Older or conflicting text without newer edit evidence leaves the board text intact and records the conflict in the audit.
- [ ] A newer edit that retracts the reply responsible for resolution prompts reassessment of the thread and an audited status change where applicable.
- [ ] A conflicting parent relationship is audited and cannot move an existing reply to a different incident.
- [ ] Duplicate incident IDs/events and malformed board records fail validation before a new candidate is produced.
- [ ] Each generated file is written via temporary file and atomic replacement. Review the matching reports from a successful run; an interrupted run may leave files from different runs.

Exercise the input-overwrite guard on generated review files only:

```bash
python3 src/lighthouse.py recover \
  --board "$review_dir/first/board.json" --output-dir "$review_dir/first"
echo "Overwrite attempt exit: $?"
cmp "$review_dir/first/board.json" "$review_dir/repeat/board.json"
echo "Preservation comparison exit: $?"
git diff --exit-code HEAD -- data/
```

- [ ] Overwrite attempt returns `2` with an explanation that output must be separate from input files.
- [ ] The preserved candidate still matches the repeat board exactly. The Git fixture comparison returns `0` and produces no diff.
- [ ] If the source build pack is available locally, run `diff -qr ../sources/better-stays-build-pack data` from Part 2 and confirm no differences (exit `0`).

## 6. Part 2 requirement 3 — Complete audit trail

Open `"$review_dir/first/audit.json"` and `"$review_dir/repeat/audit.json"`.

- [ ] The first audit records one disposition for every one of the 49 input export records. Each entry has the channel, Slack timestamp, action and reason, with an incident ID wherever applicable.

| Check | First-run audit metric | Expected count |
| --- | --- | ---: |
| [ ] | `input_events` | 49 |
| [ ] | `add_incident` | 10 |
| [ ] | `add_update` | 24 |
| [ ] | `skip` | 15 |
| [ ] | `already_present` | 12 |
| [ ] | `channel_membership` | 1 |
| [ ] | `standup_reminder` | 1 |
| [ ] | `orphan_reply` | 1 |
| [ ] | Status transitions | 7 |
| [ ] | Events with review flags | 4 |

- [ ] The action counts sum to 49 and the skip reason counts sum to 15. Seven status transitions are recorded separately from event dispositions.
- [ ] Every status transition includes incident identity, triggering event timestamp, reason and before/after status and resolution time. The seven expected transitions affect `LH-0441`, `LH-0440`, `LH-0444`, `LH-0449`, `LH-0443`, `LH-0433` and `LH-0436`.
- [ ] The four review flags identify ambiguous resolution language in `LH-0443` and `LH-0446`, and related reports in `LH-0447` and `LH-0438`.
- [ ] The audit explains why an edited event, a conflicting thread, stale text or unsupported event was treated as it was whenever these situations occur; verify the synthetic tests in Section 9.
- [ ] The audit preserves accurate source context for skipped orphan replies and conflicts so that support staff can investigate them.

## 7. Part 2 requirement 4 — 08:00 day-team handover

Open `"$review_dir/first/handover.md"`.

- [ ] The summary is readable, short enough for a shift lead and clearly identifies all source times as UTC.
- [ ] It includes exactly 10 open incident records grouped by city: Lisbon 6, Porto 3 and Seville 1. Resolved incidents are omitted.
- [ ] Each open incident includes a stable ID, original reporter, source report time and description, plus up to two recent thread updates with author and time.
- [ ] The Porto 2.14 leak includes the 09:00 plumber visit, impact on 3.14 and calls required for both apartments before 09:00.
- [ ] Lisbon 2.08 has cleaning confirmed for 08:00; Lisbon 2.05 has a technician proposed for 14:00; Lisbon 3.04 with no thread reply prompts verification with the reporter.
- [ ] Seville 1.03 shows the guest request for a visit after 10:00. Relevant actions, deadlines and uncertain arrangements remain visible from source text.
- [ ] Related-report notes are visible. The total is described as incident records rather than deduced unique guest issues.
- [ ] An entirely resolved board generates an explicit empty handover rather than a blank or misleading summary.
- [ ] The shift lead could use this handover while continuing to check Slack for events after the 07:30 export cutoff.

## 8. Part 2 requirement 5 — Immediate failure detection

Run from the same directory:

```bash
python3 src/lighthouse.py check --as-of 2026-12-07T01:00:03Z
echo "Before outage exit: $?"
python3 src/lighthouse.py check --as-of 2026-12-07T01:02:02Z
echo "First failure exit: $?"
python3 src/lighthouse.py check --as-of 2026-12-07T07:30:05Z
echo "Morning check exit: $?"
python3 src/lighthouse.py check --log "$review_dir/missing.log"
echo "Unreadable log exit: $?"
```

| Check | Scenario | Expected result |
| --- | --- | --- |
| [ ] | 01:00:03 UTC, before outage | `healthy: true`, last successful poll 01:00:02, exit `0`. |
| [ ] | 01:02:02 UTC, first failure | `healthy: false`, `poll_error`, `invalid_auth`, first failure at 01:02:02, exit `1`. |
| [ ] | 07:30:05 UTC, page loads | Still unhealthy. Last success 01:00:02 and first failure 01:02:02, exit `1`. |
| [ ] | Unreadable log | Clear error on stderr and exit `2`. |
| [ ] | Quiet successful poll | `new=0` is healthy when all three channels were polled. |
| [ ] | Staleness boundary | Healthy at 4 minutes 59 seconds since last success, `stale_poll` at exactly five minutes. |
| [ ] | Partial poll | Incomplete channel count is a failure, even if a message was retrieved. |
| [ ] | Genuine recovery | A subsequent successful poll of all three channels clears prior errors. |
| [ ] | Page uptime only | No successful poll produces `no_successful_poll`. |

- [ ] The failure alert is machine-readable JSON with a nonzero exit status suitable for a scheduled check. The explicit error would alert at the first failed poll, without waiting six hours.
- [ ] The scenario time uses only log events at or before that time. The default CLI check uses current UTC time.
- [ ] The README describes running the checker independently, alerting an active owner and monitoring the checker itself.

## 9. Automated regression suite and live code review

```bash
python3 -m unittest discover -s tests -v
```

- [ ] The complete suite passes all 18 tests (10 recovery, three handover and five health). If tests have subsequently been added, record the actual discovered total.

| Check | Test module | Coverage to review |
| --- | --- | --- |
| [ ] | `test_recovery.py` | Real fixture accounting, leak updates, related records and review flags. |
| [ ] | `test_recovery.py` | Definitive and ambiguous resolution statements, partial/newer exports and resolution transitions. |
| [ ] | `test_recovery.py` | Idempotent replay with reversed input order, cross-channel identities, deterministic IDs and unknown authors. |
| [ ] | `test_recovery.py` | Newer edits, stale replay and corrected resolution edits. |
| [ ] | `test_recovery.py` | Duplicate board identities, missing fields, conflicting parents and preserved input files. |
| [ ] | `test_handover.py` | Correct open records and city counts, preserved deadline context, empty handover and actual file output. |
| [ ] | `test_health.py` | Actual onset of failure, healthy quiet poll, stale boundary, partial/full recovery, page-only uptime and CLI exit codes. |

- [ ] Every Python change includes new or updated tests covering at least two relevant use cases, including a meaningful boundary, failure, replay or regression case. Focused tests and the whole suite are rerun before commit.
- [ ] Read `src/lighthouse.py` and every test script. Be able to explain each section's purpose and what the tests prove.
- [ ] Practice tracing one new root, one reply to an old incident, one already-present event and one edit through `recover`, `board_index` and `reconcile_existing`.
- [ ] Explain the tradeoffs of exact channel/timestamp identity, chronological ordering, conservative resolution detection, review flags and safe repeatability.
- [ ] Practice a reversible live change in an isolated copy or branch, such as a configurable health threshold or a resolution-rule example. Update at least two relevant test cases, run the focused and full suite, and inspect results.

## 10. README, operating plan and limits

- [ ] The Part 2 README explains setup from a clean checkout, input/output formats, commands and exit codes, actual test results and recovery counts.
- [ ] Decisions and assumptions are documented against Marco's notes, including conservative resolution, related record handling and preserving historical board entries rather than pruning old resolved records during recovery.
- [ ] Known limitations are accurately disclosed: local snapshot only, no Slack API calls, live imports, nested edit events, deletion ingestion, inferred semantic deduplication, expired parent reconstruction, automatic retention pruning or general natural-language resolution understanding.
- [ ] The handover's scope ends at 07:30 and includes up to two recent updates per incident.
- [ ] The specialist owns the integration/tool/runbook; Mia owns the support workflow; IT owns credential rotation; an active backup and alert owner are identified or proposed.
- [ ] Monitoring checks actual poll success across all channels, including quiet periods, and routes active alerts to an owner and `#support-tools` with escalation and deduplication.
- [ ] The runbook covers stopping the poller, backing up, collecting overlapping Slack history, preparing and reviewing a candidate, importing, restarting, reconciling the cutoff-to-restart gap and verifying actual ingestion.
- [ ] Rollback preserves the pre-run backup and subsequent updates, explains full-board replacement and verifies restored polling and board state.
- [ ] Production readiness explains staging compatibility, durable cursors/replay, secure credentials, independent health/reconciliation, ownership, retention and backup/restore drills.
- [ ] The AI-use note identifies the actual tool, its contributions and Gabriel's own checks; it does not claim that a real deployment or live integration has been verified.

## 11. Optional dashboard — Presentation review

If `dashboard/index.html` is included, use this section to validate the supplementary offline, read-only view against the authoritative CLI artifacts. The dashboard displays captured results; running or refreshing the Python tool is a terminal operation.

- [ ] Open `dashboard/index.html` directly in a browser with the bundled CSS and `snapshot.js` in place. It loads without a server or network request.
- [ ] The original/recovered toggle shows 10 and 20 incident records respectively. The recovered counts are 10 open, 10 resolved, and 34 additions (10 roots and 24 replies).
- [ ] On the recovered board, filter by city and status. Porto open shows three records, Lisbon open six, Seville open one. Search for `LH-0446` and inspect the water-leak thread and action context.
- [ ] Incident detail views show readable original report and update text, author, timestamps and status. Empty searches display a clear result.
- [ ] Audit view shows 49 records, 15 skips, seven status transitions and four flagged events. Filters for added incidents, added updates, skips and review flags agree with the audit JSON, and the orphan reply can be inspected.
- [ ] Handover and health views agree with the generated Markdown and JSON. Repeat-run verification shows 49 skips, identical board/handover and zero status changes.
- [ ] Navigation, toggle controls, search fields, filters and detail controls work with keyboard and mouse; the interface remains readable at narrow widths.
- [ ] The dashboard is visibly identified as a static snapshot. Its buttons navigate or filter the results; CLI commands are documented for generating a fresh snapshot.
- [ ] If refreshing the snapshot, follow the dashboard instructions in the Part 2 README. Regenerate the normal recovery, repeat-run and health outputs first, then run `node dashboard/refresh_snapshot.mjs` with Node.js installed. Compare the refreshed values against those actual outputs.

## 12. Staging and production verification (future work)

These are acceptance gates for a real deployment, not claims about the fictional local exercise. Review that the README addresses them, and execute them only with an authorized staging instance and appropriate access.

- [ ] Actual Lighthouse importer accepts the candidate format and preserves expected fields, IDs, roots and replies. Validate the next generated incident ID and import rejection behavior.
- [ ] Stop/restart and import behavior is exercised on staging. Confirm a fresh board export matches the reviewed candidate plus subsequently ingested events.
- [ ] New incident roots and thread replies arrive from each of the three Slack channels, including a Helpdesk alert. Verify complete polling without duplicates or omissions.
- [ ] Simulate expired credentials, partial polling, no heartbeat and recovery. Confirm timely delivery to the active on-call owner, escalation, deduplication and monitoring of the checker itself.
- [ ] Reconcile the export-to-restart gap and test replay from a durable cursor, including events posted while the poller is stopped.
- [ ] Test rollback using preserved snapshots and all later Slack events. Verify no loss of post-backup updates and repeat the health check.
- [ ] Review service-account ownership, least privilege, secure token rotation, backup ownership, privacy/retention, concurrency and operational handoff.

## 13. Final submission and personal sign-off

- [ ] Part 1 PDF is final and its two-page main-answer limit is verified.
- [ ] Part 2 works from a clean checkout, including the documented recovery, repeat-run comparison and health check, and the complete suite passes.
- [ ] Fixture copies, source code, tests, docs, exercise prompts and work log are included in Git. Private application materials, source archives, notes, credentials and generated output directories are excluded.
- [ ] Review `git status --short`, `git diff --check` and `git log --oneline` for a clean, meaningful and truthful history before publication.
- [ ] Review the final repository as a reader, with the README as an entry point and clear access to both case-study parts.
- [ ] Record any failed, deferred or unverified requirement with its explanation in the appropriate README or work log.
- [ ] Update both AI-use notes to reflect personal verification actually completed during this checklist.
- [ ] Be ready to demonstrate the CLI and explain or modify the code live in the follow-up call.
- [ ] Publish the repository when ready and submit its link together with the separate Part 1 PDF using the original brief's submission instructions.

### Review record

| Field | Record |
| --- | --- |
| Reviewer and date | |
| Git commit reviewed | |
| Python version / OS | |
| Test suite result | |
| Recovery / repeat / health result | |
| PDF pagination | |
| Known failures or deferred items | |
| Final decision | Ready / needs revisions |
