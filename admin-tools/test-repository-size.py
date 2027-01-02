#!/usr/bin/env python3
"""The repository stays small: every cluster downloads all of it, many times.

Run: python3 admin-tools/test-repository-size.py

An overlay names one directory of this repository per application, and Kustomize
fetches the whole tree for each of them (`git fetch --depth=1`). When it held the
explainer videos, one full refresh of a cluster was about 1 GB, and after a
restart the fetches ran into Argo CD's time limit.

Shrink a screenshot before adding it (256 colours are enough for a page), and
keep recordings, video sources and builds in a repository of their own.
"""
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOTAL_LIMIT = 15_000_000
FILE_LIMIT = 400_000
# Larger than the limit, and here to stay.
ALLOWED = {
    "logos/smallworlds_icon.png",
    "logos/smallworlds_icon2.png",
    "screenshots/screen_photos.png",  # a photograph: 256 colours show in it
    "screenshots/screen_meet.png",
}


def tracked():
    names = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], check=True,
                           capture_output=True, text=True).stdout.split("\0")
    return {name: (ROOT / name).lstat().st_size for name in names if name and (ROOT / name).is_file()}


class RepositorySize(unittest.TestCase):
    def test_no_large_file(self):
        large = {name: size for name, size in tracked().items() if size > FILE_LIMIT and name not in ALLOWED}
        self.assertEqual(large, {}, f"larger than {FILE_LIMIT} bytes")

    def test_total(self):
        self.assertLess(sum(tracked().values()), TOTAL_LIMIT)

    def test_exceptions_are_needed(self):
        sizes = tracked()
        self.assertEqual({name for name in ALLOWED if sizes.get(name, 0) <= FILE_LIMIT}, set())


if __name__ == "__main__":
    unittest.main()
