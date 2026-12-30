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

## 11. Part 2 — Annotate the Python implementation and tests (11:00–11:03)

**Action.** Added section headings and explanatory comments throughout the main Python script, the three test scripts and Part 2's ignore configuration to support Gabriel's live review. Covered the event index, timestamp precision, thread reconciliation, resolution heuristics, edit ordering, review flags, handover, atomic file replacement and poller health checks.

**Verification.** Strengthened the existing tests for deterministic incident IDs and the last successful poll before the outage. All 10 recovery tests, five health tests and three handover tests passed individually, followed by all 18 tests in the full suite. Compared the main script's Python abstract syntax tree against the committed version and confirmed it was identical. `git diff --check` passed.

## 11. Assess optional dashboard scope (11:01–11:03)

Gabriel proposed a simple Flowbite dashboard to review listings and run the Python functions, and asked whether its cost was appropriate for the exercise. Codex inspected the existing file-based recovery, generated artifacts and CLI, and reviewed Flowbite's installation documentation. The data source is the supplied JSON export and corrected JSON board. An interactive web interface would need a local controller to execute the recovery and health functions, frontend assets, and new integration tests. A database would expand the existing storage design beyond the exercise requirements.

The recommendation is to prioritize the tested CLI and existing readable handover for the submission. If a browser-based review aid is useful, the reduced scope is one offline page with the original and corrected board counts, incident listings, audit summaries and handover, plus three fixed actions for recovery, repeat-run verification and the health check. A plain HTML view has lower setup cost. This assessment adds no implementation code and leaves the existing recovery and data architecture available for the demonstration.

## Final acceptance checklist (11:10–11:13)

**Action.** Created [review-checklist.md](review-checklist.md) and linked it from the root README. It covers both Part 1 and Part 2 against the original brief, expected fixture outcomes, regression cases, operating documentation, optional dashboard review, future staging verification and submission sign-off. All checkboxes remain open for Gabriel's personal review.

**Verification.** Executed the checklist's recovery, repeat-run, input-overwrite, fixture comparison and health-check commands using a separate temporary output directory. Recovery and repeat returned `0`; both candidate comparisons and both fixture comparisons returned `0`; the overwrite guard and missing-log check returned `2`; the pre-outage check returned `0` and the two outage checks returned `1`. All 18 automated tests passed under Python 3.14.3. PDF pagination, browser review and live-service staging checks remain to be performed in their respective review environments.

## 12. Build the optional static Flowbite dashboard (11:05–11:16)

**Decision.** Gabriel requested a local HTML dashboard using Flowbite, then specified that it should be visual only, with no backend. The revised scope is a read-only browser aid for reviewing the existing results. The CLI remains the tool for executing the recovery and health functions.

**Implementation.** Codex added [dashboard/index.html](<Part 2 - Lighthouse Catch-Up/dashboard/index.html>), a single responsive page with summary counts, original and recovered incident listings, expandable thread details, searchable audit dispositions and skip reasons, captured repeat-run verification, the day-team handover, and the health-check result. The controls switch and filter visual views. The actual Flowbite 5.0.0 CSS is bundled locally with its MIT license. The page uses native HTML, CSS and JavaScript and opens directly from the file system, so it requires neither a server nor a database connection. The static `snapshot.js` contains data derived from the generated CLI files and the original board, with an optional offline Node.js refresh script documented in the technical README.

**Verification.** Compared the bundled snapshot with the source board, recovered board, audit, handover, repeat-run outputs and recorded health-check JSON. Opened the local HTML file in an isolated offline Edge browser using a temporary Playwright Core installation. Verified summary counts, original/recovered toggle, search, city/status and audit filters, expandable threads, keyboard tab navigation, handover and health result, and responsive viewport widths of 320, 375, 768, 1024 and 1440 pixels. Inspected desktop and mobile screenshots. The browser made no HTTP requests and reported no console warnings or errors. JavaScript syntax checks passed, the fixture copies still matched the original extracted build pack, and all 18 existing Python tests passed. No Python implementation changes were required for the dashboard.

## 13. Condense Part 2 checklist and expand test coverage (11:16–11:23)

**Action.** Gabriel requested a Part 2-only checklist with links to the existing test code and coverage for any missing brief requirements. Reduced [review-checklist.md](review-checklist.md) from 150 to 40 checks, mapped the five functional requirements to exact test-function links, and retained separate manual documentation, dashboard and future staging checks. Updated the root and technical READMEs.

