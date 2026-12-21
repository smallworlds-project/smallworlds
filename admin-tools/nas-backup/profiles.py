"""Run every application except Gallery, each on its own, recording individual failures.

Keycloak and Velero run on every installation. The applications in OPTIONAL
(Nextcloud, Forgejo, Stalwart) are discovered: copied once their data exists.
"""

import argparse
import subprocess
import sys
from pathlib import Path

from backup import CONFIG, OPTIONAL, PROFILES, STATE, private, require


def scheduled(config=CONFIG):
    apps = [app for app in PROFILES if app != "gallery" and app not in OPTIONAL]
    path = config / "enabled-apps"
    if path.exists() or path.is_symlink():
        selected = private(path).decode().split()
        require(set(selected) <= OPTIONAL.keys(), "Unknown optional backup profile")
        apps.extend(dict.fromkeys(selected))
    return apps


def jobs(mode, apps, state=STATE):
    if mode != "hourly":
        for app in apps:
            if app not in OPTIONAL:
                yield app, mode
    for app in OPTIONAL:
        if mode == "hourly" and app != "stalwart":
            continue
        if mode in ("hourly", "pull"):
            yield app, "pull" if app in apps else "discover"
        elif app in apps or (state / (app + ".enrolled")).exists():
            yield app, mode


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
    for app, mode in jobs(args.mode, apps):
        result = subprocess.run(
            [
                sys.executable,
                "-Bu",
                str(Path(__file__).with_name("backup.py")),
                mode,
                "--app",
                app,
            ]
        )
        if result.returncode:
            failed.append(app)
    if failed:
        sys.exit("Failed backups: " + ", ".join(failed))
