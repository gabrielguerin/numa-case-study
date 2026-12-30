/* The browser reads the bundled snapshot only. Controls filter or switch visual views. */
const snapshot = window.lighthouseSnapshot;
const byId = (id) => document.getElementById(id);
let boardVersion = 'recovered';

const ACTION_LABELS = {
  add_incident: 'Added incident',
  add_update: 'Added update',
  edit_incident: 'Edited incident',
  edit_update: 'Edited update',
  skip: 'Skipped',
};
const REASON_LABELS = {
  new_root: 'New incident root', thread_reply: 'Thread reply',
  already_present: 'Already represented', channel_membership: 'Channel membership',
  standup_reminder: 'Standup reminder', orphan_reply: 'Missing thread parent',
  invalid_thread_parent: 'Invalid thread parent',
  conflicting_thread: 'Conflicting thread', conflicting_or_stale_text: 'Conflicting or stale text',
  newer_slack_edit: 'Newer Slack edit', unsupported_event_type: 'Unsupported event type',
  unsupported_message_subtype: 'Unsupported message subtype',
};

// Construct elements with textContent so source message text is never interpreted as HTML.
function element(tag, className = '', text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function setText(id, text) { byId(id).textContent = text; }
function city(channel) { return channel.replace(/^incidents-/, '').replace(/^./, (letter) => letter.toUpperCase()); }
function label(value, mapping = {}) { return mapping[value] || String(value).replaceAll('_', ' '); }
// Distinguish an empty message that exists from an incident without any replies.
function displayValue(value, fallback) { return typeof value === 'string' && value.trim() ? value : fallback; }
function messageText(value) { return displayValue(value, '(No message text)'); }
function authorText(value) { return displayValue(value, 'Unknown author'); }
function formatTime(value, includeSeconds = false) {
  if (!value) return 'Unavailable';
  return new Intl.DateTimeFormat('en-GB', {
    day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit',
    ...(includeSeconds ? { second: '2-digit' } : {}), timeZone: 'UTC', hourCycle: 'h23',
  }).format(new Date(value));
}
function slackTime(value) { return new Date(Number(value.split('.')[0]) * 1000).toISOString(); }
function badge(text, variant) {
  const colors = {
    open: 'badge-open', resolved: 'bg-green-100 text-green-800',
    blue: 'bg-blue-100 text-blue-800', gray: 'bg-gray-100 text-gray-800',
    danger: 'bg-red-100 text-red-800',
  };
  return element('span', `badge ${colors[variant] || colors.gray}`, text);
}
function changeBadge(id, text, variant) {
  const node = byId(id);
  const replacement = badge(text, variant);
  replacement.id = id;
  node.replaceWith(replacement);
}
function openCount(board) { return board.incidents.filter((record) => record.status === 'open').length; }
function latestUpdate(record) { return record.updates.at(-1); }

// Line links open the captured local source viewer without making network requests.
function sourceLineLink(location, text) {
  if (!location) return null;
  const link = element('a', 'source-line-link', `${text} · L${location.line}`);
  link.href = `source.html?file=${encodeURIComponent(location.file)}#L${location.line}`;
  link.target = '_blank';
  link.rel = 'noopener';
  return link;
}

function slackSourceLink(channel, timestamp, text = 'Slack source') {
  return sourceLineLink(window.lighthouseTrace?.locations.events[`${channel}:${timestamp}`], text);
}

function renderOverview() {
  const originalTotal = snapshot.original.incidents.length;
  const recoveredTotal = snapshot.recovered.incidents.length;
  const opened = openCount(snapshot.recovered);
  const { counts, skip_reasons: skipped, input_events: total } = snapshot.audit;
  const applied = (counts.add_incident || 0) + (counts.add_update || 0);
  const missed = total - (skipped.already_present || 0);
  setText('original-total', originalTotal);
  setText('original-open', `${openCount(snapshot.original)} open before recovery`);
  setText('recovered-total', recoveredTotal);
  setText('added-incidents', `+${counts.add_incident || 0} incident records`);
  setText('open-total', opened);
  setText('resolved-total', `${recoveredTotal - opened} resolved`);
  setText('missed-total', missed);
  setText('recovered-events', `${applied} applied · ${missed - applied} skipped`);
  setText('original-button-count', originalTotal);
  setText('recovered-button-count', recoveredTotal);
  const health = snapshot.health;
  changeBadge('health-badge', health.healthy ? 'Healthy' : 'Failure detected', health.healthy ? 'resolved' : 'danger');
  const alertLabel = health.detail?.includes('invalid_auth') ? 'invalid_auth' : label(health.alert || 'Unhealthy');
  setText('health-overview', health.healthy ? 'Full successful poll recorded.' : `First error ${formatTime(health.first_failure_at || health.as_of, true)} UTC · ${alertLabel}`);
  const repeated = snapshot.repeat;
  const verified = repeated.board_identical && repeated.handover_identical && repeated.status_changes.length === 0;
  changeBadge('repeat-badge', verified ? 'Verified' : 'Review required', verified ? 'resolved' : 'open');
  setText('repeat-overview', `${repeated.counts.skip || 0} skipped · board ${repeated.board_identical ? 'identical' : 'changed'} · handover ${repeated.handover_identical ? 'identical' : 'changed'}`);
}

// View original or recovered records without altering either data set.
function setBoard(version) {
  boardVersion = version;
  byId('show-original').setAttribute('aria-pressed', String(version === 'original'));
  byId('show-recovered').setAttribute('aria-pressed', String(version === 'recovered'));
  renderBoard();
}

function threadDetails(record) {
  const details = element('details', 'thread');
  details.append(element('summary', '', `View details (${record.updates.length} ${record.updates.length === 1 ? 'update' : 'updates'})`));
  const body = element('div', 'thread-body');
  body.append(element('p', '', `Reported by ${authorText(record.reported_by)} · ${formatTime(record.reported_at)} UTC`));
  const boardLink = sourceLineLink(window.lighthouseTrace?.locations[boardVersion]?.[record.id], 'Board record');
  const rootLink = slackSourceLink(record.channel, record.slack_ts, 'Slack root');
  if (boardLink) body.append(boardLink);
  if (rootLink) body.append(rootLink);
  const list = element('ul', 'thread-list');
  for (const update of record.updates) {
    const item = element('li');
    item.append(element('span', 'update-meta', `${authorText(update.by)} · ${formatTime(update.at, true)} UTC`));
    item.append(element('p', '', messageText(update.text)));
    const link = slackSourceLink(record.channel, update.slack_ts, 'Slack reply');
    if (link) item.append(link);
    list.append(item);
  }
  if (!record.updates.length) list.append(element('li', '', 'No thread update recorded.'));
  body.append(list);
  details.append(body);
  return details;
}

function incidentRow(record) {
  const row = element('tr');
  const id = element('th', 'id-cell', record.id);
  id.scope = 'row';
  const issue = element('td', 'issue-cell');
  issue.append(element('p', 'issue-text', messageText(record.text)), threadDetails(record));
  const status = element('td');
  status.append(badge(label(record.status).replace(/^./, (letter) => letter.toUpperCase()), record.status));
  const latest = element('td', 'latest-cell');
  const update = latestUpdate(record);
  latest.append(element('p', '', update ? messageText(update.text) : 'No update recorded'));
  if (update) latest.append(element('span', 'update-meta', `${authorText(update.by)} · ${formatTime(update.at)} UTC`));
  row.append(id, element('td', 'city-cell', city(record.channel)), issue, status, latest);
  return row;
}

function emptyRow(message) {
  const row = element('tr');
  const cell = element('td', 'empty-table', message);
  cell.colSpan = 5;
  row.append(cell);
  return row;
}

function renderBoard() {
  const board = snapshot[boardVersion];
  const query = byId('incident-search').value.trim().toLowerCase();
  const selectedCity = byId('incident-city').value;
  const selectedStatus = byId('incident-status').value;
  const records = board.incidents.filter((record) => {
    const searchable = [record.id, record.channel, messageText(record.text), authorText(record.reported_by),
      ...record.updates.flatMap((update) => [messageText(update.text), authorText(update.by)])].join(' ').toLowerCase();
    return (selectedCity === 'all' || record.channel === selectedCity)
      && (selectedStatus === 'all' || record.status === selectedStatus)
      && (!query || searchable.includes(query));
  });
  setText('board-description', `${boardVersion === 'original' ? 'Original' : 'Recovered'} snapshot · ${board.incidents.length} incident records`);
  setText('incident-count', `Showing ${records.length} of ${board.incidents.length} incident records`);
  const rows = byId('incident-rows');
  rows.replaceChildren(...(records.length ? records.map(incidentRow) : [emptyRow('No incidents match these filters.')]));
}

function appendDefinition(list, title, value) {
  list.append(element('dt', '', title), element('dd', '', value));
}

function renderAuditSummary() {
  const audit = snapshot.audit;
  setText('audit-description', `${audit.input_events} export records reconciled · ${audit.status_changes.length} status transitions`);
  const summary = byId('audit-summary');
  for (const [title, value] of [
    ['Added incidents', audit.counts.add_incident || 0], ['Added updates', audit.counts.add_update || 0],
    ['Skipped records', audit.counts.skip || 0], ['Status changes', audit.status_changes.length],
  ]) {
    const item = element('div', 'audit-stat');
    item.append(element('strong', '', value), element('span', '', title));
    summary.append(item);
  }
  for (const [reason, count] of Object.entries(audit.skip_reasons)) appendDefinition(byId('skip-reasons'), label(reason, REASON_LABELS), count);
  const repeated = snapshot.repeat;
  for (const [title, value] of [
    ['Skipped on rerun', repeated.counts.skip || 0], ['Status changes', repeated.status_changes.length],
    ['Outstanding board reviews', repeated.outstanding_reviews.length],
    ['Board identical', repeated.board_identical ? 'Yes' : 'No'], ['Handover identical', repeated.handover_identical ? 'Yes' : 'No'],
  ]) appendDefinition(byId('repeat-details'), title, value);
  for (const change of audit.status_changes) {
    const before = change.before.resolved_at || change.before.status;
    const after = change.after.resolved_at || change.after.status;
    byId('status-changes').append(element('li', '', `${change.incident_id}: ${before} → ${after}`));
  }
  // Retained board review flags can remain even when a newer export omits the original event.
  setText('outstanding-review-title', `Outstanding board reviews (${audit.outstanding_reviews.length})`);
  for (const review of audit.outstanding_reviews) {
    const item = element('li', '', `${review.incident_id}: ${review.review.join(' ')} ${messageText(review.text)}`);
    const link = slackSourceLink(review.channel, review.slack_ts, 'Slack source') ||
      sourceLineLink(window.lighthouseTrace.locations.recovered[review.incident_id], 'Board record');
    if (link) item.append(link);
    byId('outstanding-reviews').append(item);
  }
}

function auditRow(event) {
  const row = element('tr');
  const action = element('td');
  action.append(badge(label(event.action, ACTION_LABELS), event.action === 'skip' ? 'gray' : 'blue'));
  const reason = element('td');
  reason.append(element('p', '', label(event.reason, REASON_LABELS)));
  const sourceLink = slackSourceLink(event.channel, event.slack_ts, 'Source event');
  if (sourceLink) reason.append(sourceLink);
  if (event.review?.length) for (const review of event.review) reason.append(element('p', 'audit-review', review));
  // Show fields that exist even when their values are blank or invalid.
  const detailFields = [
    ['parent_slack_ts', 'Thread parent'], ['board_parent_slack_ts', 'Board parent'],
    ['author', 'Author'], ['text', 'Source message'], ['board_text', 'Board text'],
    ['export_text', 'Export text'], ['previous_text', 'Previous text'], ['corrected_text', 'Corrected text'],
  ].filter(([field]) => Object.hasOwn(event, field));
  if (detailFields.length) {
    const details = element('details', 'thread');
    details.append(element('summary', '', 'Event details'));
    const body = element('div', 'thread-body');
    for (const [field, title] of detailFields) {
      let value = event[field];
      if (field === 'parent_slack_ts' && event.reason === 'invalid_thread_parent') value = JSON.stringify(value);
      else if (field === 'author') value = authorText(value);
      else if (field.endsWith('text')) value = messageText(value);
      body.append(element('p', '', `${title}: ${value}`));
    }
    details.append(body);
    reason.append(details);
  }
  row.append(element('td', '', formatTime(slackTime(event.slack_ts), true)), element('td', 'city-cell', city(event.channel)), action,
    element('td', 'id-cell', event.incident_id || 'N/A'), reason);
  return row;
}

function renderAudit() {
  const action = byId('audit-action').value;
  const query = byId('audit-search').value.trim().toLowerCase();
  const events = snapshot.audit.events.filter((event) => {
    const matchesAction = action === 'all' || event.action === action || (action === 'review' && event.review?.length);
    const searchable = `${JSON.stringify(event)} ${label(event.reason, REASON_LABELS)} ${label(event.action, ACTION_LABELS)}`.toLowerCase();
    return matchesAction && (!query || searchable.includes(query));
  });
  setText('audit-count', `Showing ${events.length} of ${snapshot.audit.input_events} export records`);
  byId('audit-rows').replaceChildren(...(events.length ? events.map(auditRow) : [emptyRow('No audit records match these filters.')]));
}

// Render the original generated Markdown structure using safe native elements.
function appendHandoverText(node, text) {
  const bold = text.match(/^\*\*(.+?)\*\*(.*)$/);
  if (bold) node.append(element('strong', '', bold[1]), document.createTextNode(bold[2]));
  else node.textContent = text;
}
function renderHandover() {
  const content = byId('handover-content');
  let cityList = null;
  let updateList = null;
  for (const line of snapshot.handover.split('\n')) {
    if (!line.trim() || line.startsWith('# ')) continue;
    if (line.startsWith('## ')) {
      const group = element('section', 'handover-city');
      cityList = element('ul');
      group.append(element('h3', '', line.slice(3)), cityList);
      content.append(group);
      updateList = null;
    } else if (line.startsWith('- ') && cityList) {
      const item = element('li');
      appendHandoverText(item, line.slice(2));
      updateList = element('ul', 'handover-updates');
      item.append(updateList);
      cityList.append(item);
    } else if (line.startsWith('  - ') && updateList) {
      updateList.append(element('li', '', line.slice(4)));
    } else {
      const paragraph = element('p', 'handover-summary');
      appendHandoverText(paragraph, line);
      content.append(paragraph);
    }
  }
}

function renderHealth() {
  const health = snapshot.health;
  const content = byId('health-content');
  const alert = element('div', `health-alert${health.healthy ? ' healthy' : ''}`);
  alert.append(element('h3', '', health.healthy ? 'Polling healthy' : 'Alert: failure detected'),
    element('p', '', health.detail || label(health.alert || 'Healthy')));
  const fields = element('dl', 'health-grid');
  for (const [title, value] of [
    ['Checked as of (UTC)', formatTime(health.as_of, true)],
    ['Last successful poll (UTC)', formatTime(health.last_successful_poll, true)],
    ['First failure (UTC)', formatTime(health.first_failure_at, true)],
    ['CLI result', health.healthy ? 'Exit 0 · Healthy' : 'Exit 1 · Unhealthy'],
  ]) {
    const field = element('div');
    field.append(element('dt', '', title), element('dd', '', value));
    fields.append(field);
  }
  content.append(alert, fields);
}

// Accessible tabs: mouse, keyboard arrows, Home and End support the same views.
const tabs = Array.from(document.querySelectorAll('[data-panel]'));
function showPanel(name, focus = false) {
  for (const tab of tabs) {
    const active = tab.dataset.panel === name;
    tab.setAttribute('aria-selected', String(active));
    tab.tabIndex = active ? 0 : -1;
    byId(`panel-${tab.dataset.panel}`).hidden = !active;
    if (active && focus) tab.focus();
  }
}
for (const tab of tabs) {
  tab.addEventListener('click', () => showPanel(tab.dataset.panel));
  tab.addEventListener('keydown', (event) => {
    const index = tabs.indexOf(tab);
    const next = { ArrowRight: (index + 1) % tabs.length, ArrowLeft: (index + tabs.length - 1) % tabs.length, Home: 0, End: tabs.length - 1 }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    showPanel(tabs[next].dataset.panel, true);
  });
}
for (const button of document.querySelectorAll('[data-show-panel]')) button.addEventListener('click', () => showPanel(button.dataset.showPanel, true));

if (snapshot) {
  renderOverview();
  renderBoard();
  renderAuditSummary();
  renderAudit();
  renderHandover();
  renderHealth();
  byId('show-original').addEventListener('click', () => setBoard('original'));
  byId('show-recovered').addEventListener('click', () => setBoard('recovered'));
  for (const id of ['incident-search', 'incident-city', 'incident-status']) byId(id).addEventListener('input', renderBoard);
  for (const id of ['audit-search', 'audit-action']) byId(id).addEventListener('input', renderAudit);
} else {
  byId('load-error').hidden = false;
}
