"""The lint's proposals input: `reqlint.py FILE [--history LOG] [--proposals LOG]`.

The option, the third argument of lint() and the small reader of the proposals log. With no
proposals log every output of the lint is the one of the release before this input, byte for
byte: that release's file is read from the repository's history and run beside this one over
every requirements fixture. Every test runs in a temp git checkout with a temp home and the
user's git configuration switched off.
"""

import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys

from tests.test_s2_intake import FIXTURES, INTERPRETERS, REQLINT, Checkout, module

# the last commit whose lint had no proposals input; its lint is the baseline of the bytes
BEFORE = "f4365e45caf66eea9cd5382b7a7d3ea6bb4ee9eb"
DESK = "tests/fixtures/requirements/desk"


def earlier_lint(test):
    """The lint of commit BEFORE, imported from a temp file; the test is skipped where the
    repository's history does not hold that commit."""
    path = os.path.join(test.tmp, "reqlint_before.py")
    p = subprocess.run(["git", "-C", os.path.dirname(os.path.dirname(REQLINT)), "show",
                        BEFORE + ":plugin/lib/reqlint.py"], env=test.env,
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       timeout=30)
    if p.returncode != 0:
        test.skipTest("the history holds no commit %s" % BEFORE[:12])
    with open(path, "wb") as fh:
        fh.write(p.stdout)
    spec = importlib.util.spec_from_file_location("reqlint_before", path)
    found = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(found)
    return found


def run_main(lint_module, argv):
    out, err = io.StringIO(), io.StringIO()
    code = lint_module.main(list(argv), out, err)
    return code, out.getvalue(), err.getvalue()


class Fixtures(Checkout):
    """A copy of the requirements fixtures inside the temp checkout."""

    def setUp(self):
        Checkout.setUp(self)
        self.fx = os.path.join(self.repo, "fixtures")
        shutil.copytree(FIXTURES, self.fx)

    def lint(self, *words, exe=None):
        p = subprocess.run([exe or sys.executable, REQLINT] + list(words), cwd=self.fx,
                           env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=60)
        return p.returncode, p.stdout.decode("utf-8"), p.stderr.decode("utf-8")

    def put(self, name, data):
        return self.write(os.path.join(self.fx, name), data)


