// Build the offline source viewer and interview guide from the actual local files.
// Function-name and excerpt markers keep line references accurate when comments move.
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';

const read = (file) => readFileSync(new URL(`../${file}`, import.meta.url), 'utf8');
const write = (file, text) => writeFileSync(new URL(file, import.meta.url), text);
const PYTHON = 'src/lighthouse.py';
const RECORDS_PY = 'src/records.py';
const HANDOVER_PY = 'src/handover.py';
const HEALTH_PY = 'src/health.py';
const RECOVERY = 'tests/test_recovery.py';
const HANDOVER = 'tests/test_handover.py';
const HEALTH = 'tests/test_health.py';
const DASHBOARD = 'tests/test_dashboard.py';
const SYNTHETIC = 'tests/test_synthetic.py';
const EMPTY = 'tests/test_empty_inputs.py';
const FIXTURE = 'tests/test_better_stays.py';
const BOARD = 'data/lighthouse/board.json';
const RECOVERED = 'output/board.json';
const AUDIT = 'output/audit.json';
const REPEAT = 'output/rerun/audit.json';
const LOG = 'data/lighthouse/lighthouse.log';
const CHANNELS = ['incidents-lisbon', 'incidents-porto', 'incidents-seville'];
const SLACK = CHANNELS.map((channel) => `data/slack_export/${channel}.json`);
const testPaths = readdirSync(new URL('../tests/', import.meta.url))
  .filter((name) => /^test_.*\.py$/.test(name)).sort().map((name) => `tests/${name}`);
const sourcePaths = [
  PYTHON, RECORDS_PY, HANDOVER_PY, HEALTH_PY, ...testPaths,
  BOARD, ...SLACK, 'data/slack_export/users.json', LOG, 'data/lighthouse/NOTES.md',
  RECOVERED, AUDIT, 'output/handover.md', REPEAT, 'output/rerun/board.json',
  'output/rerun/handover.md', 'output/health.json', 'dashboard/refresh_snapshot.mjs',
];
const sources = Object.fromEntries(sourcePaths.map((file) => [file, read(file)]));
const lines = (file) => sources[file].split(/\r?\n/);

// Find a definition and its indented body. Optional markers select a shorter exact excerpt.
function code(file, name, title, first, last) {
  const all = lines(file);
  const definition = all.findIndex((line) => line.trimStart().startsWith(`def ${name}(`));
  if (definition < 0) throw new Error(`Function ${name} not found in ${file}`);
  const indentation = all[definition].length - all[definition].trimStart().length;
  let end = definition + 1;
  while (end < all.length && (!all[end].trim() || all[end].length - all[end].trimStart().length > indentation)) end++;
  while (end > definition + 1 && !all[end - 1].trim()) end--;
  let start = definition;
  if (first) {
    start = all.findIndex((line, index) => index >= definition && index < end && line.includes(first));
    if (start < 0) throw new Error(`Missing first marker in ${file}:${name}: ${first}`);
  }
  if (last) {
    const lastIndex = all.findIndex((line, index) => index >= start && index < end && line.includes(last));
    if (lastIndex < 0) throw new Error(`Missing end marker in ${file}:${name}: ${last}`);
    end = lastIndex + 1;
  }
  return { file, start: start + 1, end, title, definition: definition + 1 };
}
// Source modules follow the CLI's actual responsibilities; definitions supply exact lines.
const fn = (name, title, first, last) => {
  const path = [PYTHON, RECORDS_PY, HANDOVER_PY, HEALTH_PY].find((path) =>
    lines(path).some((line) => line.startsWith(`def ${name}(`)));
  return code(path, name, title, first, last);
};
const test = (file, name, title) => code(file, name, title);
const file = (path, purpose) => ({ path, purpose });
const slackFiles = SLACK.map((path) => file(path, 'Source incident-channel messages, roots and thread replies.'));
const inputs = [file(BOARD, 'Original Lighthouse board with 10 incident records.'), ...slackFiles,
  file('data/slack_export/users.json', 'User and bot ID-to-name lookup.')];

