"""Detect failed or stale Slack polling independently of page uptime."""

from datetime import datetime, timedelta, timezone
import re

from .records import CHANNELS


# Independent poller health check.


def parse_log_time(value):
    # Require explicit time zones and normalize to UTC before comparing log timestamps.
    timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if timestamp.tzinfo is None:
        raise ValueError("Health check requires a timestamp with a time zone")
    return timestamp.astimezone(timezone.utc)


def utc_text(timestamp):
    # Format optional times for the JSON alert; None becomes JSON null.
    return timestamp.isoformat().replace("+00:00", "Z") if timestamp is not None else None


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

    # A full successful poll clears earlier errors. Preserve the earliest outstanding
    # failure for alerting, even when subsequent polls report the same problem.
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
