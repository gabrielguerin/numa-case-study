# Part 2 — Lighthouse recovery acceptance checklist

Review the five functional requirements from section 2 of the original case-study brief, using the supplied [build pack](<Part 2 - Lighthouse Catch-Up/data/README.md>), [Marco's notes](<Part 2 - Lighthouse Catch-Up/data/lighthouse/NOTES.md>) and [technical README](<Part 2 - Lighthouse Catch-Up/README.md>). The first three requirements have priority.

Each automated check links directly to the relevant test function. Manual checks cover documentation, browser interaction and deployment decisions. Leave boxes unchecked until you personally verify the result. The full pytest suite contains **137 test cases**, including 80 supplied replay and monitor fixtures.

## Run the verification

Install the test dependency before running offline (see the Part 2 README). From the repository root, use a temporary output directory to keep the ordinary generated artifacts and fixture files available.

```bash
cd "Part 2 - Lighthouse Catch-Up"
python3 --version
python3 tests/better_stays_test_fixtures/verify_pack.py
python3 -m pytest -q tests/test_better_stays.py -k 01_real_pack
python3 -m pytest -q tests/test_better_stays.py -k P0
python3 -m pytest -q tests/test_better_stays.py -k P1
python3 -m pytest -q
review_dir=$(mktemp -d)
printf 'Review output: %s\n' "$review_dir"
python3 src/lighthouse.py recover --output-dir "$review_dir/first"
python3 src/lighthouse.py recover --board "$review_dir/first/board.json" --output-dir "$review_dir/repeat"
cmp "$review_dir/first/board.json" "$review_dir/repeat/board.json"
cmp "$review_dir/first/handover.md" "$review_dir/repeat/handover.md"
python3 src/lighthouse.py check --as-of 2026-12-07T01:00:03Z
python3 src/lighthouse.py check --as-of 2026-12-07T01:02:02Z
python3 src/lighthouse.py check --as-of 2026-12-07T07:30:05Z
```

Expect 137 passing tests, recovery and both comparisons returning exit `0`, and health results returning `0`, `1`, `1` respectively. The two unhealthy health checks are intentional detections of the scenario outage. Use `echo $?` immediately after any command to inspect its exit code. Examine the generated board, audit and handover in `"$review_dir/first"`.

## Additional fixture pack

| Check | Acceptance criterion | Automated test evidence |
| --- | --- | --- |
| [ ] | All 66 replay cases check complete board contents and exact event dispositions, including true sequential runs, input preservation and prior-output safety. | [Parameterized replay][test_fixture_replay] |
| [ ] | All 14 monitor cases use frozen times, including the inclusive 240-second boundary, auth failure, recovery, partial polls and warnings. | [Parameterized monitor][test_fixture_monitor] |
| [ ] | Ambiguous new identities fail closed; source fixtures are retained for independent review. | [Synthetic conflict][test_ambiguous_new_parent_conflict_blocks_candidate] |

## 1. Corrected board (requirement 1)

| Check | Acceptance criterion | Automated test evidence |
| --- | --- | --- |
| [ ] | Recover the original 10 incidents into 20 records (10 open, 10 resolved), adding 10 roots and 24 replies with IDs `LH-0431` through `LH-0450`. | [Fixture accounting][test_fixture_recovery_reconciles_every_export_event] |
| [ ] | Preserve each source event's channel, precise Slack timestamp, text, author, UTC display time and thread parent, including replies to incidents from before the outage. Preserve board metadata and recognized edit metadata. | [Source-to-board mapping][test_fixture_audit_maps_every_event_to_its_source_and_board] |
| [ ] | Assign IDs in global timestamp order across channels, using a stable tie break. Accept the same timestamp in another channel, with an author ID fallback when necessary. | [Ordering and identity][test_global_order_and_channel_specific_identity] |
| [ ] | Handle noise and valid events properly: ignore joins, leaves and Standup reminders; keep genuine Helpdesk alerts and file-share messages; audit unsupported types/subtypes. | [Fixture accounting][test_fixture_recovery_reconciles_every_export_event], [event filtering][test_noise_and_supported_event_types_are_audited] |
| [ ] | Retain Porto leak `LH-0446` as open, with four updates and its edit; keep related bot report `LH-0447` separate and retain updates to Lisbon oven `LH-0432`. | [Leak and related reports][test_fixture_retains_leak_updates_and_distinct_related_reports] |
| [ ] | Close an incident on definite resolution replies; do not close on a root's wording, negation, questions or future/conditional statements. Retain the earliest valid confirmation, including an earlier one introduced by a newer export. | [Resolution language][test_resolution_requires_a_definitive_statement], [resolution retraction][test_retracting_one_resolution_preserves_another_confirmation], [resolution audit][test_fixture_audit_maps_every_event_to_its_source_and_board], [earlier confirmation][test_late_earlier_confirmation_reconciles_resolution_time], [false closure][test_uncertain_resolution_leaves_open_incident_with_review] |
| [ ] | Orphan replies cannot invent a root, attach across channels or attach to another reply. Preserve the Seville invoice reply details for review. | [Fixture accounting][test_fixture_recovery_reconciles_every_export_event], [invalid parents][test_orphan_replies_cannot_attach_to_wrong_channel_or_another_reply] |

## 2. Repeatability and safety (requirement 2)

| Check | Acceptance criterion | Automated test evidence |
| --- | --- | --- |
| [ ] | Replay the already-corrected board with reordered input. All 49 export records are skipped (46 already present), no status changes, identical board. On disk, both board and handover are byte-identical. | [Idempotent recovery][test_repeated_recovery_is_identical], [file-level recovery and replay][test_file_recovery_preserves_inputs_and_rejects_input_overwrite] |
| [ ] | Replay a newer overlapping export with an older unseen root, older reply and duplicated reply. Stable existing IDs, new ID above the highest existing one, chronological updates, original and unknown board fields preserved, then zero changes on another run. | [Incremental export][test_new_export_adds_late_records_without_renumbering] |
| [ ] | A confirmed newer Slack edit updates the known root/reply in place. Older text cannot revert the correction; audit old and new text. Reassess a retracted resolution and preserve any remaining valid confirmation. | [Edit and stale replay][test_newer_edits_change_existing_event_and_stale_export_cannot_undo], [resolution retraction][test_retracting_one_resolution_preserves_another_confirmation] |
| [ ] | Reject duplicate numeric incident IDs, duplicate event identities, malformed board records, malformed Slack event identities, non-string message content and invalid edit metadata and invalid file inputs before writing a candidate. | [Duplicate identity][test_rejects_duplicate_board_identity], [invalid board][test_rejects_invalid_board_shape], [invalid events][test_rejects_invalid_event_timestamps_and_edits], [invalid files][test_invalid_file_inputs_fail_without_writing_candidate] |
| [ ] | Conflicting parent relationship leaves the known event unchanged and captures old versus proposed parent in the audit. | [Conflicting thread][test_conflicting_thread_is_audited] |
| [ ] | Recovery CLI returns `0` and writes the expected files. All original input files stay byte-identical. Attempting to write the board over its input returns `2`. | [File-level recovery and replay][test_file_recovery_preserves_inputs_and_rejects_input_overwrite], [handover file][test_normal_file_recovery_writes_handover] |
| [ ] | Atomic replacement failure leaves the prior file intact and cleans up the temporary file. Review outputs from a successful run as a matched set. | [Atomic replacement][test_atomic_output_replacement_failure_retains_previous_file]; final matching-file review is manual. |
| [ ] | Invalid board channels, display times or status/resolution date combinations block recovery before import. | [Board channel and time validation][test_rejects_invalid_board_channel_and_display_times], [Status field validation][test_rejects_inconsistent_board_resolution_fields] |

## 3. Complete audit (requirement 3)

| Check | Acceptance criterion | Automated test evidence |
| --- | --- | --- |
| [ ] | First audit accounts for all 49 export records: 10 added roots + 24 added updates + 15 skips (12 already present, one membership, one Standup, one orphan). Every source event has a disposition and reason. | [Fixture accounting][test_fixture_recovery_reconciles_every_export_event], [source-to-board mapping][test_fixture_audit_maps_every_event_to_its_source_and_board] |
| [ ] | Audit records exactly seven status transitions, including incident, triggering reply, before/after status and exact resolution time. Four review flags identify ambiguous resolution or related incidents, including on repeat or partial exports. | [Fixture accounting][test_fixture_recovery_reconciles_every_export_event], [source-to-board mapping][test_fixture_audit_maps_every_event_to_its_source_and_board], [partial export review][test_outstanding_review_survives_partial_export_and_clears_after_edit] |
| [ ] | Repeat audit contains 49 skips and no status changes. Synthetic tests account for newer edits, stale text, unsupported events and thread conflicts so the reviewer can act on them. | [Idempotency][test_repeated_recovery_is_identical], [edit audit][test_newer_edits_change_existing_event_and_stale_export_cannot_undo], [event filtering][test_noise_and_supported_event_types_are_audited], [thread conflict][test_conflicting_thread_is_audited] |

## 4. 08:00 handover (requirement 4)

| Check | Acceptance criterion | Automated test evidence |
| --- | --- | --- |
| [ ] | Include only open incidents (Lisbon 6, Porto 3, Seville 1), with readable source context. Put urgent actions, deadline and contacts before city sections, with reciprocal related IDs and missing-update notes. | [Fixture handover][test_fixture_handover_contains_open_incidents_and_action_context], [priority actions][test_priority_actions_precede_city_groups_and_link_related_reports] |
| [ ] | Preserve the Porto 2.14/3.14 calls before 09:00 and plumber visit, Lisbon cleaning at 08:00, Lisbon technician change to 14:00 and Seville request after 10:00. | [Fixture handover][test_fixture_handover_contains_open_incidents_and_action_context] |
| [ ] | Show a maximum of two latest updates in chronological order, with their authors and timestamps, including multiline report text rendered on one bullet. | [Latest update context][test_handover_uses_two_latest_updates_in_chronological_order] |
| [ ] | All-resolved board gives a clear empty handover. Written handover matches the recovered board. | [Empty handover][test_no_open_incidents_has_explicit_empty_summary], [handover file][test_normal_file_recovery_writes_handover] |
| [ ] | Read the Markdown as a shift lead and confirm it is concise, actionable and clear that subsequent Slack messages beyond 07:30 still need review. Custom cutoff is explicit or marked unknown. | Manual review of `handover.md`; [fixture handover][test_fixture_handover_contains_open_incidents_and_action_context] covers its factual content, [cutoff validation][test_custom_cutoff_is_explicit_and_cannot_precede_export]. |

## 5. Failure detection (requirement 5)

| Check | Acceptance criterion | Automated test evidence |
| --- | --- | --- |
| [ ] | At 01:00:03 UTC, healthy with last successful poll at 01:00:02. At 01:02:02 detect `invalid_auth` immediately and preserve that first failure at 07:30:05 despite HTTP uptime. CLI emits JSON and exits `0` for healthy, `1` for failure. | [Actual outage][test_fixture_alerts_at_first_error_and_ignores_http_uptime], [CLI health status][test_command_exit_code_and_alert_output] |
| [ ] | A quiet poll with `new=0` is healthy until exactly five minutes since success, then `stale_poll`. A page-load-only log gives `no_successful_poll`. | [Stale boundary][test_zero_message_poll_is_healthy_until_stale_threshold], [page-only health][test_http_success_without_a_poll_is_unhealthy] |
| [ ] | Partial polls, missing channel counts, and explicit `poll failed` or `poll skipped` events alert immediately. A subsequent full poll clears earlier errors. | [Partial poll and error variants][test_partial_poll_and_other_poll_errors_alert_immediately], [full poll recovery][test_full_success_clears_error_but_partial_poll_does_not] |
| [ ] | The scenario cutoff ignores future recovery entries and normalizes explicit time-zone offsets; missing log or time zone is an execution error, exit `2`. | [Scenario cutoff][test_health_cutoff_ignores_future_recovery_and_normalizes_time_zone], [invalid CLI input][test_command_rejects_missing_log_and_invalid_times] |

## Synthetic database regression coverage

Run the [synthetic verification guide](<Part 2 - Lighthouse Catch-Up/tests/fixtures/synthetic/README.md>) to exercise additional representative data and known defects.

| Check | Acceptance criterion | Automated test evidence |
| --- | --- | --- |
| [ ] | Reject the ambiguous new reply in the original 32-row synthetic export, then account for all 31 reviewed rows, compare the complete expected board and check each review flag and status transition. | [Synthetic event manifest][test_every_synthetic_event_and_candidate_record] |
| [ ] | Negative contractions leave incidents open and positive confirmations close them; the handover includes six open incidents. A repeat is byte-identical. | [Resolution regression][test_contracted_negation_and_positive_resolution], [handover and repeat][test_synthetic_handover_and_repeat_run] |
| [ ] | Recover a previously orphaned reply from a newer export, preserve existing IDs and replay without further changes. | [Later parent][test_newer_export_recovers_previously_orphaned_reply] |
| [ ] | Skip and audit malformed explicit parents while recovering valid records, and safely handle empty exports with either an existing or empty board. | [Malformed parent][test_invalid_thread_parent_is_audited_without_inventing_incidents], [empty export][test_empty_export_with_existing_or_empty_board] |
| [ ] | Verify all nine synthetic poller checkpoints and expected CLI exit codes. | [Health checkpoints][test_every_synthetic_health_checkpoint] |

## Empty-input regression coverage

| Check | Acceptance criterion | Automated test evidence |
| --- | --- | --- |
| [ ] | Missing, null, empty or whitespace-only user fields preserve the message with an attribution fallback. | [Empty author][test_empty_user_falls_back_without_losing_message], [author fallback][test_empty_user_uses_available_bot_username_or_directory_id] |
| [ ] | Empty or missing text is retained and audited, visible in the handover, and cannot confirm resolution or overwrite known content without a newer edit. | [Empty text][test_empty_text_root_reply_and_orphan_are_audited], [edit safety][test_empty_text_cannot_overwrite_known_message_without_newer_edit], [existing board][test_existing_board_with_empty_display_fields_preserves_records] |
| [ ] | Roots without replies are valid. Invalid supplied parents are skipped for review, other messages are recovered and both dashboard generators succeed. | [Thread handling][test_empty_thread_is_valid_when_parent_is_absent_or_self], [dashboard build][test_dashboard_build_accepts_empty_messages_users_and_threads] |

## 6. Optional visual dashboard

The dashboard is an offline, read-only view of the results. Use the [dashboard README instructions](<Part 2 - Lighthouse Catch-Up/README.md#optional-visual-dashboard>) to refresh the bundled snapshot if the Python output changes.

| Check | Acceptance criterion | Verification |
| --- | --- | --- |
| [ ] | The bundled snapshot matches the actual original/recovered boards, audit, handover, repeat verification and health JSON. | [Snapshot content][test_snapshot_matches_recovered_board_audit_and_handover], [snapshot verification results][test_snapshot_matches_repeat_and_health_results] |
| [ ] | Open [dashboard/index.html](<Part 2 - Lighthouse Catch-Up/dashboard/index.html>) offline; toggle 10 original/20 recovered, search for `LH-0446`, filter open incidents by city, expand a thread, filter audit records and review handover and health views. Keyboard navigation, mobile widths and empty results remain usable. | Browser review; snapshot content is checked by the [dashboard tests](<Part 2 - Lighthouse Catch-Up/tests/test_dashboard.py>). See the [work log](work-log.md) for the recorded offline browser verification. |
| [ ] | Expand the source trace for each dashboard section, compare the code excerpts with Python source, and jump to a highlighted source line. Follow an audit event link to the matching channel and Slack timestamp, and a board record link to its ID. | [Code and source trace][test_interview_trace_matches_local_source_and_fenced_code], [Exact event and board locations][test_trace_locations_identify_each_audit_event_and_board_record] |

## 7. Brief compliance, README and final review

These checks require inspecting the deliverables, even when individual implementation details are covered by tests.

- [ ] Run the [interview testing guide](<Part 2 - Lighthouse Catch-Up/dashboard/interview-guide.md>) and the complete 137-case suite from a clean checkout with Python 3.10+ and pytest installed beforehand, without credentials or network access. Review [recovery CLI][test_file_recovery_preserves_inputs_and_rejects_input_overwrite] and [health CLI][test_command_exit_code_and_alert_output] tests.
- [ ] Confirm fixture copies match the original build pack (`diff -qr ../sources/better-stays-build-pack data` from Part 2, if the original pack is available locally). Verify the Git history contains the fictional fixtures, code, tests, README and prompt logs and excludes private material and ordinary generated output. The [file-preservation test][test_file_recovery_preserves_inputs_and_rejects_input_overwrite] covers inputs during recovery.
- [ ] Review the README decisions and deviations from Marco's notes, including conservative resolution, source identities, edit handling, preservation of old resolved records, UTC precision, local snapshot limitations and why the real import remains a staging activity.
- [ ] Confirm the README explains ownership and backup, independent monitoring, on-call routing, escalation and the difference between HTTP uptime and successful Slack polling. Review the [health tests](<Part 2 - Lighthouse Catch-Up/tests/test_health.py>) for failure detection.
- [ ] Review the operational runbook for backups, stopping the poller, candidate review, replacement import, restart, the export-to-restart gap, post-import verification and rollback while preserving post-backup events.
- [ ] Review the documented pre-production work on staging compatibility, credentials, durable cursors/replay, alert routing, backup/restore drills, retention and concurrent imports.
- [ ] Review [lighthouse.py](<Part 2 - Lighthouse Catch-Up/src/lighthouse.py>) and linked test functions. Explain how a root, reply, duplicate, edit and failed poll flow through the code. Practice a reversible live change with at least two relevant automated use cases and rerun the full suite.
- [ ] Ensure the AI-use note and [work log](work-log.md) record Gabriel's actual verification and the use of AI. Review `git status --short`, `git diff --check` and `git log --oneline` before publishing the repository.

## 8. Staging acceptance gates (future production work)

These are manual checks requiring an actual Lighthouse instance and Slack integration. The exercise only requires the local candidate, reports and a failure-check stub.

- [ ] Verify Lighthouse accepts the candidate import fields, preserves roots/replies/IDs, rejects or handles malformed imports as documented, and assigns the next ID correctly.
- [ ] Reconcile the cutoff-to-restart window and validate real ingestion from all three channels, including Helpdesk alerts and thread replies, with no gaps or duplicate records.
- [ ] Exercise credential rotation/failure, checker alert delivery, acknowledgement/escalation and subsequent successful polling. Validate durable cursors and replay.
- [ ] Practice backup restoration, reconciliation of events since the backup, actual board export comparisons and day-team handover acceptance.

## Review record

| Field | Record |
| --- | --- |
| Reviewer and date | |
| Git commit, Python version / OS | |
| Test suite, recovery / repeat / health results | |
| Optional dashboard review | |
| Remaining issues / deferred staging checks | |
| Final decision | Ready / needs revisions |

<!-- Test links reference the function definitions in the committed test modules. -->
[test_snapshot_matches_recovered_board_audit_and_handover]: <Part 2 - Lighthouse Catch-Up/tests/test_dashboard.py#L31>
[test_snapshot_matches_repeat_and_health_results]: <Part 2 - Lighthouse Catch-Up/tests/test_dashboard.py#L38>
[test_interview_trace_matches_local_source_and_fenced_code]: <Part 2 - Lighthouse Catch-Up/tests/test_dashboard.py#L51>
[test_trace_locations_identify_each_audit_event_and_board_record]: <Part 2 - Lighthouse Catch-Up/tests/test_dashboard.py#L90>
[test_empty_user_falls_back_without_losing_message]: <Part 2 - Lighthouse Catch-Up/tests/test_empty_inputs.py#L50>
[test_empty_user_uses_available_bot_username_or_directory_id]: <Part 2 - Lighthouse Catch-Up/tests/test_empty_inputs.py#L68>
[test_empty_text_root_reply_and_orphan_are_audited]: <Part 2 - Lighthouse Catch-Up/tests/test_empty_inputs.py#L85>
[test_empty_text_cannot_overwrite_known_message_without_newer_edit]: <Part 2 - Lighthouse Catch-Up/tests/test_empty_inputs.py#L114>
[test_empty_thread_is_valid_when_parent_is_absent_or_self]: <Part 2 - Lighthouse Catch-Up/tests/test_empty_inputs.py#L134>
[test_existing_board_with_empty_display_fields_preserves_records]: <Part 2 - Lighthouse Catch-Up/tests/test_empty_inputs.py#L156>
[test_dashboard_build_accepts_empty_messages_users_and_threads]: <Part 2 - Lighthouse Catch-Up/tests/test_empty_inputs.py#L175>
[test_fixture_handover_contains_open_incidents_and_action_context]: <Part 2 - Lighthouse Catch-Up/tests/test_handover.py#L17>
[test_no_open_incidents_has_explicit_empty_summary]: <Part 2 - Lighthouse Catch-Up/tests/test_handover.py#L72>
[test_normal_file_recovery_writes_handover]: <Part 2 - Lighthouse Catch-Up/tests/test_handover.py#L78>
[test_handover_uses_two_latest_updates_in_chronological_order]: <Part 2 - Lighthouse Catch-Up/tests/test_handover.py#L90>
[test_fixture_alerts_at_first_error_and_ignores_http_uptime]: <Part 2 - Lighthouse Catch-Up/tests/test_health.py#L18>
[test_zero_message_poll_is_healthy_until_stale_threshold]: <Part 2 - Lighthouse Catch-Up/tests/test_health.py#L35>
[test_full_success_clears_error_but_partial_poll_does_not]: <Part 2 - Lighthouse Catch-Up/tests/test_health.py#L44>
[test_http_success_without_a_poll_is_unhealthy]: <Part 2 - Lighthouse Catch-Up/tests/test_health.py#L55>
[test_partial_poll_and_other_poll_errors_alert_immediately]: <Part 2 - Lighthouse Catch-Up/tests/test_health.py#L62>
[test_health_cutoff_ignores_future_recovery_and_normalizes_time_zone]: <Part 2 - Lighthouse Catch-Up/tests/test_health.py#L77>
[test_command_exit_code_and_alert_output]: <Part 2 - Lighthouse Catch-Up/tests/test_health.py#L90>
[test_command_rejects_missing_log_and_invalid_times]: <Part 2 - Lighthouse Catch-Up/tests/test_health.py#L101>
[test_fixture_recovery_reconciles_every_export_event]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L40>
[test_fixture_retains_leak_updates_and_distinct_related_reports]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L68>
[test_fixture_audit_maps_every_event_to_its_source_and_board]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L87>
[test_resolution_requires_a_definitive_statement]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L160>
[test_repeated_recovery_is_identical]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L204>
[test_global_order_and_channel_specific_identity]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L235>
[test_new_export_adds_late_records_without_renumbering]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L255>
[test_noise_and_supported_event_types_are_audited]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L311>
[test_orphan_replies_cannot_attach_to_wrong_channel_or_another_reply]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L333>
[test_newer_edits_change_existing_event_and_stale_export_cannot_undo]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L347>
[test_rejects_duplicate_board_identity]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L377>
[test_retracting_one_resolution_preserves_another_confirmation]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L399>
[test_rejects_invalid_board_shape]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L419>
[test_rejects_invalid_event_timestamps_and_edits]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L452>
[test_conflicting_thread_is_audited]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L467>
[test_file_recovery_preserves_inputs_and_rejects_input_overwrite]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L484>
[test_invalid_file_inputs_fail_without_writing_candidate]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L511>
[test_atomic_output_replacement_failure_retains_previous_file]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L536>
[test_every_synthetic_event_and_candidate_record]: <Part 2 - Lighthouse Catch-Up/tests/test_synthetic.py#L49>
[test_synthetic_handover_and_repeat_run]: <Part 2 - Lighthouse Catch-Up/tests/test_synthetic.py#L119>
[test_newer_export_recovers_previously_orphaned_reply]: <Part 2 - Lighthouse Catch-Up/tests/test_synthetic.py#L146>
[test_every_synthetic_health_checkpoint]: <Part 2 - Lighthouse Catch-Up/tests/test_synthetic.py#L173>
[test_contracted_negation_and_positive_resolution]: <Part 2 - Lighthouse Catch-Up/tests/test_synthetic.py#L184>
[test_invalid_thread_parent_is_audited_without_inventing_incidents]: <Part 2 - Lighthouse Catch-Up/tests/test_synthetic.py#L195>
[test_empty_export_with_existing_or_empty_board]: <Part 2 - Lighthouse Catch-Up/tests/test_synthetic.py#L225>

[test_priority_actions_precede_city_groups_and_link_related_reports]: <Part 2 - Lighthouse Catch-Up/tests/test_handover.py#L40>
[test_custom_cutoff_is_explicit_and_cannot_precede_export]: <Part 2 - Lighthouse Catch-Up/tests/test_handover.py#L58>
[test_uncertain_resolution_leaves_open_incident_with_review]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L189>
[test_outstanding_review_survives_partial_export_and_clears_after_edit]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L215>
[test_late_earlier_confirmation_reconciles_resolution_time]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L282>
[test_rejects_inconsistent_board_resolution_fields]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L442>
[test_rejects_invalid_board_channel_and_display_times]: <Part 2 - Lighthouse Catch-Up/tests/test_recovery.py#L428>

[test_fixture_replay]: <Part 2 - Lighthouse Catch-Up/tests/test_better_stays.py#L248>

[test_fixture_monitor]: <Part 2 - Lighthouse Catch-Up/tests/test_better_stays.py#L286>

[test_ambiguous_new_parent_conflict_blocks_candidate]: <Part 2 - Lighthouse Catch-Up/tests/test_synthetic.py#L102>
