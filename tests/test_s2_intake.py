"""Packet s2-intake: `agentik spec intake`, the delta, and `agentik spec status --check`.

Every run of the verbs is a child process in a temp home, inside a git repository the test
makes under its temp folder, with the user's git configuration switched off; no test reads
this repository's own configuration or a requirements folder outside its temp folder.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES = os.path.join(ROOT, "tests", "fixtures", "requirements")
DESK = os.path.join(FIXTURES, "desk")
REQLINT = os.path.join(ROOT, "plugin", "lib", "reqlint.py")
LAUNCHER = os.path.join(ROOT, "plugin", "bin", "agentik-spec")
FLOOR = "/usr/bin/python3"
INTERPRETERS = [sys.executable] + ([FLOOR] if os.access(FLOOR, os.X_OK)
                                   and os.path.realpath(FLOOR) != os.path.realpath(sys.executable)
                                   else [])
DATE = "2026-12-01"


def module():
    """reqlint.py imported from beside the package."""
    if os.path.dirname(REQLINT) not in sys.path:
        sys.path.insert(0, os.path.dirname(REQLINT))
    import reqlint
    return reqlint


def desk(n):
    with open(os.path.join(DESK, "%d.md" % n), "rb") as fh:
        return fh.read()


class Temp(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="spec-intake-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.env = {"HOME": self.home, "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
                    "AGENTIK_PYTHON": sys.executable, "TMPDIR": self.tmp,
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                    "AGENTIK_SPEC_DATE": DATE}

    def write(self, path, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        return path


class TheReqlintFixes(Temp):
    """The parse the intake builds on: a linear clause build, a quality on its normal form,
    and the front matter read alone."""

    def test_a_sentence_of_2_mb_in_one_clause_of_comma_pieces_ends_inside_2_s(self):
        text = desk(1).decode("utf-8")
        old = [ln for ln in text.split("\n") if ln.startswith("- R1.1: ")][0]
        long = "- R1.1: When a member presents a card" + ", and an item" * 160000 + \
            ", the desk shall record a loan."
        path = self.write(os.path.join(self.tmp, "long.md"), text.replace(old, long))
        self.assertGreater(len(long), 2000000)
        for exe in INTERPRETERS:
            with self.subTest(exe=exe):
                start = time.monotonic()
                p = subprocess.run([exe, REQLINT, path], env=self.env, timeout=30,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE)
                took = time.monotonic() - start
                self.assertEqual(p.returncode, 0, p.stdout[-300:])
                self.assertLess(took, 2.0)

    def test_a_quality_and_its_digest_have_one_verdict(self):
        reqlint = module()
        base = desk(1).decode("utf-8")
        good = "- Q1: a. Scale: b. Meter: c. Must: d."
        old = [ln for ln in base.split("\n") if ln.startswith("- Q1: ")][0]
        for shape in (good, "- Q1: a.\tScale: b. Meter: c. Must: d.",
                      "- Q1: a.  Scale: b. Meter: c.\tMust: d."):
            with self.subTest(shape=shape):
                doc = reqlint.parse(base.replace(old, shape))
                found = [f for f in reqlint.lint(doc) if f["level"] == "refused"]
                self.assertEqual(found, [])
                self.assertEqual(reqlint.digests(doc)["ids"]["Q1"],
                                 reqlint.digest("a. Scale: b. Meter: c. Must: d."))

    def test_the_front_matter_read_alone_is_the_parses(self):
        reqlint = module()
        text = desk(1).decode("utf-8")
        head = text[:text.index("\n---\n", 4) + 5]
        alone, whole = reqlint.front(head), reqlint.parse(text)
        self.assertEqual(alone.front, whole.front)
        self.assertEqual((alone.findings, alone.stopped, alone.end), ([], False, 6))
        for bad in ("", "---\nkey: a\n", "﻿---\n---\n", "---\nformat: x\n---\n"):
            with self.subTest(bad=bad):
                self.assertTrue(reqlint.front(bad).findings)


if __name__ == "__main__":
    unittest.main()
