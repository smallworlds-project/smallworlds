"""Report a finished timer run to healthchecks.io. Runs as ExecStopPost.

A healthchecks.io check alerts when a run reports failure and when no run
reports at all, which covers a NAS that is off, asleep or offline. The base URL
(https://hc-ping.com/<ping-key>) is read from ~/.config/ring1-backup/heartbeat.
Each unit instance pings its own check by slug, e.g. ring1-backup-pull.

This script never fails the unit. A missing configuration or an unreachable
service is written to the journal, and the missing pings raise the alert.
"""

import os
import re
import sys
import time
import urllib.request

from siteconfig import CONFIG, private

SLUG = re.compile(r"[a-z0-9_-]+")


def target(base, check, result):
    """Return the ping URL for a check and the systemd SERVICE_RESULT."""
    if not base.startswith("https://") or re.search(r"\s", base):
        raise ValueError("Heartbeat URL must be a single https:// address")
    if not SLUG.fullmatch(check):
        raise ValueError("Check names use lowercase letters, digits, - and _")
    url = base.rstrip("/") + "/" + check
    return url if result == "success" else url + "/fail"


def report(
    check,
    env=os.environ,
    config=CONFIG,
    opener=urllib.request.urlopen,
    tries=3,
    pause=5,
):
    path = config / "heartbeat"
    if not path.exists():
        print("No heartbeat configured; failures alert nobody", file=sys.stderr)
        return False
    result = env.get("SERVICE_RESULT", "unknown")
    try:
        url = target(private(path).decode(), check, result)
    except (OSError, RuntimeError, UnicodeError, ValueError) as error:
        print("Heartbeat not sent:", error, file=sys.stderr)
        return False
    # Result codes only: object names and paths are private.
    body = "result={} code={} status={}".format(
        result, env.get("EXIT_CODE", "-"), env.get("EXIT_STATUS", "-")
    ).encode()
    for attempt in range(tries):
        try:
            with opener(urllib.request.Request(url, data=body), timeout=10):
                return True
        except OSError as error:
            print("Heartbeat attempt", attempt + 1, "failed:", error, file=sys.stderr)
            if attempt + 1 < tries:
                time.sleep(pause)
    return False


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: heartbeat.py CHECK")
    report(sys.argv[1])
