"""Packet s4d-status, item 6 (R8): the page docs/spec-status.md, whose worked example runs as it
is written; `statements --proof` in the store's page; the `Not built yet` parts; the helps of
`status` and `statements`; `describe --json`'s second read, run as declared.

Every run is a child process in a temp git checkout with a temp home and the user's git
configuration switched off.
"""

import json
import os
import shlex
import shutil

from spec import states
from tests import states_fixture
from tests.test_s2_intake import ROOT, Checkout, desk

DOCS = os.path.join(ROOT, "docs")


def doc(name):
    with open(os.path.join(DOCS, name), encoding="utf-8") as fh:
        return fh.read()


def section(text, title):
    return text.split("\n## %s\n" % title, 1)[1].split("\n## ", 1)[0]


class ThePage(Checkout):
    def test_the_worked_example_runs_as_written(self):
        text = doc("spec-status.md").split("\n## A worked example\n", 1)[1]
        block = text.split("```\n")[1]
        command, printed = block.split("\n", 1)
        self.assertTrue(command.startswith("$ agentik spec status "), command)
        states_fixture.copy_into(os.path.join(self.req, "bakery"), "order")
        shutil.copy(os.path.join(states_fixture.TOP, "order", "statements-oven-app.json"),
                    self.repo)
        p = self.run_tool(*shlex.split(command[2:])[2:])
        self.assertEqual((p.returncode, p.stderr), (0, b""))
        self.assertEqual(p.stdout.decode("utf-8"), printed)

    def test_the_states_their_order_and_the_refusals(self):
        text = doc("spec-status.md")
        rows = [x.split("|")[1].strip().strip("`")
                for x in section(text, "The states, in order").split("\n")
                if x.startswith("| `")]
        self.assertEqual(tuple(rows), states.STATES)
        for words in ("and no list of it is given; give it with --statements",
                      "STATUS.md is a link; status writes a file of its own there",
                      "is not a file", "its folder cannot be written", "is current",
                      "status: wrote requirements/<key>/STATUS.md", "agentik.spec-status/1",
                      "agentik.spec.status/1", "`stale`", "## Not"):
            self.assertIn(words, text)

    def test_the_other_pages_and_the_readme(self):
        self.assertIn("`--proof [--results FILE]...`", doc("spec-store.md"))
        for name in ("spec-allocation.md", "spec-proposals.md"):
            self.assertNotIn("the generated status page;", section(doc(name), "Not built yet"))
        self.assertNotIn("`status` without `--check` exits 2", doc("requirements-1.md"))
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
            readme = fh.read()
        self.assertIn("[docs/spec-status.md](docs/spec-status.md)", readme)
        self.assertNotIn("without `--check` exits 2", readme)

    def test_the_helps(self):
        for verb, words in (("status", ("--write", "STATUS.md", "agentik.spec.status/1",
                                        "--check [--json]")),
                            ("statements", ("--proof", "--results"))):
            p = self.run_tool(verb, "--help")
            self.assertEqual(p.returncode, 0, p.stderr)
            for word in words:
                self.assertIn(word, p.stdout.decode("utf-8"))


class TheRead(Checkout):
    """`describe --json`'s `reads`: the doctor's, then the status reader's, run as declared."""

    def reads(self):
        p = self.run_tool("describe", "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)["reads"]

    def test_reads_holds_the_two_entries_in_order(self):
        self.assertEqual(self.reads(), [
            {"kind": "doctor", "name": "doctor", "argv": ["doctor", "--json"]},
            {"kind": "status", "name": "revisions", "argv": ["status", "--check", "--json"]}])

    def test_the_declared_argv_runs_and_names_a_revision_waiting(self):
        argv = self.reads()[1]["argv"]
        p = self.run_tool(*argv)
        self.assertEqual((p.returncode, p.stderr), (0, b""))
        obj = json.loads(p.stdout)
        self.assertEqual((obj["schema"], obj["waiting"], obj["unreadable"]),
                         ("agentik.spec.status-check/1", [], []))
        self.write(self.live, desk(1))
        obj = json.loads(self.run_tool(*argv).stdout)
        self.assertEqual(obj["unreadable"], [])
        (entry,) = obj["waiting"]
        self.assertIsInstance(entry["key"], str)
        self.assertIsInstance(entry["revision"], int)
        self.assertIsInstance(entry["path"], str)
        self.assertEqual((entry["key"], entry["revision"], entry["last"]), ("loans", 1, None))
