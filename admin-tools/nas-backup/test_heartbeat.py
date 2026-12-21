import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

import heartbeat as h

BASE = "https://hc-ping.com/abcdefghijklmnopqrstuv"


class Recorder:
    def __init__(self, failures=0):
        self.requests = []
        self.failures = failures

    def __call__(self, request, timeout):
        self.requests.append((request.full_url, request.data, timeout))
        if self.failures:
            self.failures -= 1
            raise OSError("unreachable")
        return contextlib.nullcontext()


class Heartbeat(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.config = Path(tmp.name)

    def write(self, content, mode=0o600):
        path = self.config / "heartbeat"
        path.write_text(content)
        os.chmod(path, mode)

    def run_report(self, env, opener, **kw):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            sent = h.report(
                "ring1-backup-pull", env, self.config, opener, pause=0, **kw
            )
        return sent, err.getvalue()

    def test_success_pings_the_check(self):
        self.write(BASE + "/\n")
        rec = Recorder()
        sent, _ = self.run_report(
            {"SERVICE_RESULT": "success", "EXIT_CODE": "exited", "EXIT_STATUS": "0"},
            rec,
        )
        self.assertTrue(sent)
        self.assertEqual(rec.requests[0][0], BASE + "/ring1-backup-pull")
        self.assertEqual(rec.requests[0][1], b"result=success code=exited status=0")

    def test_failure_and_timeout_ping_fail(self):
        self.write(BASE)
        for result in ("exit-code", "timeout", "signal", "core-dump"):
            rec = Recorder()
            self.run_report({"SERVICE_RESULT": result}, rec)
            self.assertEqual(rec.requests[0][0], BASE + "/ring1-backup-pull/fail")

    def test_missing_result_counts_as_failure(self):
        self.write(BASE)
        rec = Recorder()
        self.run_report({}, rec)
        self.assertTrue(rec.requests[0][0].endswith("/fail"))

    def test_unconfigured_sends_nothing(self):
        rec = Recorder()
        sent, err = self.run_report({"SERVICE_RESULT": "success"}, rec)
        self.assertFalse(sent)
        self.assertEqual(rec.requests, [])
        self.assertIn("No heartbeat configured", err)

    def test_unsafe_permissions_send_nothing(self):
        self.write(BASE, 0o644)
        rec = Recorder()
        sent, err = self.run_report({"SERVICE_RESULT": "success"}, rec)
        self.assertFalse(sent)
        self.assertEqual(rec.requests, [])
        self.assertIn("Unsafe credential permissions", err)

    def test_plain_http_refused(self):
        self.write("http://hc-ping.com/key")
        rec = Recorder()
        sent, _ = self.run_report({"SERVICE_RESULT": "success"}, rec)
        self.assertFalse(sent)
        self.assertEqual(rec.requests, [])

    def test_retries_then_gives_up_quietly(self):
        self.write(BASE)
        rec = Recorder(failures=2)
        sent, err = self.run_report({"SERVICE_RESULT": "success"}, rec)
        self.assertTrue(sent)
        self.assertEqual(len(rec.requests), 3)
        rec = Recorder(failures=5)
        sent, err = self.run_report({"SERVICE_RESULT": "success"}, rec)
        self.assertFalse(sent)
        self.assertEqual(len(rec.requests), 3)
        self.assertIn("attempt 3 failed", err)

    def test_check_names(self):
        with self.assertRaises(ValueError):
            h.target(BASE, "ring1-backup@pull", "success")
        self.assertEqual(
            h.target(BASE, "ring1-apps-hourly", "success"), BASE + "/ring1-apps-hourly"
        )


if __name__ == "__main__":
    unittest.main()
