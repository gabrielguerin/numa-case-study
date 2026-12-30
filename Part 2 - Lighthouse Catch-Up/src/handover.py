"""Render a source-backed morning action list and open incident context."""

from datetime import datetime, timedelta
import re

from .records import POSSIBLE_REOPEN, RELATED_REPORT, nonblank, slack_time


# These are operational cues for the shift lead, not inferred incident status.
RISK_CUES = (
    ("Active leak", r"\b(?:water leak|water is leaking|flooding)\b"),
    ("Safety check", r"\b(?:smoke alarm|fire alarm|smoke|fire)\b"),
    ("Guest access", r"\b(?:locked out|can't find the key|cannot find the key|can't get in)\b"),
    ("Essential service", r"\b(?:no hot water|heating is broken|no heating)\b"),
)
CLOCK_TIME = re.compile(r"\b(?:[01]\d|2[0-3]):[0-5]\d\b")
ARRIVAL = re.compile(r"\barriving in (\d+) minutes?\b", re.IGNORECASE)
UNIT = re.compile(r"\b\d+\.\d+\b")


def readable(text):
    """Keep even empty or multiline Slack messages readable in a Markdown bullet."""
    return " ".join(text.split()) or "(No message text)"


def recent_updates(incident):
    return sorted(incident["updates"], key=lambda update: slack_time(update["slack_ts"]))[-2:]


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
