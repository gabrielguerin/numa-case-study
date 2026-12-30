from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import unittest

from src.lighthouse import check_health, main


LOG = Path(__file__).resolve().parents[1] / "data" / "lighthouse" / "lighthouse.log"


class HealthTests(unittest.TestCase):
    def test_fixture_alerts_at_first_error_and_ignores_http_uptime(self):
        log = LOG.read_text(encoding="utf-8")
        before = check_health(log, "2026-12-07T01:00:03Z")
        self.assertTrue(before["healthy"])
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
        log = "2026-12-07T07:00:00Z INFO poll ok channels=3 new=0"
        healthy = check_health(log, "2026-12-07T07:04:59Z")
        self.assertTrue(healthy["healthy"])
        stale = check_health(log, "2026-12-07T07:05:00Z")
        self.assertFalse(stale["healthy"])
        self.assertEqual(stale["alert"], "stale_poll")

    def test_full_success_clears_error_but_partial_poll_does_not(self):
        log = "\n".join([
            "2026-12-07T07:00:00Z INFO poll ok channels=3 new=0",
            "2026-12-07T07:02:00Z ERROR Slack API error: invalid_auth",
            "2026-12-07T07:04:00Z INFO poll ok channels=2 new=1",
            "2026-12-07T07:06:00Z INFO poll ok channels=3 new=0",
        ])
        self.assertFalse(check_health(log, "2026-12-07T07:04:01Z")["healthy"])
        self.assertTrue(check_health(log, "2026-12-07T07:06:01Z")["healthy"])

    def test_http_success_without_a_poll_is_unhealthy(self):
        log = "2026-12-07T07:30:05Z INFO uptime check: GET /board 200 OK (page loads)"
        result = check_health(log, "2026-12-07T07:30:05Z")
        self.assertFalse(result["healthy"])
        self.assertEqual(result["alert"], "no_successful_poll")

    def test_command_exit_code_and_alert_output(self):
        with redirect_stdout(StringIO()) as output:
            exit_code = main(["check", "--log", str(LOG), "--as-of", "2026-12-07T01:02:02Z"])
        self.assertEqual(exit_code, 1)
        self.assertFalse(json.loads(output.getvalue())["healthy"])
        with redirect_stdout(StringIO()) as output:
            exit_code = main(["check", "--log", str(LOG), "--as-of", "2026-12-07T01:00:03Z"])
        self.assertEqual(exit_code, 0)
        self.assertTrue(json.loads(output.getvalue())["healthy"])


if __name__ == "__main__":
    unittest.main()
