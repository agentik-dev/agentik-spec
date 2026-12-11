"""Packet s1c-format: the format requirements/1, reqlint.py and `agentik-spec lint`.

The fixtures' table, tests/fixtures/requirements/cases.json, is data: each case names its
file and its history log relative to the table's folder, its exit code and each finding's
rule, line and level. Every run is a child process in a temp home with no network; the
program runs under this interpreter, so the suite under the dev interpreter and again under
/usr/bin/python3 tests each.
"""

import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES = os.path.join(ROOT, "tests", "fixtures", "requirements")
REQLINT = os.path.join(ROOT, "plugin", "lib", "reqlint.py")
LAUNCHER = os.path.join(ROOT, "plugin", "bin", "agentik-spec")
EXAMPLES = os.path.join(ROOT, "docs", "examples")
FLOOR = "/usr/bin/python3"

with open(os.path.join(FIXTURES, "cases.json"), encoding="utf-8") as _fh:
    CASES = json.load(_fh)["cases"]


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Lint(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="spec-lint-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.env = {"HOME": self.home, "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
                    "AGENTIK_PYTHON": sys.executable, "TMPDIR": self.tmp}

    def run_argv(self, argv, cwd=FIXTURES, env=None):
        return subprocess.run(argv, cwd=cwd, env=env or self.env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)

    def program(self, *words, **more):
        return self.run_argv([sys.executable, REQLINT] + list(words), **more)

    def argv_of(self, case, *more):
        words = [case["file"]] + list(more)
        if case["history"]:
            words += ["--history", case["history"]]
        return words


class TheTable(Lint):
    """Section 3 lines 1, 2 and 4: every case's exit and findings, through the program."""

    def test_the_table_is_data_with_paths_inside_its_folder(self):
        self.assertGreaterEqual(len(CASES), 40)
        names = [c["name"] for c in CASES]
        self.assertEqual(len(names), len(set(names)))
        for c in CASES:
            self.assertEqual(set(c) - {"shows"}, {"name", "file", "history", "exit", "findings"},
                             c["name"])
            for rel in (c["file"], c["history"]):
                if rel is not None:
                    self.assertFalse(os.path.isabs(rel) or ".." in rel.split("/"), rel)
            for f in c["findings"]:
                self.assertEqual(set(f), {"rule", "line", "level"}, c["name"])
                self.assertIn(f["level"], ("refused", "warning"))
            refused = any(f["level"] == "refused" for f in c["findings"])
            if c["exit"] != 2:
                self.assertEqual(c["exit"], 1 if refused else 0, c["name"])

    def test_every_case_gives_its_exit_and_its_findings(self):
        for c in CASES:
            with self.subTest(c["name"]):
                p = self.program(*self.argv_of(c, "--json"))
                self.assertEqual(p.returncode, c["exit"], (p.stdout, p.stderr))
                got = json.loads(p.stdout.decode("utf-8"))
                if c["exit"] == 2:
                    self.assertFalse(got["ok"])
                    self.assertEqual(len(p.stderr.decode().splitlines()), 1, p.stderr)
                    continue
                self.assertEqual([{"rule": f["rule"], "line": f["line"], "level": f["level"]}
                                  for f in got["findings"]], c["findings"])
                plain = self.program(*self.argv_of(c))
                self.assertEqual((plain.returncode, plain.stderr), (c["exit"], b""))
                lines = plain.stdout.decode("utf-8").splitlines()
                self.assertEqual(len(lines), len(c["findings"]) + 1)
                for line, f in zip(lines, c["findings"]):
                    head = "%s:%d: %s%s: " % (c["file"], f["line"], "warning: "
                                              if f["level"] == "warning" else "", f["rule"])
                    self.assertTrue(line.startswith(head), (line, head))
                self.assertTrue(lines[-1].startswith("reqlint: %s: " % c["file"]))

    def test_the_findings_come_in_line_order(self):
        for c in CASES:
            lines = [f["line"] for f in c["findings"]]
            self.assertEqual(lines, sorted(lines), c["name"])

    def test_the_plain_output_holds_no_escape_byte_on_a_terminal_either(self):
        p = self.program("refused/pattern.md", env=dict(self.env, FORCE_COLOR="1",
                                                        CLICOLOR_FORCE="1", TERM="xterm-256color"))
        self.assertEqual(p.returncode, 1)
        self.assertNotIn(b"\x1b", p.stdout + p.stderr)


