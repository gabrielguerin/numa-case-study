# Tests for timely failure detection, recovery and command exit codes.

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from src.lighthouse import check_health, main


# Use the full supplied log to simulate checks at different points in time.
LOG = Path(__file__).resolve().parents[1] / "data" / "lighthouse" / "lighthouse.log"


class HealthTests(unittest.TestCase):
    def test_fixture_alerts_at_first_error_and_ignores_http_uptime(self):
        log = LOG.read_text(encoding="utf-8")
        # Later errors in the file must not affect a check before the outage.
        before = check_health(log, "2026-12-07T01:00:03Z")
        self.assertTrue(before["healthy"])
        self.assertEqual(before["last_successful_poll"], "2026-12-07T01:00:02Z")
        # Check the moment of failure, then verify the morning alert retains that timestamp.
        failure = check_health(log, "2026-12-07T01:02:02Z")
        self.assertFalse(failure["healthy"])
        self.assertEqual(failure["alert"], "poll_error")
        self.assertEqual(failure["first_failure_at"], "2026-12-07T01:02:02Z")
        self.assertIn("invalid_auth", failure["detail"])
        morning = check_health(log, "2026-12-07T07:30:05Z")
        self.assertEqual(morning["first_failure_at"], failure["first_failure_at"])
        self.assertEqual(morning["last_successful_poll"], "2026-12-07T01:00:02Z")
        self.assertFalse(morning["healthy"])

    def test_zero_message_poll_is_healthy_until_stale_threshold(self):
        # Quiet channels are normal. A successful heartbeat becomes stale at exactly five minutes.
        log = "2026-12-07T07:00:00Z INFO poll ok channels=3 new=0"
        healthy = check_health(log, "2026-12-07T07:04:59Z")
        self.assertTrue(healthy["healthy"])
        stale = check_health(log, "2026-12-07T07:05:00Z")
        self.assertFalse(stale["healthy"])
        self.assertEqual(stale["alert"], "stale_poll")

    def test_full_success_clears_error_but_partial_poll_does_not(self):
        # Simulate authentication failure, incomplete polling and finally complete recovery.
        log = "\n".join([
            "2026-12-07T07:00:00Z INFO poll ok channels=3 new=0",
            "2026-12-07T07:02:00Z ERROR Slack API error: invalid_auth",
            "2026-12-07T07:04:00Z INFO poll ok channels=2 new=1",
            "2026-12-07T07:06:00Z INFO poll ok channels=3 new=0",
        ])
        self.assertFalse(check_health(log, "2026-12-07T07:04:01Z")["healthy"])
        self.assertTrue(check_health(log, "2026-12-07T07:06:01Z")["healthy"])

    def test_http_success_without_a_poll_is_unhealthy(self):
        # A healthy web page alone cannot establish that Slack ingestion is working.
        log = "2026-12-07T07:30:05Z INFO uptime check: GET /board 200 OK (page loads)"
        result = check_health(log, "2026-12-07T07:30:05Z")
        self.assertFalse(result["healthy"])
        self.assertEqual(result["alert"], "no_successful_poll")

    def test_partial_poll_and_other_poll_errors_alert_immediately(self):
        # A partial poll must fail on its own, without a prior authentication error.
        for line in (
            "INFO poll ok channels=2 new=1",
            "INFO poll ok new=0",
            "ERROR poll failed: request timed out",
            "ERROR poll skipped: no token",
        ):
            log = f"2026-12-07T07:00:00Z INFO poll ok channels=3 new=0\n2026-12-07T07:02:00Z {line}"
            with self.subTest(line=line):
                result = check_health(log, "2026-12-07T07:02:00Z")
                self.assertFalse(result["healthy"])
                self.assertEqual(result["alert"], "poll_error")
                self.assertEqual(result["first_failure_at"], "2026-12-07T07:02:00Z")

    def test_health_cutoff_ignores_future_recovery_and_normalizes_time_zone(self):
        # A successful poll after the cutoff cannot clear an earlier failure.
        log = "\n".join([
            "2026-12-07T07:00:00Z INFO poll ok channels=3 new=0",
            "2026-12-07T07:02:00Z ERROR Slack API error: invalid_auth",
            "2026-12-07T07:04:00Z INFO poll ok channels=3 new=0",
        ])
        result = check_health(log, "2026-12-07T08:03:00+01:00")
        self.assertEqual(result["as_of"], "2026-12-07T07:03:00Z")
        self.assertEqual(result["last_successful_poll"], "2026-12-07T07:00:00Z")
        self.assertFalse(result["healthy"])
        self.assertTrue(check_health(log, "2026-12-07T08:04:00+01:00")["healthy"])

    def test_command_exit_code_and_alert_output(self):
        # Capture CLI output in memory to verify the JSON alert and scheduler-facing status.
        with redirect_stdout(StringIO()) as output:
            exit_code = main(["check", "--log", str(LOG), "--as-of", "2026-12-07T01:02:02Z"])
        self.assertEqual(exit_code, 1)
        self.assertFalse(json.loads(output.getvalue())["healthy"])
        with redirect_stdout(StringIO()) as output:
            exit_code = main(["check", "--log", str(LOG), "--as-of", "2026-12-07T01:00:03Z"])
        self.assertEqual(exit_code, 0)
        self.assertTrue(json.loads(output.getvalue())["healthy"])

    def test_command_rejects_missing_log_and_invalid_times(self):
        # Invalid inputs return execution error 2, distinct from a detected outage.
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.log"
            cases = [
                (["--log", str(missing)], "No such file"),
                (["--log", str(LOG), "--as-of", "2026-12-07T07:30:05"], "time zone"),
            ]
            for arguments, detail in cases:
                with self.subTest(arguments=arguments), redirect_stderr(StringIO()) as error:
                    self.assertEqual(main(["check", *arguments]), 2)
                    self.assertIn(detail, error.getvalue())


if __name__ == "__main__":
    # Also allow direct execution of this test module.
    unittest.main()