**Implementation.** Expanded the suite from 18 to 32 tests and strengthened existing assertions. The new coverage checks per-event source mapping and retained original records, exact resolution timestamps, out-of-order overlapping exports and duplicate replies, invalid parents, supported/noise event types, retracting one of multiple resolution confirmations, invalid timestamps and file inputs, atomic replacement failure, repeat-run file bytes and input preservation, handover update ordering, immediate partial-poll failures, time-zone cutoff and CLI errors, and dashboard snapshot consistency. No changes were required to the main Python implementation or fixture files.

**Verification.** All focused module runs passed (18 recovery, eight health, four handover and two dashboard tests). The full suite passed all 32 tests under Python 3.14.3. Verified all 32 checklist reference definitions point to the exact test-function lines, confirmed there are 40 checkboxes and no Part 1 checklist content, and ran `git diff --check`. All boxes remain open for Gabriel to complete personally.

## 14. Part 2 — Synthetic recovery database and regression testing (11:23–11:31)

**Action.** Gabriel requested a synthetic database based on the original case study and a full regression run covering workflows, missing scenarios and edge cases. Created a separate [synthetic fixture set and coverage guide](<Part 2 - Lighthouse Catch-Up/tests/fixtures/synthetic/README.md>) with three existing board records, 32 export records across three cities, a two-record newer export and nine poller-health checkpoints. Specified the expected board and named per-record audit dispositions independently before running recovery.

**Findings and fixes.** The new tests reproduced two defects: contracted negation (including curly apostrophes) incorrectly closed two incidents and removed them from the handover, and malformed explicit thread parents were treated as absent. Fixed the resolution matcher and parent timestamp handling one at a time. Added seven synthetic tests covering every audit row, the complete expected board, health checkpoints, handover, byte-identical repeat recovery, late parent recovery, malformed parent values for new and known events, and empty exports.

**Verification.** All seven focused synthetic tests and all 39 tests in full discovery passed under Python 3.14.3. Direct CLI recovery produced five new incidents, 11 updates, two edits and 14 skips for an eight-incident board (six open, two resolved). Repeat recovery produced 32 skips and byte-identical board and handover files. The rate-limit check returned 1 and the later full-poll check returned 0. The expected candidate matched the actual CLI output, the original build-pack fixture directory comparison returned no differences, and `git diff --check` passed. Updated the acceptance checklist and technical README with the new coverage and results.

## 15. Prepare the dashboard for the interview (11:23–11:36)

**Action.** Gabriel asked to make each dashboard section traceable to its source data and Python implementation, with clickable lines and a terminal verification guide.

**Implementation.** Codex added a source trace disclosure for the overview, original/recovered board, recovery audit, repeat run, handover and health check. Every disclosure identifies the files used, shows exact Python excerpts and links to the corresponding implementation and test definitions. The Markdown [interview walkthrough](<Part 2 - Lighthouse Catch-Up/dashboard/interview-guide.md>) contains the same excerpts in fenced Python blocks. The static local `source.html` viewer opens the captured file at a highlighted line, displays its raw-file link and editor location, and supports jumping to other Python or JSON lines. Each audit event now has a link to the exact Slack timestamp in its city export, and incident details link original/recovered board records and available roots and replies. The dashboard's Testing guide tab includes nine steps with copyable CLI commands and expected results, covering fresh recovery, audit inspection, handover, repeat verification, health before and during the outage, synthetic tests, the full suite and optional static snapshot refresh. The `refresh_guide.mjs` script derives line numbers from the actual source and test definitions to keep the trace and guide consistent. The dashboard remains offline and read-only.

**Verification.** Added two automated dashboard tests that compare captured source files and fenced excerpts against local files, verify the current test count and all 49 audit event and 30 original/recovered incident locations, and check captured output content. Ran the four focused dashboard tests, the seven synthetic tests and the entire 41-test suite under Python 3.13.12. Ran the interview CLI commands against a fresh `output/interview` directory and confirmed exact recovery counts, 10 open/10 resolved, the handover deadlines, byte-identical repeat outputs and health exit codes 0/1/1 at the three scenario times. Verified the source links, highlighted line, line jump, all six trace disclosures, audit and board record links, nine guide steps, clipboard feedback, responsive layout and offline browser console using isolated Edge. Repeated the browser check and all 41 tests from a clean Git snapshot of commit `cf7f538` without the ignored `output/` directory. No runtime network requests or backend service were needed. Updated README instructions and acceptance checklist links, while keeping all original fictional fixtures intact.

## 17. Part 2 — Empty-input recovery and dashboard regression testing (11:35–11:46)

**Action.** Gabriel asked what happens when message text, author or thread data is empty and requested tests proving recovery, audit and dashboard generation still work. He clarified that an invalid supplied thread timestamp must be a validation error that does not prevent the scripts from running.