class TheVerb(Lint):
    """R4, section 3 lines 1 and 6: `agentik-spec lint` gives reqlint's bytes and exit."""

    def test_every_case_through_the_verb_gives_the_programs_bytes(self):
        for c in CASES:
            for more in ((), ("--json",)):
                with self.subTest(c["name"], json=bool(more)):
                    words = self.argv_of(c, *more)
                    alone = self.program(*words)
                    verb = self.run_argv([LAUNCHER, "lint"] + words)
                    self.assertEqual((verb.returncode, verb.stdout, verb.stderr),
                                     (alone.returncode, alone.stdout, alone.stderr))
                    self.assertEqual(verb.returncode, c["exit"])

    def test_lint_with_no_file_exits_2_on_one_stderr_line(self):
        for words in ([], ["--json"], ["--nosuch"]):
            p = self.run_argv([LAUNCHER, "lint"] + words)
            self.assertEqual(p.returncode, 2, words)
            self.assertEqual(len(p.stderr.splitlines()), 1, (words, p.stderr))
            self.assertEqual(p.stdout == b"", "--json" not in words, words)

    def test_describe_lists_lint_first_and_help_names_it(self):
        got = json.loads(self.run_argv([LAUNCHER, "describe", "--json"]).stdout.decode())
        self.assertEqual(got["verbs"][0], {"name": "lint", "top": False,
                                           "summary": "Check a requirements file's form."})
        top = self.run_argv([LAUNCHER, "--help"]).stdout.decode()
        self.assertIn("  lint ", top)
        page = self.run_argv([LAUNCHER, "lint", "--help"])
        self.assertEqual(page.returncode, 0)
        self.assertIn("usage: agentik spec lint <file> [--history <log>] [--json]",
                      page.stdout.decode())


