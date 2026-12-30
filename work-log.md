# Case study work log

This document records the AI-assisted exercise work in the order it occurred. Times below are local session times (CET) on December 30, 2026. The fictional incident scenario takes place on December 7, 2026, in UTC. The [prompt history](prompts/) contains the verbatim exercise prompts.

## 1. Part 1 — Review of the eight queue items (10:06–10:07)

**Action.** Gabriel read the original case brief and proposed initial Eisenhower Matrix classifications. Codex reviewed the eight items against the PDF, tool inventory, Lighthouse notes and failure log, and recommended the following changes:

- Q5, weekly incident reporting, moved to important but not urgent because it helps the support team identify responsibility and blockers, with a deadline of next week.
- Q6, Clara's offboarding, moved to important and urgent because Clara was still listed as a helpdesk administrator and rule R06 routed invoices to her. The other former employees' accounts and automation dependencies also required review.
- Q1 and Q2 were treated as one connected operational incident, with Q2 addressed first and the Slack token rotation investigated as a likely cause. Q3 required clearing the 64 unanswered guest chats and correcting the higher-priority catch-all rule R03.

The recommended priority order was **Q2, Q1, Q3, Q6, Q8, Q4, Q7, Q5**, with parallel delegation of the backlog and security escalation. The review also identified Q7's arrival at 07:45 and Q8's arrival at 08:05.

**Result.** Gabriel accepted the proposed classifications and priority order. The original prompt was recorded in the [Part 1 prompt log](<Part 1 - Run the Morning/prompts/20261230_prompt.md>).

## 2. Part 1 — Draft the response and delegate helpdesk discovery (10:16–10:20)

**Decision.** Gabriel suggested delegating Q7's initial work while scheduling the actual helpdesk cleanup. The revised approach assigns an experienced agent, nominated by Mia, to propose ticket types and map existing tags. Jonas provides reporting and dependency input, and Gabriel owns the eventual technical implementation. The cleanup must account for dependencies such as Tidecast's Expedia inbox and existing reporting data.

**Implementation.** Codex completed [case-study.md](<Part 1 - Run the Morning/case-study.md>) with:

- Gabriel's personal rationale for using the Eisenhower Matrix, complemented by delegation, dependencies and operational risk.
- A two-by-two matrix and all eight queue items in the agreed order, each with a classification, decision, action and one-sentence rationale.
- Two proposed Slack messages to Ana and Pedro, including the 07:45 handover uncovered in the Slack export and the need for the day team to call Porto apartments 2.14 and 3.14 before 09:00 for plumber access.
- A factual AI-use note identifying the review and drafting assistance.

**Verification.** Checked all eight IDs and their exact order, the matrix groups, the two messages, the AI-use note and the absence of unresolved placeholders. The Markdown diff passed `git diff --check`. The draft was committed locally in `57ab001` (10:19:55).

## 3. Part 1 — Expand the handover and backlog messages (10:27–10:30)

**Action.** Gabriel personally reviewed the draft and confirmed the rationale, original messages and AI-use note. He requested more context up front in both communications, including AI-assisted supporting documents.

**Implementation.** Codex expanded Ana's message to describe a handover covering the open incident records, locations, source updates, contacts, actions and deadlines. Pedro's message describes a Front triage sheet with all 64 unanswered conversations, links, waiting times, summaries, proposed priorities and assignment status. It asks Pedro to validate priorities, coordinate the assignments and flag coverage or escalation needs. The candidate triage attachment would be prepared from the live queue, for which the case brief provides the aggregate count only. Part 2 later produces the incident handover from the supplied data.

**Verification.** Rechecked the priority order, both expanded message drafts and both attachment references. Updated the AI-use note to reflect Gabriel's actual review and the proposed attachment scope. The revised Markdown was committed in `21e36cf` (10:30:14). PDF pagination remains for Gabriel's final conversion.

## 4. Part 2 — Inspect the data and approve the implementation plan (10:27–10:30)

**Action.** Codex inspected the original board, all three Slack exports, user directory, Lighthouse log and Marco's notes.

| Source check | Result |
| --- | ---: |
| Existing incident records | 10 |
| Lisbon export records | 20 |
| Porto export records | 18 |
| Seville export records | 11 |
| Total export records | 49 |
| Records before 01:02 | 12 |
| Records at or after 01:02 | 37 |

The exports include existing events, replies to earlier incidents already on the board, an orphan thread reply, a Slack edit, noise events, related incident reports, and potentially misleading resolution statements. The plan was to implement recovery plus audit first, then the day-team handover, poller health check and operating documentation. Gabriel explicitly approved the dependency-free Python CLI approach. His approval is recorded in the [Part 2 prompt log](<Part 2 - Lighthouse Catch-Up/prompts/20261230_prompt.md>).

## 5. Part 2 — Implement board recovery and audit (10:30–10:36)

**Implementation.** In [src/lighthouse.py](<Part 2 - Lighthouse Catch-Up/src/lighthouse.py>), Codex created a standard-library Python CLI and a recovery function that:

- Deep-copies the existing board and validates incident IDs and Slack event identities. Uses the channel and exact Slack timestamp as a composite key and assigns new incident IDs in global timestamp order above the highest existing ID.
- Reconciles the entire overlapping export. Attaches thread replies to matching roots in the same city, including older incidents. Retains Helpdesk incident alerts, skips membership and Standup events, and records missing parents without fabricating incident roots.
- Preserves distinct root messages with stable IDs. Uses explicit references in replies to flag potentially related reports for human review.
- Applies a confirmed newer edit to the existing event using `edited.ts`, rejects conflicting or older text, and keeps previously valid resolution status unless an edit invalidates its source confirmation. Checks resolution wording conservatively to handle examples such as `Not resolved yet` and `Will be resolved at 06:00`.
- Writes a compatible candidate `board.json` and a structured `audit.json` to a separate output directory. Output files are replaced atomically, and paths that would overwrite an input are rejected.