**Implementation.** Reproduced failures for missing/null Slack text and whitespace-only attribution. Normalized absent/null Slack text to an empty string, retained blank source messages and flagged them for review, and made author fallback handle blank names. Added readable placeholders to the handover and dashboard. Changed invalid supplied thread references to audited `invalid_thread_parent` skips, preserving the raw parent, source text and author and allowing remaining valid events to recover. Absent or self-referencing parent fields still identify incident roots. Existing board shape and event identity validation remain strict.

**Verification.** Added seven empty-input tests, updated the existing malformed-parent and invalid-text tests, and rebuilt the dashboard source viewer and interview guide. All 48 tests passed under Python 3.14.3, including the Node.js snapshot and guide build from isolated incomplete-data fixtures. In an isolated headless Edge profile, the generated page rendered two incidents and four audit records (two roots, one update, one invalid-parent skip), with the blank-message, unknown-author and empty-thread placeholders and the invalid-parent review message. The original 49-record recovery, repeat-run audit and dashboard snapshot tests passed, the original build-pack copies matched, and all 48 checklist test references resolved. The committed dashboard data remains the original case-study snapshot.

## 18. Part 1 — Audit revisions and interview preparation (11:58–12:05)

**Action.** Gabriel requested the Part 1 improvements from the read-only case-study audit, in a separate session, and asked for beginner-friendly explanations to prepare for the interview. Recorded the exact prompt in the Part 1 prompt log.

**Implementation.** Preserved the original submission structure and priority order. Revised the two messages to reflect when the Slack export and live WhatsApp information would be available. Clarified the safe recovery sequence, routing verification and rollback, offboarding and connected workflows, tag checks, investigation of the existing shift notifier, risky helpdesk rules, waiting-on ownership and morning timeline. Added a [plain-language interview guide](<Part 1 - Run the Morning/interview-guide.md>) covering all eight decisions, the times and people involved, industry terms, likely questions and concise talking points.

**Verification.** Checked the submission against the original brief, all eight ranks and guide sections, the two scheduled messages, unchanged PDF metadata and headings, the guide link and the exact prompt. All 48 existing tests passed under Python 3.13.12. Final PDF pagination and Gabriel's personal review of these revisions remain pending.

## 19. Part 2 — Audit revisions and interview preparation (12:04–12:15)

**Action.** Gabriel approved every Part 2 recommendation in the read-only case-study audit, asked for a fresh session, and requested a Python cleanup and an interview guide understandable from scratch. Recorded the audit and implementation prompts verbatim in their appropriate logs.

**Recovery fixes.** Restricted automatic closure to narrowly affirmative resolution sentences, recalculated the earliest closure when a late reply or verified edit supplies earlier evidence, preserved review flags for overlapping events and added outstanding board reviews for partial exports, and validated supported channels, canonical display times and consistent status/timestamp pairs. Six new recovery tests and related assertions covered the identified faults and boundaries. All 54 tests passed for this increment (`6da3fa4`). The first and repeated fixture audits both contained four outstanding reviews.

**Handover and readability.** Kept the documented CLI entry point and moved pure record rules, independent polling health and handover generation into `src/records.py`, `src/health.py` and `src/handover.py`. The handover now starts with the active Porto leak, safety and access checks, then essential services and appointments. It identifies sources and deadlines, calculates the Chiado guest's 07:45 expected arrival from the report, links the two pairs of related IDs, and states the 07:30 UTC cutoff and need to check Slack for actions already due. A custom export accepts its actual `--cutoff`, or displays the unknown cutoff. Added two handover tests and updated dashboard tests, bundled source links, repeat review count and snapshot. Consolidated README verification, updated the acceptance checklist and added the [plain-language interview preparation guide](<Part 2 - Lighthouse Catch-Up/interview-guide.md>) covering all requirements, terminology, code responsibilities, a traced real incident, questions and a practice change.

**Verification.** All 56 standard-library tests passed under Python 3.14.3 in a temporary isolated archive of the existing commit plus this scoped revision, excluding an independently ongoing fixture-integration task. Rebuilt both dashboard artifacts, checked JavaScript syntax, verified 55 checklist test references, and compared the original build-pack copies without differences. CLI recovery produced 49 dispositions, 20 incidents and seven status changes. On repeat, all 49 were skipped with zero status changes and the board and handover matched byte for byte. Health checks yielded healthy at 01:00:03 and failed at 01:02:02 and 07:30:05. The browser smoke attempt under the sandbox could not launch Edge; the dashboard outputs and trace links were verified by the automated suite. Gabriel's personal review, live code demonstration and live Lighthouse staging and rollback testing remain pending. A separate session is integrating an additional fixture suite and will refresh the dashboard and verification documentation for its changes.