class TheOutput(Lint):
    """R9: --json on a passing and a refused file; the closing lines; the exits."""

    def test_json_on_a_passing_file_carries_the_intake_parts(self):
        p = self.program("pass/queue.md", "--json")
        self.assertEqual(p.returncode, 0)
        self.assertTrue(p.stdout.endswith(b"}\n") and p.stdout.count(b"\n") == 1)
        got = json.loads(p.stdout.decode("utf-8"))
        self.assertEqual(
            {k: got[k] for k in ("schema", "ok", "tool", "file", "key", "title", "revision",
                                 "status", "refused", "warned", "findings")},
            {"schema": "agentik.reqlint/1", "ok": True, "tool": "spec", "file": "pass/queue.md",
             "key": "queue", "title": "The build queue", "revision": 1, "status": "ready",
             "refused": 0, "warned": 0, "findings": []})
        self.assertEqual(list(got["ids"]), ["G1", "G2", "N1", "N2", "R12.1", "R12.2", "R12.3",
                                            "Q1"])
        self.assertEqual(list(got["groups"]), ["R12"])
        self.assertEqual(got["questions"], {"?1": ["Q1"]})
        self.assertEqual(got["removed"], ["R11.4"])
        self.assertEqual(got["answered"], {"P3": "taken as R12.3"})

    def test_json_on_a_refused_file_carries_the_findings_and_no_digest(self):
        p = self.program("refused/clause-order.md", "--json")
        self.assertEqual(p.returncode, 1)
        got = json.loads(p.stdout.decode("utf-8"))
        self.assertEqual((got["ok"], got["refused"], got["warned"]), (True, 1, 0))
        self.assertEqual(got["findings"], [{
            "line": 29, "level": "refused", "rule": "clause-order", "id": "R12.1",
            "message": "the clauses are not in the order Where, While, When or If"}])
        for key in ("ids", "groups", "questions", "removed", "answered"):
            self.assertNotIn(key, got)

    def test_the_closing_lines(self):
        ok = self.program("pass/queue.md")
        self.assertEqual(ok.stdout, b"reqlint: pass/queue.md: ok, revision 1, ready, 3 sentences\n")
        warned = self.program("pass/vague.md")
        self.assertTrue(warned.stdout.endswith(
            b"reqlint: pass/vague.md: ok, revision 1, ready, 3 sentences, 1 warned\n"))
        refused = self.program("history/renumbered.md", "--history", "history/renumbered.jsonl")
        self.assertTrue(refused.stdout.endswith(
            b"reqlint: history/renumbered.md: 4 refused, 0 warned\n"))

    def test_a_file_not_utf8_and_a_missing_file_exit_2_on_one_stderr_line(self):
        for name in ("usage/not-utf8.md", "usage/absent.md"):
            p = self.program(name)
            self.assertEqual((p.returncode, p.stdout), (2, b""), name)
            self.assertEqual(len(p.stderr.splitlines()), 1, p.stderr)
            self.assertIn(name.encode(), p.stderr)
            j = self.program(name, "--json")
            got = json.loads(j.stdout.decode("utf-8"))
            self.assertEqual((j.returncode, got["schema"], got["ok"], got["tool"]),
                             (2, "agentik.reqlint/1", False, "spec"))
            self.assertEqual(set(got["error"]), {"code", "message", "remedy"})
            self.assertEqual((got["error"]["code"], got["error"]["remedy"]), ("bad_file", None))

    def test_usage_errors_exit_2(self):
        for words in ([], ["--nosuch"], ["a.md", "b.md"], ["pass/queue.md", "--history"],
                      ["--version", "pass/queue.md"]):
            p = self.program(*words)
            self.assertEqual((p.returncode, p.stdout), (2, b""), words)
            self.assertEqual(len(p.stderr.splitlines()), 1, (words, p.stderr))

    def test_help_and_version(self):
        p = self.program("--version")
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b"reqlint requirements/1\n", b""))
        p = self.program("--help")
        self.assertEqual(p.returncode, 0)
        self.assertTrue(p.stdout.startswith(b"usage: reqlint.py <file>"))


def page_table(heading):
    """The rows of the first table under `heading` in docs/requirements-1.md, as cell lists,
    each cell's backticks taken off."""
    with open(os.path.join(ROOT, "docs", "requirements-1.md"), encoding="utf-8") as fh:
        text = fh.read()
    part = text.split("\n" + heading + "\n", 1)[1]
    rows = []
    for line in part.split("\n"):
        if line.startswith("|"):
            rows.append([c.strip() for c in line.strip("|").split(" | ")])
        elif rows:
            break
    return [[c[1:-1] if c[:1] == c[-1:] == "`" else c for c in row] for row in rows[2:]]


class ThePage(Lint):
    """R5 and section 3 lines 2 and 6: the page's rule table against the cases, its
    sentences, and the files under docs/examples/."""

    def test_the_pages_rule_table_and_the_cases_name_the_same_rules(self):
        page = set(row[0] for row in page_table("## Every rule"))
        cases = set(f["rule"] for c in CASES for f in c["findings"])
        self.assertEqual(sorted(page - cases), [], "on the page, in no case")
        self.assertEqual(sorted(cases - page), [], "in a case, not on the page")
        self.assertEqual(len(page), 35)

    def test_every_rule_has_a_case_at_its_level(self):
        for rule, level, _ in page_table("## Every rule"):
            with self.subTest(rule):
                self.assertIn(level, ("refused", "warning"))
                self.assertTrue(any(f["rule"] == rule and f["level"] == level
                                    for c in CASES for f in c["findings"]), (rule, level))

    def test_each_steps_sentences_read_as_the_page_says(self):
        sys.path.insert(0, os.path.dirname(REQLINT))
        self.addCleanup(sys.path.remove, os.path.dirname(REQLINT))
        import reqlint
        rows = page_table("## How the lint reads a sentence")
        self.assertEqual(sorted(set(row[0] for row in rows)), ["1", "2", "3", "4", "5"])
        for step, good, bad, rule in rows:
            self.assertIsNone(reqlint.read_sentence(good), good)
            self.assertEqual(reqlint.read_sentence(bad)[0], rule, bad)

    def test_every_example_file_passes(self):
        names = sorted(n for n in os.listdir(EXAMPLES) if n.endswith(".md"))
        self.assertIn("queue.md", names)
        for name in names:
            p = self.program(name, cwd=EXAMPLES)
            self.assertEqual(p.returncode, 0, (name, p.stdout))
        p = self.program("queue.md", "--history", "queue.intake.jsonl", cwd=EXAMPLES)
        self.assertEqual(p.returncode, 0, p.stdout)
        with open(os.path.join(EXAMPLES, "queue.md"), "rb") as a, \
                open(os.path.join(FIXTURES, "pass", "queue.md"), "rb") as b:
            self.assertEqual(a.read(), b.read())


