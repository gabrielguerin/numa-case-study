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

    # A full successful poll clears earlier errors. Report each current failure
    # category alongside the earliest outstanding failure for the scheduler.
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