## Part 1 — Approved submission PDF (12:19–12:23)

**Action.** Gabriel personally reviewed the Part 1 response, exported it from Markdown Preview and confirmed that it fits on two pages. He approved it for submission and requested that the PDF be kept in the repository.

**Verification.** Copied the approved export to [case-study-part-1.pdf](<Part 1 - Run the Morning/case-study-part-1.pdf>) alongside Gabriel's approved Markdown source. `cmp` confirmed that the copy is byte-for-byte identical to the supplied export, and `pdfinfo` confirmed two A4 pages. Updated the Part 1 and root README status and submission links. All 56 tests passed from an isolated archive of the committed Python code while a separate session continued Part 2 work.

## 20. Part 2 — Integrate the Better Stays fixture contract (12:08–12:24)

**Action.** Gabriel supplied an additional independent 80-case fixture pack and requested parameterized offline pytest integration, with P0 before P1, exact output checks, genuine sequential recovery, invalid-input safety and investigation of failures. Recorded the exact prompt in the Part 2 log. The original source documents, fixture data and the supplied contract remain intact.

**Implementation.** Added the fixture index-driven test module, a test-only pytest dependency, separate local-policy expected results, and documentation and checklist links. Each replay launches the real CLI against materialized temporary inputs, with an audit hook blocking network calls. It checks full incident and metadata values, raw Slack identities, audit disposition and counts, status transitions, city handover sections, warnings, error diagnostics and source hashes. Dependent cases consume the actual previous board and compare repeat-run board and handover bytes. Invalid cases exercise both an absent output and a prior valid three-file output. Monitoring passes the fixture's frozen clock and 240-second threshold.

**Findings and fixes.** The checker passed all 80 inputs and the golden case passed. The initial wider fixture run passed 51 and failed 29 (15 replay and 14 monitor cases). Fixed distinct exact-duplicate dispositions, ambiguous newly introduced identities, duplicate user IDs, root/reply collisions and impossible thread chronology, missing attribution and possible-reopen diagnostics, and configurable monitoring thresholds with simultaneous reason codes and log warnings. Retained existing-board conflict auditing, version-aware edits, original order, empty text/author fallback and isolated malformed-parent skips through explicitly documented local expectations. The older synthetic fixture's ambiguous new reply now fails closed in both input orders; its successful tests run against a reviewed temporary copy, with the original fixture and independent expected data preserved.

**Verification.** Under Python 3.13.12 and pytest 9.1.1, the golden case passed, P0 passed 52/52, P1 passed 28/28 and the full suite passed 137/137 (344 passing subtests), including the refreshed dashboard snapshot and source-guide checks. The full suite passed again in a separate clean source copy with no pre-existing output. Standard-library discovery passed 57/57. The original build-pack copy matched the extracted sources, both original recovery output comparisons were byte-identical, and the dashboard guide's JavaScript syntax and Git whitespace checks passed. The earlier audit session independently verified commit `049e9bb` in a fresh archive with 56 tests, four retained reviews and the expected 0/1/1 health results; its elevated isolated headless Edge check rendered the outstanding reviews, 07:45 arrival, first actions and beginner interview-preparation link. That browser check predates these fixture changes. Local staging import, real Slack integration, cutover and rollback drills, natural-language review, runtime resource failures and live alert delivery remain production verification items.

**Commits.** Retained the supplied fixture pack separately as `8888dde`. The next commit contains the parameterized integration, recovery/monitoring safety changes, refreshed source guide, and documented policies and risks.

## 21. Prepare the public submission (12:30–12:35)

**Action.** Gabriel requested the final publication cleanup before the three-hour cutoff, with `main` as the reviewer-facing submission and a separate branch for later experiments. Recorded the publication requests in the shared prompt log. Retained all deliverables, original fictional fixture copies, independent test fixtures, prompts, interview guides, dashboard sources and work history. Removed two empty `.gitkeep` placeholders from populated directories. Clarified the root and section READMEs, reviewer navigation, quick-start commands and branch roles.

**Publication check.** Reviewed the tracked paths and reachable Git-history blobs for credential patterns, personal information and local paths. No credential-pattern matches were found. The history includes Gabriel's Git author attribution and one local PDF path in a verbatim exercise prompt. The original recruitment PDF, download archive, private working notes, machine configuration, caches and generated outputs remain ignored. The PDF metadata and two-page size were checked separately.

**Verification.** The full test suite passed again (137 tests, 344 subtests) under Python 3.13.12 and pytest 9.1.1. The fixture consistency checker verified all 80 cases. The original build-pack copies matched the extracted inputs, JavaScript syntax checks passed, and `git diff --check` passed. No Python implementation or fixture content was modified during this publication increment.
