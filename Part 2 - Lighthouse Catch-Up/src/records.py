"""Shared Slack identities, timestamps and conservative text rules."""

from datetime import datetime, timezone
from decimal import Decimal
import re


# Case-study configuration and text-matching rules.
CHANNELS = ("incidents-lisbon", "incidents-porto", "incidents-seville")
# Word boundaries prevent "unresolved" from matching "resolved".
RESOLVED_WORD = re.compile(r"\bresolved\b", re.IGNORECASE)
# Require a standalone closure or a simple, affirmative statement ending in resolved.
# Full-sentence matching excludes hedging, reported mistakes, and questions by default.
CONFIRMATION = re.compile(
    r"(?:resolved|(?:now )?(?:(?:the )?(?:issue|problem|incident)|it)"
    r"(?: is| has been|['’]s(?: been)?) resolved|"
    r"(?:the )?guest (?:confirms|says) (?:it|the issue)"
    r"(?: is| has been|['’]s(?: been)?) resolved)[.!]?",
    re.IGNORECASE,
)
# Explicit reopen language requires human confirmation of the correct status.
POSSIBLE_REOPEN = re.compile(r"\b(?:reopened|(?:problem|issue) returned)\b", re.IGNORECASE)
# Explicit references to another report help the support lead spot related incidents.
RELATED_REPORT = re.compile(
    r"\b(?:same as (?:my|our|the) (?:post|report|incident)|"
    r"see (?:my|the) (?:new |earlier )?(?:post|report|incident))\b",
    re.IGNORECASE,
)


# Slack identity, timestamps and resolution rules.


def slack_time(value):
    """Use exact Slack timestamps for ordering and reject malformed identities."""
    if not isinstance(value, str) or not re.fullmatch(r"\d+\.\d{6}", value):
        raise ValueError(f"Invalid Slack timestamp: {value!r}")
    # Decimal keeps the fractional part exact when sorting close-together events.
    return Decimal(value)


def iso_time(value):
    # The board format displays seconds; slack_ts retains the exact identity.
    return datetime.fromtimestamp(int(slack_time(value)), timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def confirms_resolution(text):
    """Accept definite resolution statements, excluding questions and prospects."""
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    # A later statement about resolution can correct an earlier one in the same reply.
    for sentence in reversed(sentences):
        if RESOLVED_WORD.search(sentence):
            return bool(CONFIRMATION.fullmatch(sentence.strip()))
    return False


def event_key(channel, timestamp):
    # The same timestamp can appear in different channels. Both fields identify an event.
    if channel not in CHANNELS:
        raise ValueError(f"Unknown incident channel: {channel!r}")
    slack_time(timestamp)
    return channel, timestamp


def nonblank(value):
    """Treat absent, non-string and whitespace-only attribution as unavailable."""
    return value if isinstance(value, str) and value.strip() else None
