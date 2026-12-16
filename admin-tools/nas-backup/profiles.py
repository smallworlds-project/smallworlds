"""Run each auxiliary app separately, recording individual failures."""

import argparse
import subprocess
import sys
from pathlib import Path

from backup import CONFIG, OPTIONAL, PROFILES, private, require


def scheduled(config=CONFIG):
    apps = [app for app in PROFILES if app != "gallery" and app not in OPTIONAL]
    path = config / "enabled-apps"
    if path.exists() or path.is_symlink():
        selected = private(path).decode().split()
        require(set(selected) <= OPTIONAL.keys(), "Unknown optional backup profile")
        apps.extend(dict.fromkeys(selected))
    return apps


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["pull", "sample", "full", "hourly"])
    args = parser.parse_args()
    failed = []
    try:
        apps = scheduled()
    except (OSError, RuntimeError, UnicodeError) as error:
        print("Check enabled-apps:", type(error).__name__, file=sys.stderr)
        failed.append("enabled-apps")
        apps = [a for a in PROFILES if a not in OPTIONAL and a != "gallery"]
    if args.mode == "hourly":
        apps = [app for app in apps if app == "stalwart"]
    for app in apps:
        result = subprocess.run(
            [
                sys.executable,
                "-Bu",
                str(Path(__file__).with_name("backup.py")),
                "pull" if args.mode == "hourly" else args.mode,
                "--app",
                app,
            ]
        )
        if result.returncode:
            failed.append(app)
    if failed:
        sys.exit("Failed backups: " + ", ".join(failed))