class TheDigests(Lint):
    """The two digests, against values worked here by hand."""

    def test_an_ids_digest_and_a_groups_digest(self):
        got = json.loads(self.program("pass/queue.md", "--json").stdout.decode("utf-8"))
        self.assertEqual(got["ids"]["G1"],
                         sha("The disk stays under 90 percent full while a check runs."))
        self.assertEqual(got["groups"]["R12"], sha(
            "Priority: must Example for R12.2: a backlog larger than one run Given 600 merged "
            "worktrees and a limit that covers 500 When the clean-up job runs Then it stops at "
            "its limit and reports 100 remaining"))
        self.assertEqual(sha("Priority: must"),
                         "7f315721ecd96fea0bc676b82b3ace3d420186075f214128e78e9ccfb1072069")

    def test_white_space_runs_are_one_space_and_the_ends_trimmed(self):
        sys.path.insert(0, os.path.dirname(REQLINT))
        self.addCleanup(sys.path.remove, os.path.dirname(REQLINT))
        import reqlint
        self.assertEqual(reqlint.digest("  a\t b\n\nc  "), sha("a b c"))
        with open(os.path.join(FIXTURES, "pass", "queue.md"), encoding="utf-8") as fh:
            group = reqlint.parse(fh.read())
        self.assertEqual(reqlint.digests(group)["groups"]["R12"],
                         reqlint.digest("Priority: must\nExample for R12.2: a backlog larger than "
                                        "one run\n  Given 600 merged worktrees and a limit that "
                                        "covers 500\n  When the clean-up job runs\n  Then it "
                                        "stops at its limit and reports 100 remaining"))