const sections = {
  overview: {
    title: 'Overview and static snapshot',
    purpose: 'The cards summarize the original and recovered boards, recovery audit, repeat run and health result. The browser only reads a captured snapshot of these files.',
    files: [file(BOARD, 'Original incident count and open records.'), file(RECOVERED, 'Recovered incident and status counts.'),
      file(AUDIT, 'Disposition totals for the 49 exported records.'), file(REPEAT, 'Repeat-run counts and status transitions.'),
      file('output/health.json', 'Captured check result at 07:30:05 UTC.'), file('dashboard/refresh_snapshot.mjs', 'Optional local snapshot generator; the UI reads its output.')],
    snippets: [fn('recover_files', 'Read inputs, recover, and write all three result files'),
      test(DASHBOARD, 'test_snapshot_matches_recovered_board_audit_and_handover', 'Confirm the browser snapshot matches Python output')],
    tests: [test(DASHBOARD, 'test_snapshot_matches_repeat_and_health_results', 'Check the repeat and health snapshot'),
      test(EMPTY, 'test_dashboard_build_accepts_empty_messages_users_and_threads', 'Build the dashboard with incomplete export records')],
  },
  board: {
    title: 'Original and recovered incident boards',
    purpose: 'Load the original board and all three city exports. Reconcile roots and replies by exact channel/timestamp, preserve existing IDs, create new incident IDs in chronological order and update resolution from actual thread replies.',
    files: [...inputs, file(RECOVERED, 'Corrected import candidate displayed in the recovered listing.')],
    snippets: [fn('load_slack', 'Load the city files and author lookup'), fn('event_key', 'Identify a Slack event precisely'),
      fn('recover', 'Create incident roots and preserve existing IDs', undefined, 'audit_event.update(action="add_incident"'),
      fn('recover', 'Attach a reply to its root or audit the orphan', 'parent_record = index.get', 'refresh_status(incident, audit_event, status_changes)'),
      fn('confirms_resolution', 'Reject ambiguous resolution statements'),
      fn('board_index', 'Validate candidate before import')],
    tests: [test(RECOVERY, 'test_fixture_recovery_reconciles_every_export_event', 'Verify fixture counts and source identities'),
      test(RECOVERY, 'test_global_order_and_channel_specific_identity', 'Verify global ordering and channel-specific timestamps'),
      test(RECOVERY, 'test_resolution_requires_a_definitive_statement', 'Verify conservative resolution'),
      test(RECOVERY, 'test_new_export_adds_late_records_without_renumbering', 'Verify late events keep stable IDs'),
      test(RECOVERY, 'test_rejects_invalid_board_channel_and_display_times', 'Reject invalid channels and display times'),
      test(RECOVERY, 'test_rejects_inconsistent_board_resolution_fields', 'Reject inconsistent closure fields'),
      test(SYNTHETIC, 'test_every_synthetic_event_and_candidate_record', 'Verify a separate synthetic dataset against its expected board and audit'),
      test(EMPTY, 'test_empty_user_falls_back_without_losing_message', 'Verify blank author fallback'),
      test(EMPTY, 'test_empty_thread_is_valid_when_parent_is_absent_or_self', 'Verify empty threads and audited invalid parents'),
      test(FIXTURE, 'test_fixture_replay', 'Verify all parameterized replay contracts')],
  },
  audit: {
    title: 'Recovery audit',
    purpose: 'A single audit record is created for each Slack export event. Every added incident, update, skip, edit and review flag is traceable to its city and exact timestamp. The status log records before and after states separately. Outstanding board review flags survive overlapping or partial exports.',
    files: [...inputs, file(AUDIT, 'Per-event dispositions, reasons, status transitions and review notes.'),
      file(RECOVERED, 'Candidate incident IDs referenced by the audit.')],
    snippets: [fn('recover', 'Start a record for each event and record ignored noise', 'audit_event = {', 'continue'),
      fn('recover', 'Preserve the orphan parent and source text', 'if parent_record is None', 'continue'),
      fn('recover', 'Count the recorded dispositions and return the audit', 'audit = {', 'return corrected, audit'),
      fn('refresh_status', 'Record an actual status transition with both states', 'current = (', '})'),
      fn('review_flags', 'Identify ambiguous resolution and related-report review flags'),
      fn('recover', 'Keep outstanding board review flags across exports', 'outstanding_reviews = []', 'audit = {')],
    tests: [test(RECOVERY, 'test_fixture_audit_maps_every_event_to_its_source_and_board', 'Trace every audit event back to Slack and the candidate board'),
      test(RECOVERY, 'test_fixture_retains_leak_updates_and_distinct_related_reports', 'Verify ambiguous and related reports'),
      test(RECOVERY, 'test_outstanding_review_survives_partial_export_and_clears_after_edit', 'Verify outstanding reviews on partial replay and edits'),
      test(RECOVERY, 'test_noise_and_supported_event_types_are_audited', 'Verify ignored and supported events'),
      test(SYNTHETIC, 'test_every_synthetic_event_and_candidate_record', 'Verify all independent synthetic audit dispositions'),
      test(EMPTY, 'test_empty_text_root_reply_and_orphan_are_audited', 'Check empty text, review flags and safe replay'),
      test(SYNTHETIC, 'test_invalid_thread_parent_is_audited_without_inventing_incidents', 'Skip malformed parents and complete recovery')],
  },
  repeat: {
    title: 'Repeat-run and edit verification',
    purpose: 'A second invocation takes the corrected board as input. Exact event identities prevent duplicate incidents and updates; only newer edit metadata permits replacement. The captured rerun contains 49 skips, no status changes and the same four outstanding review flags. Its board and handover match byte for byte.',
    files: [file(RECOVERED, 'Input candidate for the second recovery.'), ...slackFiles, file(REPEAT, 'Second-run audit.'),
      file('output/rerun/board.json', 'Candidate board from the second run.'), file('output/rerun/handover.md', 'Handover from the second run.')],
    snippets: [fn('reconcile_existing', 'Skip an existing record unless a confirmed newer edit is available', 'previous_edit = record.get', 'return'),
      test(RECOVERY, 'test_repeated_recovery_is_identical', 'Assert replay does not change the board')],
    tests: [test(RECOVERY, 'test_newer_edits_change_existing_event_and_stale_export_cannot_undo', 'Verify edit handling and stale replay'),
      test(RECOVERY, 'test_file_recovery_preserves_inputs_and_rejects_input_overwrite', 'Verify input protection'),
      test(SYNTHETIC, 'test_newer_export_recovers_previously_orphaned_reply', 'Verify a newer export recovers a previously orphaned reply'),
      test(DASHBOARD, 'test_snapshot_matches_repeat_and_health_results', 'Verify captured repeat results')],
  },
  handover: {
    title: 'Day-team incident handover',
    purpose: 'The generator receives the corrected board and export cutoff, puts source-backed risks and deadlines first, then groups open incidents by city and retains recent updates with attribution. Both IDs remain visible for related reports.',
    files: [file(RECOVERED, 'Source of incident status and thread history.'), file('output/handover.md', 'Exact Markdown report rendered in the dashboard.')],
    snippets: [fn('build_handover', 'Generate the prioritized open-incident handover'),
      fn('action_item', 'Find priority cues, current deadlines and source contacts'),
      fn('related_reports', 'Suggest linked IDs from source cross-references')],
    tests: [test(HANDOVER, 'test_fixture_handover_contains_open_incidents_and_action_context', 'Verify city groups and real operational deadlines'),
      test(HANDOVER, 'test_handover_uses_two_latest_updates_in_chronological_order', 'Verify latest update ordering'),
      test(HANDOVER, 'test_priority_actions_precede_city_groups_and_link_related_reports', 'Verify priority actions and linked IDs'),
      test(HANDOVER, 'test_custom_cutoff_is_explicit_and_cannot_precede_export', 'Verify supplied and unknown cutoffs'),
      test(HANDOVER, 'test_no_open_incidents_has_explicit_empty_summary', 'Verify empty handover'),
      test(SYNTHETIC, 'test_synthetic_handover_and_repeat_run', 'Verify handover and replay on the independent dataset')],
  },
  health: {
    title: 'Poller health check',
    purpose: 'Examine only Slack poll events visible at the scenario cutoff. A full successful poll is a heartbeat, including zero messages. Outstanding errors take priority over a missing or stale heartbeat, independently of page uptime.',
    files: [file(LOG, 'Poller log with the last successful poll at 01:00:02 and first authentication failure at 01:02:02.'),
      file('output/health.json', 'Captured JSON result of the check at 07:30:05 UTC.')],
    snippets: [fn('check_health', 'Extract successful polls and failures', undefined, 'failures.append((timestamp, detail, reason))'),
      fn('check_health', 'Select outstanding errors and detect stale polls', 'last_success = max', 'return result'),
      fn('main', 'Return the health-check exit status', 'if args.command == "check":', 'return 0 if result')],
    tests: [test(HEALTH, 'test_fixture_alerts_at_first_error_and_ignores_http_uptime', 'Verify the actual outage and first failure time'),
      test(HEALTH, 'test_zero_message_poll_is_healthy_until_stale_threshold', 'Verify quiet polling and the five-minute boundary'),
      test(HEALTH, 'test_command_exit_code_and_alert_output', 'Verify the CLI exit codes'),
      test(SYNTHETIC, 'test_every_synthetic_health_checkpoint', 'Verify independent health checkpoints'),
      test(FIXTURE, 'test_fixture_monitor', 'Verify frozen-time P0 and P1 monitoring fixtures')],
  },
};

