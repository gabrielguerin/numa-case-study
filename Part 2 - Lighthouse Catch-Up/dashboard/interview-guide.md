# Interview walkthrough and testing guide

Open [the dashboard](index.html) and use the source links to jump to the exact lines in a local, read-only code viewer. Each viewer also links to the raw local file and displays its editor location. The captured code, line numbers and results come from the current case-study files.

Begin with the [plain-language interview preparation guide](../interview-guide.md) for the scenario, vocabulary, walkthrough and interview questions.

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

[src/lighthouse.py, lines 447–472](source.html?file=src%2Flighthouse.py#L447) ([script](../src/lighthouse.py#L447))

```python
def recover_files(board_path, slack_dir, output_dir, cutoff=None):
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
    # The original pack specifies the export end, which is later than its last message.
    if cutoff is None and slack_dir.resolve() == Path(__file__).resolve().parents[1] / "data/slack_export":
        cutoff = "2026-12-07T07:30:00Z"
    if cutoff is not None:
        cutoff_time = parse_log_time(cutoff)
        if any(slack_time(message["ts"]) > Decimal(str(cutoff_time.timestamp())) for _, message in events):
            raise ValueError("Export contains events after the supplied cutoff")
        cutoff = utc_text(cutoff_time)
    output_dir.mkdir(parents=True, exist_ok=True)
    # Write supporting reports before the candidate import file.
    write_json(output_dir / "audit.json", audit)
    write_text(output_dir / "handover.md", build_handover(corrected, cutoff))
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

[src/lighthouse.py, lines 404–424](source.html?file=src%2Flighthouse.py#L404) ([script](../src/lighthouse.py#L404))

```python
def load_slack(slack_dir):
    # Build a user/bot ID lookup for readable attribution in the board and reports.
    users = read_json(slack_dir / "users.json")
    if not isinstance(users, list) or any(
        not isinstance(user, dict) or not isinstance(user.get("id"), str) for user in users
    ):
        raise ValueError("users.json must contain a list of user objects with IDs")
    names = {}
    for user in users:
        user_id = user["id"]
        if user_id in names:
            raise ValueError(f"Duplicate user ID: {user_id!r}")
        names[user_id] = nonblank(user.get("real_name")) or nonblank(user.get("name")) or user_id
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

[src/records.py, lines 59–64](source.html?file=src%2Frecords.py#L59) ([script](../src/records.py#L59))

```python
def event_key(channel, timestamp):
    # The same timestamp can appear in different channels. Both fields identify an event.
    if channel not in CHANNELS:
        raise ValueError(f"Unknown incident channel: {channel!r}")
    slack_time(timestamp)
    return channel, timestamp
```

#### Create incident roots and preserve existing IDs

[src/lighthouse.py, lines 269–343](source.html?file=src%2Flighthouse.py#L269) ([script](../src/lighthouse.py#L269))

```python
def recover(board, events, names):
    """Return a corrected board and an audit without mutating either input."""
    # Work on an independent copy to retain source state even if reconciliation fails.
    corrected = deepcopy(board)
    index, highest_id = board_index(corrected)
    records = []
    status_changes = []
    seen = {}
    existing_keys = set(index)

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
        # Fallback attribution retains the incident and tells reviewers why a name is missing.
        author_id = nonblank(message.get("user")) or nonblank(message.get("bot_id"))
        if author_id and author_id not in names:
            audit_event["warnings"] = ["unknown_user"]
        elif not author_id and not nonblank(message.get("username")):
            audit_event["warnings"] = ["missing_author"]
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
        # Exact consecutive copies are auditable; on a new identity, conflicting
        # input records have no trusted board version to reconcile against.
        if key in seen and message != seen[key] and key not in existing_keys:
            raise ValueError(f"Conflicting Slack identity in export: {key}")
        if key in seen and message == seen[key]:
            audit_event.update(action="skip", reason="duplicate_in_export")
            if key in index:
                incident, record = index[key]
                audit_event["incident_id"] = incident["id"]
                flag_review(incident, record, audit_event)
            continue
        seen[key] = message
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

[src/lighthouse.py, lines 349–369](source.html?file=src%2Flighthouse.py#L349) ([script](../src/lighthouse.py#L349))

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

[src/records.py, lines 49–56](source.html?file=src%2Frecords.py#L49) ([script](../src/records.py#L49))

```python
def confirms_resolution(text):
    """Accept definite resolution statements, excluding questions and prospects."""
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    # A later statement about resolution can correct an earlier one in the same reply.
    for sentence in reversed(sentences):
        if RESOLVED_WORD.search(sentence):
            return bool(CONFIRMATION.fullmatch(sentence.strip()))
    return False
```

#### Validate candidate before import

[src/lighthouse.py, lines 30–96](source.html?file=src%2Flighthouse.py#L30) ([script](../src/lighthouse.py#L30))

```python
def board_index(board):
    """Index roots and replies together, so no event can be represented twice."""
    if not isinstance(board, dict) or not isinstance(board.get("incidents"), list):
        raise ValueError("Board must contain an incidents list")

    index = {}
    ids = set()
    highest_id = 0
    for incident in board["incidents"]:
        # Track numeric IDs so the next root can follow the highest existing ID.
        if not isinstance(incident, dict):
            raise ValueError("Board incidents must be objects")
        incident_id = incident.get("id", "")
        match = re.fullmatch(r"LH-(\d+)", incident_id) if isinstance(incident_id, str) else None
        if not match or int(match[1]) in ids:
            raise ValueError(f"Invalid or duplicate incident ID: {incident_id!r}")
        number = int(match[1])
        ids.add(number)
        highest_id = max(highest_id, number)
        if incident.get("status") not in ("open", "resolved"):
            raise ValueError(f"Invalid status for {incident_id}")
        # Check the fields needed for recovery and the day-team handover.
        if (
            "resolved_at" not in incident
            or not isinstance(incident.get("updates"), list)
            or not isinstance(incident.get("reported_at"), str)
            or not isinstance(incident.get("reported_by"), str)
        ):
            raise ValueError(f"Missing board fields for {incident_id}")

        # The importer trusts status and display times, so reject inconsistent records.
        resolved_at = incident["resolved_at"]
        if incident["status"] == "resolved":
            if not isinstance(resolved_at, str):
                raise ValueError(f"Missing resolution time for {incident_id}")
            try:
                resolved_time = datetime.strptime(resolved_at, "%Y-%m-%dT%H:%M:%SZ")
                if resolved_time.strftime("%Y-%m-%dT%H:%M:%SZ") != resolved_at:
                    raise ValueError("Noncanonical UTC time")
                if resolved_at < incident["reported_at"]:
                    raise ValueError("Resolution predates incident")
            except ValueError as error:
                raise ValueError(f"Invalid resolution time for {incident_id}: {resolved_at!r}") from error
        elif resolved_at is not None:
            raise ValueError(f"Open incident {incident_id} must have null resolved_at")

        # Roots and replies share one index. Each entry points to its owning incident
        # and the actual event object, allowing an edit to update the board in place.
        for record in [incident, *incident["updates"]]:
            if not isinstance(record, dict):
                raise ValueError(f"Board event must be an object: {incident_id}")
            if record is not incident and (
                not isinstance(record.get("at"), str) or not isinstance(record.get("by"), str)
            ):
                raise ValueError(f"Missing update fields for {incident_id}")
            key = event_key(incident.get("channel"), record.get("slack_ts"))
            if key in index:
                raise ValueError(f"Duplicate Slack event in board: {key}")
            display_field = "reported_at" if record is incident else "at"
            if record[display_field] != iso_time(record["slack_ts"]):
                raise ValueError(f"Invalid {display_field} for {incident_id}: {record[display_field]!r}")
            if not isinstance(record.get("text"), str):
                raise ValueError(f"Missing text in board event: {key}")
            if "slack_edited_ts" in record:
                slack_time(record["slack_edited_ts"])
            index[key] = (incident, record)
    return index, highest_id
```

**Relevant tests**

- [Verify fixture counts and source identities, tests/test_recovery.py:40](source.html?file=tests%2Ftest_recovery.py#L40)
- [Verify global ordering and channel-specific timestamps, tests/test_recovery.py:235](source.html?file=tests%2Ftest_recovery.py#L235)
- [Verify conservative resolution, tests/test_recovery.py:160](source.html?file=tests%2Ftest_recovery.py#L160)
- [Verify late events keep stable IDs, tests/test_recovery.py:255](source.html?file=tests%2Ftest_recovery.py#L255)
- [Reject invalid channels and display times, tests/test_recovery.py:428](source.html?file=tests%2Ftest_recovery.py#L428)
- [Reject inconsistent closure fields, tests/test_recovery.py:442](source.html?file=tests%2Ftest_recovery.py#L442)
- [Verify a separate synthetic dataset against its expected board and audit, tests/test_synthetic.py:49](source.html?file=tests%2Ftest_synthetic.py#L49)
- [Verify blank author fallback, tests/test_empty_inputs.py:50](source.html?file=tests%2Ftest_empty_inputs.py#L50)
- [Verify empty threads and audited invalid parents, tests/test_empty_inputs.py:134](source.html?file=tests%2Ftest_empty_inputs.py#L134)
- [Verify all parameterized replay contracts, tests/test_better_stays.py:248](source.html?file=tests%2Ftest_better_stays.py#L248)

### Recovery audit

A single audit record is created for each Slack export event. Every added incident, update, skip, edit and review flag is traceable to its city and exact timestamp. The status log records before and after states separately. Outstanding board review flags survive overlapping or partial exports.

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

[src/lighthouse.py, lines 283–289](source.html?file=src%2Flighthouse.py#L283) ([script](../src/lighthouse.py#L283))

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

[src/lighthouse.py, lines 351–357](source.html?file=src%2Flighthouse.py#L351) ([script](../src/lighthouse.py#L351))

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

[src/lighthouse.py, lines 383–393](source.html?file=src%2Flighthouse.py#L383) ([script](../src/lighthouse.py#L383))

```python
    audit = {
        "input_events": len(records),
        "counts": dict(sorted(Counter(record["action"] for record in records).items())),
        "skip_reasons": dict(sorted(Counter(
            record["reason"] for record in records if record["action"] == "skip"
        ).items())),
        "status_changes": status_changes,
        "outstanding_reviews": outstanding_reviews,
        "events": records,
    }
    return corrected, audit
```

#### Record an actual status transition with both states

[src/lighthouse.py, lines 168–183](source.html?file=src%2Flighthouse.py#L168) ([script](../src/lighthouse.py#L168))

```python
    current = (incident["status"], incident["resolved_at"])
    # Record actual transitions with both states, including edits that reopen an incident.
    if current != previous:
        reason = "confirmed_resolution"
        if invalidated:
            reason = "corrected_resolution_edit"
        elif previous[0] == "resolved":
            reason = "earlier_resolution_confirmation"
        status_changes.append({
            "incident_id": incident["id"],
            "channel": audit_event["channel"],
            "slack_ts": audit_event["slack_ts"],
            "reason": reason,
            "before": {"status": previous[0], "resolved_at": previous[1]},
            "after": {"status": current[0], "resolved_at": current[1]},
        })
```

#### Identify ambiguous resolution and related-report review flags

[src/lighthouse.py, lines 239–252](source.html?file=src%2Flighthouse.py#L239) ([script](../src/lighthouse.py#L239))

```python
def review_flags(incident, record):
    """Derive review needs from the text actually retained on the board."""
    text = record["text"]
    flags = []
    if not text.strip():
        flags.append("Empty message text; verify manually.")
    if record is not incident:
        if RESOLVED_WORD.search(text) and not confirms_resolution(text):
            flags.append("Ambiguous resolution language; verify status manually.")
        if RELATED_REPORT.search(text):
            flags.append("Possible related incident; verify manually and retain separate source IDs.")
        if incident["status"] == "resolved" and POSSIBLE_REOPEN.search(text):
            flags.append("Possible reopening; verify status manually.")
    return flags
```

#### Keep outstanding board review flags across exports

[src/lighthouse.py, lines 374–383](source.html?file=src%2Flighthouse.py#L374) ([script](../src/lighthouse.py#L374))

```python
    outstanding_reviews = []
    for (channel, timestamp), (incident, record) in index.items():
        flags = review_flags(incident, record)
        if flags:
            outstanding_reviews.append({
                "incident_id": incident["id"], "channel": channel, "slack_ts": timestamp,
                "text": record["text"], "review": flags,
            })
    # Derive report totals from actual event dispositions so the counts reconcile.
    audit = {
```

**Relevant tests**

- [Trace every audit event back to Slack and the candidate board, tests/test_recovery.py:87](source.html?file=tests%2Ftest_recovery.py#L87)
- [Verify ambiguous and related reports, tests/test_recovery.py:68](source.html?file=tests%2Ftest_recovery.py#L68)
- [Verify outstanding reviews on partial replay and edits, tests/test_recovery.py:215](source.html?file=tests%2Ftest_recovery.py#L215)
- [Verify ignored and supported events, tests/test_recovery.py:311](source.html?file=tests%2Ftest_recovery.py#L311)
- [Verify all independent synthetic audit dispositions, tests/test_synthetic.py:49](source.html?file=tests%2Ftest_synthetic.py#L49)
- [Check empty text, review flags and safe replay, tests/test_empty_inputs.py:85](source.html?file=tests%2Ftest_empty_inputs.py#L85)
- [Skip malformed parents and complete recovery, tests/test_synthetic.py:195](source.html?file=tests%2Ftest_synthetic.py#L195)

### Repeat-run and edit verification

A second invocation takes the corrected board as input. Exact event identities prevent duplicate incidents and updates; only newer edit metadata permits replacement. The captured rerun contains 49 skips, no status changes and the same four outstanding review flags. Its board and handover match byte for byte.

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

[src/lighthouse.py, lines 206–216](source.html?file=src%2Flighthouse.py#L206) ([script](../src/lighthouse.py#L206))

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

[tests/test_recovery.py, lines 204–213](source.html?file=tests%2Ftest_recovery.py#L204) ([script](../tests/test_recovery.py#L204))

```python
    def test_repeated_recovery_is_identical(self):
        # Replay against the candidate with reversed input order to check for duplicate changes.
        corrected, first_audit = recover(self.board, self.events, self.names)
        repeated, audit = recover(corrected, list(reversed(self.events)), self.names)
        self.assertEqual(repeated, corrected)
        self.assertEqual(audit["counts"], {"skip": 49})
        self.assertEqual(audit["skip_reasons"]["already_present"], 46)
        self.assertEqual(audit["status_changes"], [])
        self.assertEqual(audit["outstanding_reviews"], first_audit["outstanding_reviews"])
        self.assertEqual(len([event for event in audit["events"] if event.get("review")]), 4)
```

**Relevant tests**

- [Verify edit handling and stale replay, tests/test_recovery.py:347](source.html?file=tests%2Ftest_recovery.py#L347)
- [Verify input protection, tests/test_recovery.py:484](source.html?file=tests%2Ftest_recovery.py#L484)
- [Verify a newer export recovers a previously orphaned reply, tests/test_synthetic.py:146](source.html?file=tests%2Ftest_synthetic.py#L146)
- [Verify captured repeat results, tests/test_dashboard.py:38](source.html?file=tests%2Ftest_dashboard.py#L38)

### Day-team incident handover

The generator receives the corrected board and export cutoff, puts source-backed risks and deadlines first, then groups open incidents by city and retains recent updates with attribution. Both IDs remain visible for related reports.

**Files used**

- [output/board.json](source.html?file=output%2Fboard.json#L1) ([file](../output/board.json)). Source of incident status and thread history.
- [output/handover.md](source.html?file=output%2Fhandover.md#L1) ([file](../output/handover.md)). Exact Markdown report rendered in the dashboard.

**Relevant Python code**

#### Generate the prioritized open-incident handover

[src/handover.py, lines 92–162](source.html?file=src%2Fhandover.py#L92) ([script](../src/handover.py#L92))

```python
def build_handover(board, cutoff=None):
    """Place risk and time-sensitive actions first, then all open city records."""
    open_incidents = [incident for incident in board["incidents"] if incident["status"] == "open"]
    links = related_reports(open_incidents)
    lines = [
        "# Lighthouse day-team handover (08:00)",
        "",
        f"**{len(open_incidents)} open incident records.** All source times are UTC.",
        f"**Slack export cutoff: {cutoff or 'not supplied (confirm the export end time)'}.**",
        "Day team: check Slack after the cutoff, confirm actions already due, and agree who owns every remaining action.",
        "Related reports may describe the same guest issue. Keep both records until confirmed by support.",
        "",
    ]
    if not open_incidents:
        lines.append("No open incidents in the reconciled board.")

    # Pull priority cues out of the city list; the original messages remain below for context.
    actions = []
    for incident in open_incidents:
        # A cross-reference can be omitted from the priority list if the linked report
        # has action context of its own. Both reports always appear in the city list.
        references = any(RELATED_REPORT.search(u["text"]) for u in recent_updates(incident))
        if references and any(
            other["id"] in links[incident["id"]] and action_item(other)
            and not any(RELATED_REPORT.search(u["text"]) for u in recent_updates(other))
            for other in open_incidents
        ):
            continue
        action = action_item(incident)
        if action:
            actions.append((action, incident))
    if actions:
        lines.extend(["## First actions (verify with the day lead)", ""])
        for (_, label, action), incident in sorted(actions, key=lambda item: item[0][0]):
            incident_id = incident["id"]
            related = f" (also {', '.join(sorted(links[incident_id]))})" if links[incident_id] else ""
            lines.append(f"- **{incident_id}**{related} / {label}. {action}")
        lines.append("")

    for channel in sorted({incident["channel"] for incident in open_incidents}):
        incidents = [incident for incident in open_incidents if incident["channel"] == channel]
        city = channel.removeprefix("incidents-").title()
        lines.extend([f"## {city} ({len(incidents)})", ""])
        for incident in sorted(incidents, key=lambda item: slack_time(item["slack_ts"])):
            reporter = nonblank(incident["reported_by"]) or "Unknown author"
            reported_at = incident["reported_at"].replace("T", " ").removesuffix("Z")
            lines.append(f"- **{incident['id']}** ({reporter}, {reported_at}). {readable(incident['text'])}")
            updates = recent_updates(incident)
            for update in updates:
                label = "Latest" if update is updates[-1] else "Previous"
                timestamp = update["at"].replace("T", " ").removesuffix("Z")
                author = nonblank(update["by"]) or "Unknown author"
                lines.append(f"  - {label} ({author}, {timestamp}). {readable(update['text'])}")
            if not updates:
                lines.append("  - No thread update recorded. Verify with the reporter.")
            linked_ids = links[incident["id"]]
            if linked_ids:
                lines.append(f"  - Review possible related report: {', '.join(sorted(linked_ids))}.")
            elif any(RELATED_REPORT.search(update["text"]) for update in incident["updates"]):
                lines.append("  - Review possible related report in the incident channel.")
        lines.append("")
    # A resolved record may contain a new report that needs day-team verification.
    # Keep it outside the open city counts while surfacing the possible reopening.
    reopening = [(incident, update) for incident in board["incidents"]
                 if incident["status"] == "resolved" for update in incident.get("updates", [])
                 if POSSIBLE_REOPEN.search(update["text"])]
    if reopening:
        lines.extend(["## Manual review", ""])
        for incident, update in reopening:
            lines.append(f"- **{incident['id']}** (resolved). Possible reopening: {readable(update['text'])}")
    return "\n".join(lines).rstrip() + "\n"
```

#### Find priority cues, current deadlines and source contacts

[src/handover.py, lines 46–89](source.html?file=src%2Fhandover.py#L46) ([script](../src/handover.py#L46))

```python
def action_item(incident):
    """Prioritize source-reported risks, arrival times and appointment changes."""
    issue = incident["text"]
    updates = recent_updates(incident)
    latest = updates[-1] if updates else None
    reporter = nonblank(incident["reported_by"]) or "Unknown author"
    # Use the latest clock reference first (it may revise a previously booked appointment).
    deadline = None
    timed_update = next((update for update in reversed(updates) if CLOCK_TIME.search(update["text"])), None)
    if timed_update:
        deadline = CLOCK_TIME.search(timed_update["text"]).group()
    elif CLOCK_TIME.search(issue):
        deadline = CLOCK_TIME.search(issue).group()

    arrival = ARRIVAL.search(issue)
    if arrival:
        expected = datetime.fromisoformat(incident["reported_at"].replace("Z", "+00:00"))
        expected += timedelta(minutes=int(arrival[1]))
        deadline = expected.strftime("%H:%M")

    risk = next(((rank, label) for rank, (label, pattern) in enumerate(RISK_CUES)
                 if re.search(pattern, issue, re.IGNORECASE)), None)
    if risk is None and not deadline:
        return None
    # The source supplies contacts, and only explicit requests assign the day team.
    if latest:
        contact = nonblank(latest["by"]) or "Unknown author"
        action = f"{contact} reported: {readable(latest['text'])}"
        # A previous update can hold an appointment or physical mitigation that still matters.
        if len(updates) == 2 and (timed_update is updates[0] or risk):
            previous = updates[0]
            contact = nonblank(previous["by"]) or "Unknown author"
            action += f" Earlier report from {contact}: {readable(previous['text'])}"
    else:
        action = f"Day team: verify with {reporter}. No recorded update."
    if arrival:
        action += f" Expected arrival {deadline} UTC (calculated from the report)."
    rank, label = risk if risk is not None else (len(RISK_CUES), "Appointment / deadline")
    if label == "Safety check":
        action = f"Day team: confirm guest safety and arrange follow-up. {action}"
    if label == "Guest access":
        action = f"Confirm the guest can enter. {action}"
    # Active leaks, safety and access come before service and appointments.
    return (rank, deadline or "00:00", slack_time(incident["slack_ts"])), label, action
```

#### Suggest linked IDs from source cross-references

[src/handover.py, lines 30–43](source.html?file=src%2Fhandover.py#L30) ([script](../src/handover.py#L30))

```python
def related_reports(incidents):
    """Suggest links when an explicit cross-reference and shared unit support them."""
    links = {incident["id"]: set() for incident in incidents}
    for incident in incidents:
        unit = UNIT.search(incident["text"])
        if not unit or not any(RELATED_REPORT.search(update["text"]) for update in incident["updates"]):
            continue
        for other in incidents:
            other_unit = UNIT.search(other["text"])
            if (other is not incident and other["channel"] == incident["channel"]
                    and other_unit and other_unit.group() == unit.group()):
                links[incident["id"]].add(other["id"])
                links[other["id"]].add(incident["id"])
    return links
```

**Relevant tests**

- [Verify city groups and real operational deadlines, tests/test_handover.py:17](source.html?file=tests%2Ftest_handover.py#L17)
- [Verify latest update ordering, tests/test_handover.py:90](source.html?file=tests%2Ftest_handover.py#L90)
- [Verify priority actions and linked IDs, tests/test_handover.py:40](source.html?file=tests%2Ftest_handover.py#L40)
- [Verify supplied and unknown cutoffs, tests/test_handover.py:58](source.html?file=tests%2Ftest_handover.py#L58)
- [Verify empty handover, tests/test_handover.py:72](source.html?file=tests%2Ftest_handover.py#L72)
- [Verify handover and replay on the independent dataset, tests/test_synthetic.py:119](source.html?file=tests%2Ftest_synthetic.py#L119)

### Poller health check

Examine only Slack poll events visible at the scenario cutoff. A full successful poll is a heartbeat, including zero messages. Outstanding errors take priority over a missing or stale heartbeat, independently of page uptime.

**Files used**

- [data/lighthouse/lighthouse.log](source.html?file=data%2Flighthouse%2Flighthouse.log#L1) ([file](../data/lighthouse/lighthouse.log)). Poller log with the last successful poll at 01:00:02 and first authentication failure at 01:02:02.
- [output/health.json](source.html?file=output%2Fhealth.json#L1) ([file](../output/health.json)). Captured JSON result of the check at 07:30:05 UTC.

**Relevant Python code**

#### Extract successful polls and failures

[src/health.py, lines 25–66](source.html?file=src%2Fhealth.py#L25) ([script](../src/health.py#L25))

```python
def check_health(log, as_of, stale_after_seconds=300):
    """Report all active poll failures, with a configurable heartbeat threshold."""
    if stale_after_seconds <= 0:
        raise ValueError("Stale threshold must be positive")
    cutoff = parse_log_time(as_of)
    successes = []
    failures = []
    warnings = set()
    # Read every timestamp so malformed lines and clock skew are observable.
    for line in log.splitlines():
        if not line.strip():
            continue
        # The supplied log is an excerpt with an explicit omission marker.
        if re.fullmatch(r"\.\.\. \d+ identical lines removed \(one every \d+s\) \.\.\.", line):
            warnings.add("log_excerpt_omitted_lines")
            continue
        parts = line.split(maxsplit=2)
        if len(parts) != 3:
            warnings.add("malformed_log_line")
            continue
        raw_timestamp, level, detail = parts
        try:
            timestamp = parse_log_time(raw_timestamp)
        except ValueError:
            warnings.add("malformed_log_line")
            continue
        if timestamp > cutoff:
            warnings.add("future_log_line")
            continue

        # A successful poll may have zero messages; HTTP uptime is unrelated to ingestion.
        if level == "INFO" and detail.startswith("poll ok"):
            channel_count = re.search(r"\bchannels=(\d+)\b", detail)
            if channel_count and int(channel_count[1]) == len(CHANNELS):
                successes.append(timestamp)
            else:
                failures.append((timestamp, f"Incomplete poll: {detail}", "partial_poll"))
        elif level == "ERROR" and (
            "Slack API error" in detail or "poll failed" in detail or "poll skipped" in detail
        ):
            reason = "slack_auth_failure" if "invalid_auth" in detail else "slack_api_failure"
            failures.append((timestamp, detail, reason))
```

#### Select outstanding errors and detect stale polls

[src/health.py, lines 70–102](source.html?file=src%2Fhealth.py#L70) ([script](../src/health.py#L70))

```python
    last_success = max(successes, default=None)
    outstanding_errors = sorted(
        (timestamp, detail, reason) for timestamp, detail, reason in failures
        if last_success is None or timestamp >= last_success
    )
    reasons = {reason for _, _, reason in outstanding_errors}
    if last_success is None:
        reasons.add("no_successful_poll")
    elif cutoff - last_success >= timedelta(seconds=stale_after_seconds):
        reasons.add("stale_successful_poll")

    result = {
        "as_of": utc_text(cutoff),
        "last_successful_poll": utc_text(last_success),
        "reasons": sorted(reasons),
        "warnings": sorted(warnings),
    }
    # Keep the existing primary alert field for consumers of the original report.
    if outstanding_errors:
        first_failure, detail, _ = outstanding_errors[0]
        result.update(
            healthy=False,
            alert="poll_error",
            first_failure_at=utc_text(first_failure),
            detail=detail,
        )
    elif last_success is None:
        result.update(healthy=False, alert="no_successful_poll")
    elif "stale_successful_poll" in reasons:
        result.update(healthy=False, alert="stale_poll")
    else:
        result.update(healthy=True, alert=None)
    return result
```

#### Return the health-check exit status

[src/lighthouse.py, lines 494–499](source.html?file=src%2Flighthouse.py#L494) ([script](../src/lighthouse.py#L494))

```python
        if args.command == "check":
            as_of = args.as_of or datetime.now(timezone.utc).isoformat()
            result = check_health(args.log.read_text(encoding="utf-8"), as_of, args.stale_after_seconds)
            # A nonzero status is the alert stub, suitable for a scheduled check.
            print(json.dumps(result, indent=2))
            return 0 if result["healthy"] else 1
```

**Relevant tests**

- [Verify the actual outage and first failure time, tests/test_health.py:18](source.html?file=tests%2Ftest_health.py#L18)
- [Verify quiet polling and the five-minute boundary, tests/test_health.py:35](source.html?file=tests%2Ftest_health.py#L35)
- [Verify the CLI exit codes, tests/test_health.py:90](source.html?file=tests%2Ftest_health.py#L90)
- [Verify independent health checkpoints, tests/test_synthetic.py:173](source.html?file=tests%2Ftest_synthetic.py#L173)
- [Verify frozen-time P0 and P1 monitoring fixtures, tests/test_better_stays.py:286](source.html?file=tests%2Ftest_better_stays.py#L286)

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
assert len(audit["outstanding_reviews"]) == 4
print(statuses, audit["counts"], audit["skip_reasons"])
PY
```

**Expected result.** 20 incident records split evenly between open and resolved, 37 missed events accounted for, and seven status changes. In the audit view, filter Needs review or Skipped and follow an exact Slack source link.

### 4. Read the day-team handover

```bash
cat output/interview/handover.md
```

**Expected result.** 07:30 UTC cutoff and 10 open records (Lisbon 6, Porto 3, Seville 1). Priority actions come first. Confirm the Chiado guest’s 07:45 arrival and the Porto 2.14 and 3.14 calls before 09:00, plumber booking, Lisbon cleaning at 08:00 and the revised oven appointment.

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
assert len(audit["outstanding_reviews"]) == 4
print(audit["counts"], audit["skip_reasons"])
PY
```

**Expected result.** Both comparisons exit 0 and print their confirmation. The repeated audit has 49 skips, including 46 already represented, zero status changes and four outstanding board review flags.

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

**Expected result.** All eight synthetic tests pass, including rejection of an ambiguous new reply, reviewed-export recovery, handover, health transitions, ambiguous resolution and empty inputs.

### 8. Exercise empty message, author and thread cases

```bash
python3 -m unittest discover -s tests -p test_empty_inputs.py -v
```

**Expected result.** Seven tests. Valid empty messages and authors are recovered with clear placeholders, malformed supplied parents are skipped and audited, and the optional Node.js test rebuilds both dashboard artifacts.

### 9. Run the automated suite and verify source integrity

```bash
python3 tests/better_stays_test_fixtures/verify_pack.py
python3 -m pytest -q tests/test_better_stays.py -k 01_real_pack
python3 -m pytest -q tests/test_better_stays.py -k P0
python3 -m pytest -q tests/test_better_stays.py -k P1
python3 -m pytest -q
git diff --exit-code -- data
```

**Expected result.** All 137 test cases pass (from 59 test definitions). git diff prints no changes to the tracked fictional input fixtures. During a live code or test change, rerun the relevant focused module, refresh the source guide with node dashboard/refresh_guide.mjs (and the data snapshot if results changed), then rerun the full suite.

### 10. Refresh the optional review snapshot when source code or outputs change

```bash
python3 src/lighthouse.py recover
python3 src/lighthouse.py recover --board output/board.json --output-dir output/rerun
python3 src/lighthouse.py check --as-of 2026-12-07T07:30:05Z > output/health.json
node dashboard/refresh_snapshot.mjs
node dashboard/refresh_guide.mjs
```

**Expected result.** The health command exits 1 intentionally. The two optional Node.js scripts rebuild the static dashboard data and the exact code/line references. Reopen dashboard/index.html in your browser. The browser itself stays read-only and offline.