class TheDeskPair(Lint):
    """Section 3 line 3: the probe-shaped pair, and the log's line equal to --json of 1.md."""

    def test_json_of_revision_1_prints_what_the_logs_line_holds(self):
        got = json.loads(self.program("desk/1.md", "--json").stdout.decode("utf-8"))
        with open(os.path.join(FIXTURES, "desk", "intake.jsonl"), encoding="utf-8") as fh:
            lines = [json.loads(ln) for ln in fh if ln.strip()]
        self.assertEqual(len(lines), 1)
        line = lines[0]
        self.assertEqual((line["format"], line["key"], line["revision"]),
                         ("agentik.spec-intake/1", got["key"], got["revision"]))
        for key in ("ids", "groups", "questions", "removed", "answered"):
            self.assertEqual(line[key], got[key], key)

    def test_the_pair_has_the_probes_shape(self):
        got = json.loads(self.program("desk/1.md", "--json").stdout.decode("utf-8"))
        ids = list(got["ids"])
        self.assertEqual(len([i for i in ids if i[0] == "G"]), 2)
        self.assertEqual(len([i for i in ids if i[0] == "N"]), 3)
        self.assertEqual(len([i for i in ids if i[0] == "Q"]), 2)
        self.assertEqual([len([i for i in ids if i.startswith(g + ".")]) for g in got["groups"]],
                         [5, 5, 6, 4, 3, 2])
        self.assertEqual(got["questions"], {"?1": ["Q2"]})
        with open(os.path.join(FIXTURES, "desk", "1.md"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertEqual(text.count("\nExample for "), 1)
        self.assertEqual(text.split("## Terms")[1].split("##")[0].count("\n- **"), 9)
        two = json.loads(self.program("desk/2.md", "--json").stdout.decode("utf-8"))
        changed = [i for i in got["ids"] if got["ids"][i] != two["ids"].get(i)]
        self.assertEqual(len(changed), 2)
        self.assertEqual((two["questions"], two["answered"]), ({}, {"P1": "taken", "P2": "taken"}))


class TheOneFile(Lint):
    """Section 3 line 5: reqlint.py alone, the standard library alone, and its sum."""

    def test_no_import_outside_the_standard_library(self):
        with open(REQLINT, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0)
                names.add(node.module.split(".")[0])
        self.assertTrue(names)
        self.assertLessEqual(names, {"hashlib", "json", "re", "sys"})

    def test_a_copy_alone_in_an_empty_folder_passes_a_good_file_and_writes_nothing(self):
        exe = FLOOR if os.access(FLOOR, os.X_OK) else sys.executable
        folder = os.path.join(self.tmp, "alone")
        os.makedirs(folder)
        shutil.copy(REQLINT, folder)
        shutil.copy(os.path.join(FIXTURES, "pass", "queue.md"), folder)
        before = sorted(os.listdir(folder))
        env = {"PATH": "/usr/bin:/bin", "HOME": self.home, "LANG": "C.UTF-8"}
        p = self.run_argv([exe, "-I", "reqlint.py", "queue.md"], cwd=folder, env=env)
        self.assertEqual((p.returncode, p.stderr), (0, b""), p.stderr)
        self.assertEqual(p.stdout, b"reqlint: queue.md: ok, revision 1, ready, 3 sentences\n")
        self.assertEqual(sorted(os.listdir(folder)), before)
        self.assertEqual(os.listdir(self.home), [])
        with open(REQLINT, encoding="utf-8") as fh:
            self.assertEqual(fh.readline(), "#!/usr/bin/python3\n")
        self.assertTrue(os.access(REQLINT, os.X_OK))

    def test_the_sum_file_holds_the_files_sum(self):
        with open(REQLINT, "rb") as fh:
            want = hashlib.sha256(fh.read()).hexdigest()
        with open(REQLINT[:-3] + ".sha256", encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "%s  plugin/lib/reqlint.py\n" % want)

    def test_make_reqlint_sum_is_red_on_a_stale_sum(self):
        if not shutil.which("make") or not shutil.which("shasum"):
            self.skipTest("no make or shasum")
        repo = os.path.join(self.tmp, "repo")
        os.makedirs(os.path.join(repo, "plugin", "lib"))
        shutil.copy(os.path.join(ROOT, "Makefile"), repo)
        for name in ("reqlint.py", "reqlint.sha256"):
            shutil.copy(os.path.join(ROOT, "plugin", "lib", name),
                        os.path.join(repo, "plugin", "lib"))

        def make(target):
            return subprocess.run(["make", "-s", target, "PY=" + sys.executable], cwd=repo,
                                  env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, universal_newlines=True, timeout=60)
        self.assertEqual(make("reqlint-sum").returncode, 0)
        with open(os.path.join(repo, "plugin", "lib", "reqlint.py"), "a") as fh:
            fh.write("\n")
        stale = make("reqlint-sum")
        self.assertNotEqual(stale.returncode, 0)
        self.assertEqual(len(stale.stdout.splitlines()), 1, stale.stdout)
        self.assertIn("reqlint-sum", stale.stdout)
        self.assertEqual(make("reqlint-sum-write").returncode, 0)
        self.assertEqual(make("reqlint-sum").returncode, 0)


if __name__ == "__main__":
    unittest.main()