// Map every audit event to its exact source JSON line, and every listed board ID to its record.
const locations = { events: {}, original: {}, recovered: {} };
function propertyLine(path, property, value) {
  const pattern = new RegExp(`^\\s*"${property}"\\s*:\\s*${JSON.stringify(value).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\s*,?\\s*$`);
  const found = lines(path).findIndex((line) => pattern.test(line));
  if (found < 0) throw new Error(`Missing ${property} ${value} in ${path}`);
  return found + 1;
}
for (const channel of CHANNELS) {
  const path = `data/slack_export/${channel}.json`;
  for (const event of JSON.parse(sources[path])) {
    locations.events[`${channel}:${event.ts}`] = { file: path, line: propertyLine(path, 'ts', event.ts) };
  }
}
for (const [kind, path] of [['original', BOARD], ['recovered', RECOVERED]]) {
  for (const incident of JSON.parse(sources[path]).incidents) {
    locations[kind][incident.id] = { file: path, line: propertyLine(path, 'id', incident.id) };
  }
}

const testTotal = testPaths.reduce((count, path) => count + (sources[path].match(/^[ \t]*def test_\w+\(/gm) || []).length, 0);
// Pytest expands two fixture functions into the cases listed in the supplied index.
const fixtureIndex = JSON.parse(read('tests/better_stays_test_fixtures/suite_index.json'));
const fixtureTotal = fixtureIndex.replay_cases.length + fixtureIndex.monitoring_cases.length;
const testCaseTotal = testTotal - 2 + fixtureTotal;
const steps = [
  { title: 'Enter the Part 2 directory', commands: 'cd "Part 2 - Lighthouse Catch-Up"\npython3 --version', expected: 'Run from the repository root. Python 3.10 or later is sufficient; the implementation uses the standard library.' },
  { title: 'Recover a fresh candidate board', commands: 'python3 src/lighthouse.py recover --output-dir output/interview', expected: 'Exit 0. The CLI reports 49 export records, 10 added incident roots, 24 added updates and 15 skips. The interview directory contains board.json, audit.json and handover.md.' },
  { title: 'Check the board, audit and counts', commands: `python3 - <<'PY'\nfrom collections import Counter\nimport json\nfrom pathlib import Path\nfolder = Path("output/interview")\nboard = json.loads((folder / "board.json").read_text())\naudit = json.loads((folder / "audit.json").read_text())\nstatuses = Counter(item["status"] for item in board["incidents"])\nassert statuses == {"open": 10, "resolved": 10}\nassert audit["input_events"] == 49\nassert audit["counts"] == {"add_incident": 10, "add_update": 24, "skip": 15}\nassert audit["skip_reasons"] == {"already_present": 12, "channel_membership": 1, "orphan_reply": 1, "standup_reminder": 1}\nassert len(audit["status_changes"]) == 7\nassert len(audit["outstanding_reviews"]) == 4\nprint(statuses, audit["counts"], audit["skip_reasons"])\nPY`, expected: '20 incident records split evenly between open and resolved, 37 missed events accounted for, and seven status changes. In the audit view, filter Needs review or Skipped and follow an exact Slack source link.' },
  { title: 'Read the day-team handover', commands: 'cat output/interview/handover.md', expected: '07:30 UTC cutoff and 10 open records (Lisbon 6, Porto 3, Seville 1). Priority actions come first. Confirm the Chiado guest’s 07:45 arrival and the Porto 2.14 and 3.14 calls before 09:00, plumber booking, Lisbon cleaning at 08:00 and the revised oven appointment.' },
  { title: 'Prove the recovery can be run again safely', commands: `python3 src/lighthouse.py recover --board output/interview/board.json --output-dir output/interview/repeat\ncmp output/interview/board.json output/interview/repeat/board.json && echo 'Board identical'\ncmp output/interview/handover.md output/interview/repeat/handover.md && echo 'Handover identical'\npython3 - <<'PY'\nimport json\nfrom pathlib import Path\naudit = json.loads(Path("output/interview/repeat/audit.json").read_text())\nassert audit["counts"] == {"skip": 49}\nassert audit["status_changes"] == []\nassert len(audit["outstanding_reviews"]) == 4\nprint(audit["counts"], audit["skip_reasons"])\nPY`, expected: 'Both comparisons exit 0 and print their confirmation. The repeated audit has 49 skips, including 46 already represented, zero status changes and four outstanding board review flags.' },
  { title: 'Check health before and during the outage', commands: 'python3 src/lighthouse.py check --as-of 2026-12-07T01:00:03Z\necho $?\npython3 src/lighthouse.py check --as-of 2026-12-07T01:02:02Z\necho $?\npython3 src/lighthouse.py check --as-of 2026-12-07T07:30:05Z\necho $?', expected: 'Run each command and its echo in order. The first is healthy and exits 0. The next two report poll_error / invalid_auth, first failure 01:02:02, last successful poll 01:00:02, and exit 1. Exit 1 is the expected detection result.' },
  { title: 'Exercise the independent synthetic fixture', commands: 'python3 -m unittest discover -s tests -p test_synthetic.py -v', expected: 'All eight synthetic tests pass, including rejection of an ambiguous new reply, reviewed-export recovery, handover, health transitions, ambiguous resolution and empty inputs.' },
  { title: 'Exercise empty message, author and thread cases', commands: 'python3 -m unittest discover -s tests -p test_empty_inputs.py -v', expected: 'Seven tests. Valid empty messages and authors are recovered with clear placeholders, malformed supplied parents are skipped and audited, and the optional Node.js test rebuilds both dashboard artifacts.' },
  { title: 'Run the automated suite and verify source integrity', commands: 'python3 tests/better_stays_test_fixtures/verify_pack.py\npython3 -m pytest -q tests/test_better_stays.py -k 01_real_pack\npython3 -m pytest -q tests/test_better_stays.py -k P0\npython3 -m pytest -q tests/test_better_stays.py -k P1\npython3 -m pytest -q\ngit diff --exit-code -- data', expected: `All ${testCaseTotal} test cases pass (from ${testTotal} test definitions). git diff prints no changes to the tracked fictional input fixtures. During a live code or test change, rerun the relevant focused module, refresh the source guide with node dashboard/refresh_guide.mjs (and the data snapshot if results changed), then rerun the full suite.` },
  { title: 'Refresh the optional review snapshot when source code or outputs change', commands: 'python3 src/lighthouse.py recover\npython3 src/lighthouse.py recover --board output/board.json --output-dir output/rerun\npython3 src/lighthouse.py check --as-of 2026-12-07T07:30:05Z > output/health.json\nnode dashboard/refresh_snapshot.mjs\nnode dashboard/refresh_guide.mjs', expected: 'The health command exits 1 intentionally. The two optional Node.js scripts rebuild the static dashboard data and the exact code/line references. Reopen dashboard/index.html in your browser. The browser itself stays read-only and offline.' },
];

const guide = { sources, sections, locations, steps, testTotal, testCaseTotal };
write('./trace-data.js', `// Generated source and line references. Refresh after changing code or CLI results.\nwindow.lighthouseTrace = ${JSON.stringify(guide, null, 2)};\n`);

// The standalone Markdown guide and browser view use the same excerpts and commands.
const sourceLink = (path, line = 1) => `source.html?file=${encodeURIComponent(path)}#L${line}`;
const markdown = [
  '# Interview walkthrough and testing guide', '',
  'Open [the dashboard](index.html) and use the source links to jump to the exact lines in a local, read-only code viewer. Each viewer also links to the raw local file and displays its editor location. The captured code, line numbers and results come from the current case-study files.', '',
  'Begin with the [plain-language interview preparation guide](../interview-guide.md) for the scenario, vocabulary, walkthrough and interview questions.', '',
  'The browser is a static offline review aid. Execute the verification commands in the terminal. Use the [Part 2 acceptance checklist](../../review-checklist.md) for the full acceptance criteria.', '',
  '## Trace each dashboard section', '',
];
for (const section of Object.values(sections)) {
  markdown.push(`### ${section.title}`, '', section.purpose, '', '**Files used**', '');
  for (const item of section.files) markdown.push(`- [${item.path}](${sourceLink(item.path)}) ([file](../${item.path})). ${item.purpose}`);
  markdown.push('', '**Relevant Python code**', '');
  for (const item of section.snippets) {
    markdown.push(`#### ${item.title}`, '', `[${item.file}, lines ${item.start}–${item.end}](${sourceLink(item.file, item.start)}) ([script](../${item.file}#L${item.start}))`, '',
      '```python', lines(item.file).slice(item.start - 1, item.end).join('\n'), '```', '');
  }
  markdown.push('**Relevant tests**', '');
  for (const item of section.tests) markdown.push(`- [${item.title}, ${item.file}:${item.start}](${sourceLink(item.file, item.start)})`);
  markdown.push('');
}
markdown.push('## Step-by-step CLI verification', '');
for (const [index, step] of steps.entries()) markdown.push(`### ${index + 1}. ${step.title}`, '', '```bash', step.commands, '```', '', `**Expected result.** ${step.expected}`, '');
write('./interview-guide.md', markdown.join('\n') + '\n');
console.log(`Updated dashboard/trace-data.js and interview-guide.md (${testTotal} test definitions).`);