**Results.** The recovery added 10 incidents and 24 replies, skipped 12 already represented events, two noise events and one orphan reply, and recorded seven transitions to resolved. The recovered board contains 20 incident records, 10 open and 10 resolved. All 49 export records were accounted for.

**Verification.** The first attempted test invocation used an incorrect relative path and discovered zero tests. Codex corrected the path and ran the focused recovery tests and full suite. All 10 tests passed. They exercised overlap, event order and city identity, the fixture's ambiguous and related reports, edits, stale exports, conflicting threads, malformed and duplicate board records, input preservation and repeatability. A normal command-line run followed by a second run using the corrected board produced byte-identical board files. The second audit reported 49 skips and zero status changes.

Committed the recovery implementation and [recovery tests](<Part 2 - Lighthouse Catch-Up/tests/test_recovery.py>) in `bb5b456` (10:36:39).

## 6. Part 2 — Produce the day-team handover (10:36–10:38)

**Implementation.** Added a deterministic Markdown generator to the same CLI. It groups open records by city, retains the incident ID, reported issue, reporter and time, and includes the latest two source updates where available. It flags references to potentially related reports and marks records without a thread update for follow-up.

The supplied data produces six open records in Lisbon, three in Porto and one in Seville. The Porto leak remains open and includes the plumber booking for 09:00 and the required guest calls before then. The report also includes the 08:00 cleaning confirmation and the revised oven technician appointment. This output provides the incident supporting document described in Ana's Part 1 message, with the supplied export cutoff at 07:30.

**Verification.** Three [handover tests](<Part 2 - Lighthouse Catch-Up/tests/test_handover.py>) confirmed open-versus-resolved filtering, city group counts, deadlines, related-report review flags, an empty handover and normal file creation. All 13 tests passed in the full suite. The board and handover were byte-identical after replaying the export against the corrected board.

Committed in `cf78861` (10:38:03).

## 7. Part 2 — Detect poller failures (10:38–10:39)

**Implementation.** Added the `check` subcommand, which parses successful polls across all three channels and explicit polling errors from the local log. It treats a successful poll with zero new messages as a healthy heartbeat, alerts on authentication failures or incomplete polling, and alerts if a successful poll is absent or five minutes old. The `--as-of` argument makes checks reproducible at a particular scenario time. A nonzero exit status and JSON output serve as the alert stub.

**Verification.** Five [health tests](<Part 2 - Lighthouse Catch-Up/tests/test_health.py>) exercised the actual outage, healthy quiet periods, staleness at the five-minute boundary, partial polling, later recovery, an HTTP uptime-only log and CLI exit codes. The full suite passed all 18 tests. A CLI check at 01:00:03 returned healthy. At 01:02:02 the checker returned exit code `1` and identified the first `invalid_auth` error. The 07:30 check retained that failure even though the board page loaded successfully.

Committed in `2a5b09e` (10:39:30).

## 8. Part 2 — Refine audit details and resolution correction (10:40–10:41)

**Action.** Reviewed the completed recovery path for cases that could create a misleading resolution or require additional manual follow-up.

**Implementation.** Changed resolution detection to consider the last statement mentioning resolution, so a later correction within a single reply can override an earlier one. Expanded audit records for orphan replies, conflicting parent relationships and stale text to include the available source details. Exposed the reason for each resolution transition, including correction of a previously confirmed resolution by a newer edit.

**Verification.** Updated the recovery tests for contradictory resolution statements, corrected edit reasons, orphan text and author, and source versus board text and parent conflicts. All 10 focused recovery tests and all 18 tests in the full suite passed. Repeated the actual recovery and byte comparisons with the same successful results.

Committed in `81a7e9b` (10:41:14).

## 9. Part 2 — Verify a clean snapshot and document operation (10:41–10:45)

**Action.** Extracted a clean committed source snapshot using `git archive` and ran both ordinary CLI commands plus the full test suite from that snapshot. Repeated recovery using the generated board and compared both candidate files. Also compared the fixture directory against the original extracted build pack.

| Check | Actual result |
| --- | --- |
| Clean snapshot recovery | Exit `0`, 10 new roots, 24 new replies, 15 skips |
| Corrected board | 20 records, 10 open and 10 resolved |
| Health check at 07:30:05 | Exit `1`, first failure at 01:02:02 |
| Full automated suite | 18 tests passed under Python 3.13.12 |
| Repeated recovery board and handover | Byte-identical to the first run |
| Repeated recovery audit | 49 skips, zero status changes |
| Original versus working fixture copies | Identical (`diff -qr` produced no differences) |

**Documentation.** Completed the [Part 2 README](<Part 2 - Lighthouse Catch-Up/README.md>) with clean-checkout commands, actual result counts, implementation decisions, deviations from Marco's notes, limitations, monitoring and ownership, cautious import and rollback steps, and production-readiness checks. It calls out the gap between the export cutoff and poller restart and the need to keep the Slack handover available until that gap is reconciled. The current tool operates locally on files, with a real Lighthouse import and live Slack integration test remaining staging activities.

## 10. Consolidate the chronological record (10:43–10:45)

At 10:39, while the implementation was being finalized, Gabriel requested a human-readable record of the steps, actions and implementation changes. Codex created this log and linked it from the [repository README](README.md). The exercise prompts, incremental commits, exact test results and documentation provide the evidence for the AI-assisted work. The initial Part 1 response was personally reviewed by Gabriel, and he approved the Part 2 design. Final Part 1 PDF pagination, Gabriel's direct review of the Python code, and live presentation preparation remain the final review activities.