class TheOption(Fixtures):
    """R1: the option, alone and beside --history, and each log it cannot read."""

    def test_the_option_alone_and_beside_the_history(self):
        plain = self.lint("desk/2.md")
        with_log = self.lint("desk/2.md", "--history", "desk/intake.jsonl")
        for exe in INTERPRETERS:
            with self.subTest(exe=exe):
                self.assertEqual(self.lint("desk/2.md", "--proposals", "desk/proposals.jsonl",
                                           exe=exe), plain)
                self.assertEqual(self.lint("desk/2.md", "--history", "desk/intake.jsonl",
                                           "--proposals", "desk/proposals.jsonl", exe=exe),
                                 with_log)
                self.assertEqual(self.lint("--proposals", "desk/proposals.jsonl", "--history",
                                           "desk/intake.jsonl", "desk/2.md", exe=exe), with_log)
        self.assertEqual(plain[0], 0)

    def test_the_lint_takes_the_readers_lines_as_its_third_argument(self):
        reqlint = module()
        with open(os.path.join(self.fx, "desk", "2.md"), encoding="utf-8") as fh:
            doc = reqlint.parse(fh.read())
        with open(os.path.join(self.fx, "desk", "proposals.jsonl"), "rb") as fh:
            data = fh.read()
        lines = reqlint.read_proposals(data, "loans")
        self.assertEqual(lines, reqlint.read_proposals(data.decode("utf-8"), "loans"))
        self.assertEqual([x["id"] for x in lines], ["P1", "P2"])
        self.assertEqual(reqlint.lint(doc, None, lines), reqlint.lint(doc))
        self.assertEqual(reqlint.read_proposals(b""), [])

    def test_the_option_given_twice_or_with_no_log_is_a_usage_error(self):
        for words in (("desk/2.md", "--proposals", "desk/proposals.jsonl", "--proposals",
                       "desk/proposals.jsonl"),
                      ("desk/2.md", "--proposals")):
            with self.subTest(words=words):
                code, out, err = self.lint(*words)
                self.assertEqual((code, out), (2, ""))
                self.assertEqual(len(err.splitlines()), 1, err)
                self.assertIn("--proposals", err)

    def test_each_log_it_cannot_read_is_exit_2_naming_the_line(self):
        with open(os.path.join(self.fx, "desk", "proposals.jsonl"), "rb") as fh:
            good = fh.read()
        first = good.split(b"\n")[0] + b"\n"
        other_format = first.replace(b"agentik.spec-proposal/1", b"agentik.spec-proposal/2")
        other_key = first.replace(b'"key":"loans"', b'"key":"shelves"')
        cases = (
            ("missing", None, "cannot read the proposals log", "bad_file"),
            ("not-utf8", first + b'{"x": "\xff"}\n', "line 2 is not UTF-8", "bad_log"),
            ("not-json", first + first + b"{not json\n", "line 3 is not JSON", "bad_log"),
            ("format", first + other_format, "line 2 is no agentik.spec-proposal/1 object",
             "bad_log"),
            ("key", other_key, "line 1 is of key `shelves`, not the file's `loans`", "bad_log"),
            ("blank", first + b"\n" + first, "line 2 is blank", "bad_log"),
        )
        for name, data, says, code_word in cases:
            log = "%s.jsonl" % name
            if data is not None:
                self.put(log, data)
            for exe in INTERPRETERS:
                with self.subTest(name, exe=exe):
                    code, out, err = self.lint("desk/2.md", "--proposals", log, exe=exe)
                    self.assertEqual((code, out), (2, ""))
                    self.assertEqual(len(err.splitlines()), 1, err)
                    self.assertTrue(err.startswith("reqlint: %s: " % log), err)
                    self.assertIn(says, err)
                    code, out, err = self.lint("desk/2.md", "--history", "desk/intake.jsonl",
                                               "--proposals", log, "--json", exe=exe)
                    self.assertEqual(code, 2)
                    obj = json.loads(out)
                    self.assertEqual(obj["ok"], False)
                    self.assertEqual(obj["error"]["code"], code_word)
                    self.assertIn(says, obj["error"]["message"])

    def test_a_line_that_lacks_a_field_the_answers_read_is_named(self):
        rec = {"format": "agentik.spec-proposal/1", "key": "loans", "id": "P1",
               "revision": 1, "date": "2026-12-01", "kind": "question", "against": ["R3.5"],
               "from": "conversion", "reason": "Two readings.", "proposed": None}
        bad = (dict(rec, id="P01"), dict(rec, against="R3.5"), dict(rec, proposed=7),
               dict(rec, closed="kept"), dict(rec, closed="taken", **{"as": 5}))
        for n, obj in enumerate(bad):
            log = "field-%d.jsonl" % n
            self.put(log, json.dumps(rec) + "\n" + json.dumps(obj) + "\n")
            with self.subTest(obj=obj):
                code, out, err = self.lint("desk/2.md", "--proposals", log)
                self.assertEqual((code, out), (2, ""))
                self.assertIn(": line 2 ", err)


class TheBytesWithNoProposals(Fixtures):
    """R1: with no proposals log, the plain and the --json output on every requirements
    fixture are those of the lint before this input."""

    def test_every_fixture_gives_the_earlier_lints_bytes(self):
        before = earlier_lint(self)
        now = module()
        with open(os.path.join(self.fx, "cases.json"), encoding="utf-8") as fh:
            logs = dict((c["file"], c["history"]) for c in json.load(fh)["cases"])
        runs = 0
        for top, _, names in os.walk(self.fx):
            for name in sorted(names):
                if not name.endswith(".md"):
                    continue
                path = os.path.join(top, name)
                rel = os.path.relpath(path, self.fx)
                histories = [None]
                if logs.get(rel):
                    histories.append(os.path.join(self.fx, logs[rel]))
                if os.path.exists(os.path.join(top, "intake.jsonl")):
                    histories.append(os.path.join(top, "intake.jsonl"))
                for history in histories:
                    for more in ([], ["--json"]):
                        argv = [path] + (["--history", history] if history else []) + more
                        with self.subTest(argv=argv):
                            self.assertEqual(run_main(now, argv), run_main(before, argv))
                        runs += 1
        self.assertGreater(runs, 150)
