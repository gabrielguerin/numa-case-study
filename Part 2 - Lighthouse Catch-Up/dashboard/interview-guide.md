# Interview walkthrough and testing guide

Open [the dashboard](index.html) and use the source links to jump to the exact lines in a local, read-only code viewer. Each viewer also links to the raw local file and displays its editor location. The captured code, line numbers and results come from the current case-study files.

The browser is a static offline review aid. Execute the verification commands in the terminal. Use the [Part 2 acceptance checklist](../../review-checklist.md) for the full acceptance criteria.

## Trace each dashboard section

### Overview and static snapshot

The cards summarize the original and recovered boards, recovery audit, repeat run and health result. The browser only reads a captured snapshot of these files.

**Files used**

- [data/lighthouse/board.json](source.html?file=data%2Flighthouse%2Fboard.json#L1) ([file](../data/lighthouse/board.json)). Original incident count and open records.
- [output/board.json](source.html?file=output%2Fboard.json#L1) ([file](../output/board.json)). Recovered incident and status counts.
- [output/audit.json](source.html?file=output%2Faudit.json#L1) ([file](../output/audit.json)). Disposition totals for the 49 exported records.
- [output/rerun/audit.json](source.html?file=output%2Frerun%2Faudit.json#L1) ([file](../output/rerun/audit.json)). Repeat-run counts and status transitions.
- [output/health.json](source.html?file=output%2Fhealth.json#L1) ([file](../output/health.json)). Captured check result at 07:30:05 UTC.
- [dashboard/refresh_snapshot.mjs](source.html?file=dashboard%2Frefresh_snapshot.mjs#L1) ([file](../dashboard/refresh_snapshot.mjs)). Optional local snapshot generator; the UI reads its output.

**Relevant Python code**

#### Read inputs, recover, and write all three result files

[src/lighthouse.py, lines 469–486](source.html?file=src%2Flighthouse.py#L469) ([script](../src/lighthouse.py#L469))

```python
def recover_files(board_path, slack_dir, output_dir):
    # Resolve paths before comparison so alternate spellings and symlinks are checked.
    input_paths = {board_path.resolve(), (slack_dir / "users.json").resolve()}
    input_paths.update((slack_dir / f"{channel}.json").resolve() for channel in CHANNELS)
    for name in ("board.json", "audit.json", "handover.md"):
        if (output_dir / name).resolve() in input_paths:
            raise ValueError("Output must be separate from input files")

    # Complete reconciliation before creating outputs, so invalid input cannot produce a candidate.
    board = read_json(board_path)
    events, names = load_slack(slack_dir)
    corrected, audit = recover(board, events, names)
    output_dir.mkdir(parents=True, exist_ok=True)
    # Write supporting reports before the candidate import file.
    write_json(output_dir / "audit.json", audit)
    write_text(output_dir / "handover.md", build_handover(corrected))
    write_json(output_dir / "board.json", corrected)
    return audit
```

#### Confirm the browser snapshot matches Python output

[tests/test_dashboard.py, lines 31–36](source.html?file=tests%2Ftest_dashboard.py#L31) ([script](../tests/test_dashboard.py#L31))

```python
    def test_snapshot_matches_recovered_board_audit_and_handover(self):
        # A stale snapshot must be refreshed before the updated results are demonstrated.
        self.assertEqual(self.snapshot["original"], read_json(BOARD))
        self.assertEqual(self.snapshot["recovered"], read_json(self.output / "board.json"))
        self.assertEqual(self.snapshot["audit"], self.audit)
        self.assertEqual(self.snapshot["handover"], (self.output / "handover.md").read_text(encoding="utf-8"))
```

**Relevant tests**

- [Check the repeat and health snapshot, tests/test_dashboard.py:38](source.html?file=tests%2Ftest_dashboard.py#L38)
- [Build the dashboard with incomplete export records, tests/test_empty_inputs.py:175](source.html?file=tests%2Ftest_empty_inputs.py#L175)

### Original and recovered incident boards

Load the original board and all three city exports. Reconcile roots and replies by exact channel/timestamp, preserve existing IDs, create new incident IDs in chronological order and update resolution from actual thread replies.

**Files used**

- [data/lighthouse/board.json](source.html?file=data%2Flighthouse%2Fboard.json#L1) ([file](../data/lighthouse/board.json)). Original Lighthouse board with 10 incident records.
- [data/slack_export/incidents-lisbon.json](source.html?file=data%2Fslack_export%2Fincidents-lisbon.json#L1) ([file](../data/slack_export/incidents-lisbon.json)). Source incident-channel messages, roots and thread replies.
- [data/slack_export/incidents-porto.json](source.html?file=data%2Fslack_export%2Fincidents-porto.json#L1) ([file](../data/slack_export/incidents-porto.json)). Source incident-channel messages, roots and thread replies.
- [data/slack_export/incidents-seville.json](source.html?file=data%2Fslack_export%2Fincidents-seville.json#L1) ([file](../data/slack_export/incidents-seville.json)). Source incident-channel messages, roots and thread replies.
- [data/slack_export/users.json](source.html?file=data%2Fslack_export%2Fusers.json#L1) ([file](../data/slack_export/users.json)). User and bot ID-to-name lookup.
- [output/board.json](source.html?file=output%2Fboard.json#L1) ([file](../output/board.json)). Corrected import candidate displayed in the recovered listing.

**Relevant Python code**

#### Load the city files and author lookup

[src/lighthouse.py, lines 428–446](source.html?file=src%2Flighthouse.py#L428) ([script](../src/lighthouse.py#L428))

```python
def load_slack(slack_dir):
    # Build a user/bot ID lookup for readable attribution in the board and reports.
    users = read_json(slack_dir / "users.json")
    if not isinstance(users, list) or any(
        not isinstance(user, dict) or not isinstance(user.get("id"), str) for user in users
    ):
        raise ValueError("users.json must contain a list of user objects with IDs")
    names = {
        user["id"]: nonblank(user.get("real_name")) or nonblank(user.get("name")) or user["id"]
        for user in users
    }
    events = []
    # Each export file represents one channel; attach that context to every message.
    for channel in CHANNELS:
        messages = read_json(slack_dir / f"{channel}.json")
        if not isinstance(messages, list) or any(not isinstance(message, dict) for message in messages):
            raise ValueError(f"{channel}.json must contain a list of message objects")
        events.extend((channel, message) for message in messages)
    return events, names
```

#### Identify a Slack event precisely

[src/lighthouse.py, lines 64–69](source.html?file=src%2Flighthouse.py#L64) ([script](../src/lighthouse.py#L64))

```python
def event_key(channel, timestamp):
    # The same timestamp can appear in different channels. Both fields identify an event.
    if not isinstance(channel, str) or not channel:
        raise ValueError("An event must have a channel")
    slack_time(timestamp)
    return channel, timestamp
```

#### Create incident roots and preserve existing IDs

[src/lighthouse.py, lines 283–337](source.html?file=src%2Flighthouse.py#L283) ([script](../src/lighthouse.py#L283))

```python
def recover(board, events, names):
    """Return a corrected board and an audit without mutating either input."""
    # Work on an independent copy to retain source state even if reconciliation fails.
    corrected = deepcopy(board)
    index, highest_id = board_index(corrected)
    records = []
    status_changes = []

    # Global timestamp order gives deterministic new IDs, independent of file order.
    for channel, message in sorted(events, key=lambda item: (slack_time(item[1].get("ts")), item[0])):
        timestamp = message["ts"]
        key = event_key(channel, timestamp)
        audit_event = {"channel": channel, "slack_ts": timestamp}
        # Add one audit record per export event; the branches below fill in its disposition.
        records.append(audit_event)
        ignored = ignore_reason(message, names)
        if ignored:
            audit_event.update(action="skip", reason=ignored)
            continue
        # A valid Slack event can lack text (for example, an attachment-only post).
        # Normalize absent/null text once for all reconciliation and audit paths.
        if message.get("text") is None:
            message = {**message, "text": ""}
        # A missing thread_ts or one equal to ts identifies a top-level incident.
        # An invalid supplied reference is an audited record failure, not a new root.
        parent = message.get("thread_ts", timestamp)
        try:
            slack_time(parent)
        except ValueError:
            audit_event.update(
                action="skip", reason="invalid_thread_parent", parent_slack_ts=parent,
                author=author_name(message, names), text=message["text"],
                review=["Invalid thread parent; verify manually."],
            )
            continue
        if key in index:
            # Reconcile the entire overlapping export, including events already on the board.
            incident, record = index[key]
            reconcile_existing(incident, record, message, audit_event, status_changes)
        elif parent == timestamp:
            # Create a new incident using the next available ID, leaving earlier IDs stable.
            highest_id += 1
            incident = {
                "id": f"LH-{highest_id:04d}",
                "channel": channel,
                **event_fields(message),
                "reported_at": iso_time(timestamp),
                "reported_by": author_name(message, names),
                "status": "open",
                "resolved_at": None,
                "updates": [],
            }
            corrected["incidents"].append(incident)
            index[key] = (incident, incident)
            audit_event.update(action="add_incident", reason="new_root", incident_id=incident["id"])
```

#### Attach a reply to its root or audit the orphan

[src/lighthouse.py, lines 340–360](source.html?file=src%2Flighthouse.py#L340) ([script](../src/lighthouse.py#L340))

```python
            parent_record = index.get((channel, parent))
            # A root has the same object in both index positions; a reply does not.
            if parent_record is None or parent_record[0] is not parent_record[1]:
                # Preserve orphan details in the audit so a human can find the missing parent.
                audit_event.update(
                    action="skip", reason="orphan_reply", parent_slack_ts=parent,
                    author=author_name(message, names), text=message.get("text"),
                )
                continue
            incident = parent_record[0]
            update = {
                **event_fields(message),
                "at": iso_time(timestamp),
                "by": author_name(message, names),
            }
            incident["updates"].append(update)
            # An overlapping export can introduce an older reply into an existing thread.
            incident["updates"].sort(key=lambda item: slack_time(item["slack_ts"]))
            index[key] = (incident, update)
            audit_event.update(action="add_update", reason="thread_reply", incident_id=incident["id"])
            refresh_status(incident, audit_event, status_changes)
```

#### Reject ambiguous resolution statements

[src/lighthouse.py, lines 54–61](source.html?file=src%2Flighthouse.py#L54) ([script](../src/lighthouse.py#L54))

```python
def confirms_resolution(text):
    """Accept definite resolution statements, excluding questions and prospects."""
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    # A later statement about resolution can correct an earlier one in the same reply.
    for sentence in reversed(sentences):
        if RESOLVED_WORD.search(sentence):
            return not UNCERTAIN_RESOLUTION.search(sentence)
    return False
```

**Relevant tests**

- [Verify fixture counts and source identities, tests/test_recovery.py:40](source.html?file=tests%2Ftest_recovery.py#L40)
- [Verify global ordering and channel-specific timestamps, tests/test_recovery.py:196](source.html?file=tests%2Ftest_recovery.py#L196)
- [Verify conservative resolution, tests/test_recovery.py:160](source.html?file=tests%2Ftest_recovery.py#L160)
- [Verify late events keep stable IDs, tests/test_recovery.py:216](source.html?file=tests%2Ftest_recovery.py#L216)
- [Verify a separate synthetic dataset against its expected board and audit, tests/test_synthetic.py:35](source.html?file=tests%2Ftest_synthetic.py#L35)
- [Verify blank author fallback, tests/test_empty_inputs.py:50](source.html?file=tests%2Ftest_empty_inputs.py#L50)
- [Verify empty threads and audited invalid parents, tests/test_empty_inputs.py:134](source.html?file=tests%2Ftest_empty_inputs.py#L134)

### Recovery audit

A single audit record is created for each Slack export event. Every added incident, update, skip, edit and review flag is traceable to its city and exact timestamp. The status log records before and after states separately.

**Files used**

- [data/lighthouse/board.json](source.html?file=data%2Flighthouse%2Fboard.json#L1) ([file](../data/lighthouse/board.json)). Original Lighthouse board with 10 incident records.
- [data/slack_export/incidents-lisbon.json](source.html?file=data%2Fslack_export%2Fincidents-lisbon.json#L1) ([file](../data/slack_export/incidents-lisbon.json)). Source incident-channel messages, roots and thread replies.
- [data/slack_export/incidents-porto.json](source.html?file=data%2Fslack_export%2Fincidents-porto.json#L1) ([file](../data/slack_export/incidents-porto.json)). Source incident-channel messages, roots and thread replies.
- [data/slack_export/incidents-seville.json](source.html?file=data%2Fslack_export%2Fincidents-seville.json#L1) ([file](../data/slack_export/incidents-seville.json)). Source incident-channel messages, roots and thread replies.
- [data/slack_export/users.json](source.html?file=data%2Fslack_export%2Fusers.json#L1) ([file](../data/slack_export/users.json)). User and bot ID-to-name lookup.
- [output/audit.json](source.html?file=output%2Faudit.json#L1) ([file](../output/audit.json)). Per-event dispositions, reasons, status transitions and review notes.
- [output/board.json](source.html?file=output%2Fboard.json#L1) ([file](../output/board.json)). Candidate incident IDs referenced by the audit.

**Relevant Python code**

#### Start a record for each event and record ignored noise

[src/lighthouse.py, lines 295–301](source.html?file=src%2Flighthouse.py#L295) ([script](../src/lighthouse.py#L295))

```python
        audit_event = {"channel": channel, "slack_ts": timestamp}
        # Add one audit record per export event; the branches below fill in its disposition.
        records.append(audit_event)
        ignored = ignore_reason(message, names)
        if ignored:
            audit_event.update(action="skip", reason=ignored)
            continue
```

#### Preserve the orphan parent and source text

[src/lighthouse.py, lines 342–348](source.html?file=src%2Flighthouse.py#L342) ([script](../src/lighthouse.py#L342))

```python
            if parent_record is None or parent_record[0] is not parent_record[1]:
                # Preserve orphan details in the audit so a human can find the missing parent.
                audit_event.update(
                    action="skip", reason="orphan_reply", parent_slack_ts=parent,
                    author=author_name(message, names), text=message.get("text"),
                )
                continue
```

#### Count the recorded dispositions and return the audit

[src/lighthouse.py, lines 366–375](source.html?file=src%2Flighthouse.py#L366) ([script](../src/lighthouse.py#L366))

```python
    audit = {
        "input_events": len(records),
        "counts": dict(sorted(Counter(record["action"] for record in records).items())),
        "skip_reasons": dict(sorted(Counter(
            record["reason"] for record in records if record["action"] == "skip"
        ).items())),
        "status_changes": status_changes,
        "events": records,
    }
    return corrected, audit
```

#### Record an actual status transition with both states

[src/lighthouse.py, lines 199–209](source.html?file=src%2Flighthouse.py#L199) ([script](../src/lighthouse.py#L199))

```python
    current = (incident["status"], incident["resolved_at"])
    # Record actual transitions with both states, including edits that reopen an incident.
    if current != previous:
        status_changes.append({
            "incident_id": incident["id"],
            "channel": audit_event["channel"],
            "slack_ts": audit_event["slack_ts"],
            "reason": "corrected_resolution_edit" if invalidated else "confirmed_resolution",
            "before": {"status": previous[0], "resolved_at": previous[1]},
            "after": {"status": current[0], "resolved_at": current[1]},
        })
```

#### Record ambiguous resolution and related-report review flags

[src/lighthouse.py, lines 261–277](source.html?file=src%2Flighthouse.py#L261) ([script](../src/lighthouse.py#L261))

```python
def flag_review(message, audit_event):
    # Incomplete new or changed messages need review, including top-level posts.
    action = audit_event["action"]
    if action not in ("add_incident", "edit_incident", "add_update", "edit_update"):
        return
    text = message["text"]
    flags = []
    if not text.strip():
        flags.append("Empty message text; verify manually.")
    # Resolution and related-report flags still concern thread replies only.
    if action in ("add_update", "edit_update"):
        if RESOLVED_WORD.search(text) and not confirms_resolution(text):
            flags.append("Ambiguous resolution language; verify status manually.")
        if RELATED_REPORT.search(text):
            flags.append("Possible related incident; verify manually and retain separate source IDs.")
    if flags:
        audit_event["review"] = flags
```

**Relevant tests**

- [Trace every audit event back to Slack and the candidate board, tests/test_recovery.py:87](source.html?file=tests%2Ftest_recovery.py#L87)
- [Verify ambiguous and related reports, tests/test_recovery.py:68](source.html?file=tests%2Ftest_recovery.py#L68)
- [Verify ignored and supported events, tests/test_recovery.py:243](source.html?file=tests%2Ftest_recovery.py#L243)
- [Verify all independent synthetic audit dispositions, tests/test_synthetic.py:35](source.html?file=tests%2Ftest_synthetic.py#L35)
- [Check empty text, review flags and safe replay, tests/test_empty_inputs.py:85](source.html?file=tests%2Ftest_empty_inputs.py#L85)
- [Skip malformed parents and complete recovery, tests/test_synthetic.py:160](source.html?file=tests%2Ftest_synthetic.py#L160)

### Repeat-run and edit verification

A second invocation takes the corrected board as input. Exact event identities prevent duplicate incidents and updates; only newer edit metadata permits replacement. The captured rerun contains 49 skips and no status changes, and its board and handover match byte for byte.

**Files used**

- [output/board.json](source.html?file=output%2Fboard.json#L1) ([file](../output/board.json)). Input candidate for the second recovery.
- [data/slack_export/incidents-lisbon.json](source.html?file=data%2Fslack_export%2Fincidents-lisbon.json#L1) ([file](../data/slack_export/incidents-lisbon.json)). Source incident-channel messages, roots and thread replies.
- [data/slack_export/incidents-porto.json](source.html?file=data%2Fslack_export%2Fincidents-porto.json#L1) ([file](../data/slack_export/incidents-porto.json)). Source incident-channel messages, roots and thread replies.
- [data/slack_export/incidents-seville.json](source.html?file=data%2Fslack_export%2Fincidents-seville.json#L1) ([file](../data/slack_export/incidents-seville.json)). Source incident-channel messages, roots and thread replies.
- [output/rerun/audit.json](source.html?file=output%2Frerun%2Faudit.json#L1) ([file](../output/rerun/audit.json)). Second-run audit.
- [output/rerun/board.json](source.html?file=output%2Frerun%2Fboard.json#L1) ([file](../output/rerun/board.json)). Candidate board from the second run.
- [output/rerun/handover.md](source.html?file=output%2Frerun%2Fhandover.md#L1) ([file](../output/rerun/handover.md)). Handover from the second run.

**Relevant Python code**

#### Skip an existing record unless a confirmed newer edit is available

[src/lighthouse.py, lines 228–238](source.html?file=src%2Flighthouse.py#L228) ([script](../src/lighthouse.py#L228))

```python
    previous_edit = record.get("slack_edited_ts")
    incoming_edit = fields.get("slack_edited_ts")
    newer_edit = incoming_edit is not None and (
        previous_edit is None or slack_time(incoming_edit) > slack_time(previous_edit)
    )
    if not newer_edit:
        reason = "already_present" if fields["text"] == record["text"] else "conflicting_or_stale_text"
        audit_event.update(action="skip", reason=reason)
        if reason == "conflicting_or_stale_text":
            audit_event.update(board_text=record["text"], export_text=fields["text"])
        return
```

#### Assert replay does not change the board

[tests/test_recovery.py, lines 187–194](source.html?file=tests%2Ftest_recovery.py#L187) ([script](../tests/test_recovery.py#L187))

```python
    def test_repeated_recovery_is_identical(self):
        # Replay against the candidate with reversed input order to check for duplicate changes.
        corrected, _ = recover(self.board, self.events, self.names)
        repeated, audit = recover(corrected, list(reversed(self.events)), self.names)
        self.assertEqual(repeated, corrected)
        self.assertEqual(audit["counts"], {"skip": 49})
        self.assertEqual(audit["skip_reasons"]["already_present"], 46)
        self.assertEqual(audit["status_changes"], [])
```

**Relevant tests**

- [Verify edit handling and stale replay, tests/test_recovery.py:279](source.html?file=tests%2Ftest_recovery.py#L279)
- [Verify input protection, tests/test_recovery.py:392](source.html?file=tests%2Ftest_recovery.py#L392)
- [Verify a newer export recovers a previously orphaned reply, tests/test_synthetic.py:111](source.html?file=tests%2Ftest_synthetic.py#L111)
- [Verify captured repeat results, tests/test_dashboard.py:38](source.html?file=tests%2Ftest_dashboard.py#L38)

### Day-team incident handover

The generator receives the corrected board, groups open incidents by city and retains the latest two actual thread updates, with attribution and timestamps. Related reports and the absence of updates remain visible.

**Files used**

- [output/board.json](source.html?file=output%2Fboard.json#L1) ([file](../output/board.json)). Source of incident status and thread history.
- [output/handover.md](source.html?file=output%2Fhandover.md#L1) ([file](../output/handover.md)). Exact Markdown report rendered in the dashboard.

**Relevant Python code**

#### Generate the open-incident handover

[src/lighthouse.py, lines 381–417](source.html?file=src%2Flighthouse.py#L381) ([script](../src/lighthouse.py#L381))

```python
def build_handover(board):
    """List open records with the latest source context, grouped by city."""
    open_incidents = [incident for incident in board["incidents"] if incident["status"] == "open"]
    lines = [
        "# Lighthouse day-team handover (08:00)",
        "",
        f"**{len(open_incidents)} open incident records.** All source times are UTC.",
        "Review reported actions and deadlines with the named contacts. Related reports may describe the same guest issue.",
        "",
    ]
    if not open_incidents:
        lines.append("No open incidents in the reconciled board.")
    # Group only open records into city sections, with oldest reports first.
    for channel in sorted({incident["channel"] for incident in open_incidents}):
        incidents = [incident for incident in open_incidents if incident["channel"] == channel]
        city = channel.removeprefix("incidents-").title()
        lines.extend([f"## {city} ({len(incidents)})", ""])
        for incident in sorted(incidents, key=lambda item: slack_time(item["slack_ts"])):
            reporter = nonblank(incident["reported_by"]) or "Unknown author"
            reported_at = incident["reported_at"].replace("T", " ").removesuffix("Z")
            # Collapse whitespace so multiline Slack text stays inside its Markdown bullet.
            issue = " ".join(incident["text"].split()) or "(No message text)"
            lines.append(f"- **{incident['id']}** ({reporter}, {reported_at}). {issue}")
            updates = sorted(incident["updates"], key=lambda item: slack_time(item["slack_ts"]))
            # Include the previous update so a later short message cannot obscure an action or deadline.
            for update in updates[-2:]:
                label = "Latest" if update is updates[-1] else "Previous"
                timestamp = update["at"].replace("T", " ").removesuffix("Z")
                text = " ".join(update["text"].split()) or "(No message text)"
                author = nonblank(update["by"]) or "Unknown author"
                lines.append(f"  - {label} ({author}, {timestamp}). {text}")
            if not updates:
                lines.append("  - No thread update recorded. Verify with the reporter.")
            if any(RELATED_REPORT.search(update["text"]) for update in updates):
                lines.append("  - Review possible related report in the incident channel.")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
```

**Relevant tests**

- [Verify city groups and real operational deadlines, tests/test_handover.py:17](source.html?file=tests%2Ftest_handover.py#L17)
- [Verify latest update ordering, tests/test_handover.py:57](source.html?file=tests%2Ftest_handover.py#L57)
- [Verify empty handover, tests/test_handover.py:40](source.html?file=tests%2Ftest_handover.py#L40)
- [Verify handover and replay on the independent dataset, tests/test_synthetic.py:84](source.html?file=tests%2Ftest_synthetic.py#L84)

### Poller health check

Examine only Slack poll events visible at the scenario cutoff. A full successful poll is a heartbeat, including zero messages. Outstanding errors take priority over a missing or stale heartbeat, independently of page uptime.

**Files used**

- [data/lighthouse/lighthouse.log](source.html?file=data%2Flighthouse%2Flighthouse.log#L1) ([file](../data/lighthouse/lighthouse.log)). Poller log with the last successful poll at 01:00:02 and first authentication failure at 01:02:02.
- [output/health.json](source.html?file=output%2Fhealth.json#L1) ([file](../output/health.json)). Captured JSON result of the check at 07:30:05 UTC.

**Relevant Python code**

#### Extract successful polls and failures

[src/lighthouse.py, lines 505–533](source.html?file=src%2Flighthouse.py#L505) ([script](../src/lighthouse.py#L505))

```python
def check_health(log, as_of):
    """Alert on poll failures or a missing full, successful poll within five minutes."""
    cutoff = parse_log_time(as_of)
    successes = []
    failures = []
    # A log line contains a timestamp, severity and free-form detail.
    for line in log.splitlines():
        parts = line.split(maxsplit=2)
        if len(parts) != 3:
            continue
        raw_timestamp, level, detail = parts
        # A successful poll may have zero messages; HTTP uptime is unrelated to ingestion.
        if level == "INFO" and detail.startswith("poll ok"):
            channel_count = re.search(r"\bchannels=(\d+)\b", detail)
            timestamp = parse_log_time(raw_timestamp)
            # Only consider events visible at the requested scenario time.
            if timestamp > cutoff:
                continue
            # A poll counts as a heartbeat only when all three channels were checked.
            if channel_count and int(channel_count[1]) == len(CHANNELS):
                successes.append(timestamp)
            else:
                failures.append((timestamp, f"Incomplete poll: {detail}"))
        elif level == "ERROR" and (
            "Slack API error" in detail or "poll failed" in detail or "poll skipped" in detail
        ):
            timestamp = parse_log_time(raw_timestamp)
            if timestamp <= cutoff:
                failures.append((timestamp, detail))
```

#### Select outstanding errors and detect stale polls

[src/lighthouse.py, lines 537–561](source.html?file=src%2Flighthouse.py#L537) ([script](../src/lighthouse.py#L537))

```python
    last_success = max(successes, default=None)
    outstanding_errors = sorted(
        (timestamp, detail) for timestamp, detail in failures
        if last_success is None or timestamp >= last_success
    )
    result = {
        "as_of": utc_text(cutoff),
        "last_successful_poll": utc_text(last_success),
    }
    # Explicit errors take priority; otherwise detect a missing or stale heartbeat.
    if outstanding_errors:
        first_failure, detail = outstanding_errors[0]
        result.update(
            healthy=False,
            alert="poll_error",
            first_failure_at=utc_text(first_failure),
            detail=detail,
        )
    elif last_success is None:
        result.update(healthy=False, alert="no_successful_poll")
    elif cutoff - last_success >= timedelta(minutes=5):
        result.update(healthy=False, alert="stale_poll")
    else:
        result.update(healthy=True, alert=None)
    return result
```

#### Return the health-check exit status

[src/lighthouse.py, lines 580–585](source.html?file=src%2Flighthouse.py#L580) ([script](../src/lighthouse.py#L580))

```python
        if args.command == "check":
            as_of = args.as_of or datetime.now(timezone.utc).isoformat()
            result = check_health(args.log.read_text(encoding="utf-8"), as_of)
            # A nonzero status is the alert stub, suitable for a scheduled check.
            print(json.dumps(result, indent=2))
            return 0 if result["healthy"] else 1
```

**Relevant tests**

- [Verify the actual outage and first failure time, tests/test_health.py:18](source.html?file=tests%2Ftest_health.py#L18)
- [Verify quiet polling and the five-minute boundary, tests/test_health.py:35](source.html?file=tests%2Ftest_health.py#L35)
- [Verify the CLI exit codes, tests/test_health.py:90](source.html?file=tests%2Ftest_health.py#L90)
- [Verify independent health checkpoints, tests/test_synthetic.py:138](source.html?file=tests%2Ftest_synthetic.py#L138)

## Step-by-step CLI verification

### 1. Enter the Part 2 directory

```bash
cd "Part 2 - Lighthouse Catch-Up"
python3 --version
```

**Expected result.** Run from the repository root. Python 3.10 or later is sufficient; the implementation uses the standard library.

### 2. Recover a fresh candidate board

```bash
python3 src/lighthouse.py recover --output-dir output/interview
```

**Expected result.** Exit 0. The CLI reports 49 export records, 10 added incident roots, 24 added updates and 15 skips. The interview directory contains board.json, audit.json and handover.md.

### 3. Check the board, audit and counts

```bash
python3 - <<'PY'
from collections import Counter
import json
from pathlib import Path
folder = Path("output/interview")
board = json.loads((folder / "board.json").read_text())
audit = json.loads((folder / "audit.json").read_text())
statuses = Counter(item["status"] for item in board["incidents"])
assert statuses == {"open": 10, "resolved": 10}
assert audit["input_events"] == 49
assert audit["counts"] == {"add_incident": 10, "add_update": 24, "skip": 15}
assert audit["skip_reasons"] == {"already_present": 12, "channel_membership": 1, "orphan_reply": 1, "standup_reminder": 1}
assert len(audit["status_changes"]) == 7
print(statuses, audit["counts"], audit["skip_reasons"])
PY
```

**Expected result.** 20 incident records split evenly between open and resolved, 37 missed events accounted for, and seven status changes. In the audit view, filter Needs review or Skipped and follow an exact Slack source link.

### 4. Read the day-team handover

```bash
cat output/interview/handover.md
```

**Expected result.** 10 open records (Lisbon 6, Porto 3, Seville 1). Confirm the Porto 2.14 and 3.14 calls before 09:00, plumber booking, Lisbon cleaning at 08:00 and the revised oven appointment.

### 5. Prove the recovery can be run again safely

```bash
python3 src/lighthouse.py recover --board output/interview/board.json --output-dir output/interview/repeat
cmp output/interview/board.json output/interview/repeat/board.json && echo 'Board identical'
cmp output/interview/handover.md output/interview/repeat/handover.md && echo 'Handover identical'
python3 - <<'PY'
import json
from pathlib import Path
audit = json.loads(Path("output/interview/repeat/audit.json").read_text())
assert audit["counts"] == {"skip": 49}
assert audit["status_changes"] == []
print(audit["counts"], audit["skip_reasons"])
PY
```

**Expected result.** Both comparisons exit 0 and print their confirmation. The repeated audit has 49 skips, including 46 already represented, and zero status changes.

### 6. Check health before and during the outage

```bash
python3 src/lighthouse.py check --as-of 2026-12-07T01:00:03Z
echo $?
python3 src/lighthouse.py check --as-of 2026-12-07T01:02:02Z
echo $?
python3 src/lighthouse.py check --as-of 2026-12-07T07:30:05Z
echo $?
```

**Expected result.** Run each command and its echo in order. The first is healthy and exits 0. The next two report poll_error / invalid_auth, first failure 01:02:02, last successful poll 01:00:02, and exit 1. Exit 1 is the expected detection result.

### 7. Exercise the independent synthetic fixture

```bash
python3 -m unittest discover -s tests -p test_synthetic.py -v
```

**Expected result.** All seven synthetic tests pass, including independently specified expected board and audit records, newer-export recovery, handover, health transitions, ambiguous resolution and empty inputs.

### 8. Exercise empty message, author and thread cases

```bash
python3 -m unittest discover -s tests -p test_empty_inputs.py -v
```

**Expected result.** Seven tests. Valid empty messages and authors are recovered with clear placeholders, malformed supplied parents are skipped and audited, and the optional Node.js test rebuilds both dashboard artifacts.

### 9. Run the automated suite and verify source integrity

```bash
python3 -m unittest discover -s tests -v
git diff --exit-code -- data
```

**Expected result.** All 48 tests pass. git diff prints no changes to the tracked fictional input fixtures. During a live code or test change, rerun the relevant focused module, refresh the source guide with node dashboard/refresh_guide.mjs (and the data snapshot if results changed), then rerun the full suite.

### 10. Refresh the optional review snapshot when source code or outputs change

```bash
python3 src/lighthouse.py recover
python3 src/lighthouse.py recover --board output/board.json --output-dir output/rerun
python3 src/lighthouse.py check --as-of 2026-12-07T07:30:05Z > output/health.json
node dashboard/refresh_snapshot.mjs
node dashboard/refresh_guide.mjs
```

**Expected result.** The health command exits 1 intentionally. The two optional Node.js scripts rebuild the static dashboard data and the exact code/line references. Reopen dashboard/index.html in your browser. The browser itself stays read-only and offline.

