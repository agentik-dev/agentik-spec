"""`agentik spec status ... --repo DIR`: in both forms of `status`, `DIR` takes the place of the
working folder for finding the records holder and, where no `--statements` is given, the
checkout's own spec store. Run from an unrelated folder with `--repo DIR`, each form gives the
bytes and the exit it gives from inside `DIR`, a path it prints among them; with no `--repo`
every output is as it was. A `--repo` given twice or with no value, and a `DIR` that is no
folder or in no git checkout, are exit 2 on one line.

Every run is a child process in a temp git checkout with a temp home and the user's git
configuration switched off.
"""

import json
import os

from spec import record, speclog, store
from tests import states_fixture
from tests.sb2_fixture import make
from tests.test_s2_intake import desk, file_of
from tests.test_s4d_status_json import KEY, Status, with_lists

CHECK = (["--check"], ["--check", "--json"])


def forms(key, lists):
    """The states' four forms that write nothing, each with the lists given."""
    return [argv + lists for argv in ([], [key], ["--json"], [key, "--json"])]


class Repo(Status):
    def setUp(self):
        Status.setUp(self)
        self.away = os.path.join(self.tmp, "away")
        os.makedirs(self.away)

    def same(self, argv, inside=None, repo=None, cwd=None):
        """The run of `status argv` inside `inside` (the checkout's top where None), and the run
        with `--repo` (`inside` where `repo` is None) from `cwd` (an unrelated folder where
        None), as one (exit, stdout, stderr); nothing written by either."""
        inside = inside or self.repo
        before = self.snapshot()
        p = self.run_tool("status", *argv, cwd=inside)
        q = self.run_tool("status", *(argv + ["--repo", repo or inside]), cwd=cwd or self.away)
        self.assertEqual((q.returncode, q.stdout, q.stderr), (p.returncode, p.stdout, p.stderr),
                         argv)
        self.assertEqual(self.snapshot(), before)
        return p

    def store_of(self, top, cited="1.1"):
        """An own spec store at `top`: one record whose statement 1.1 a feature cites."""
        with open(os.path.join(top, store.VIEW), "w", encoding="utf-8") as fh:
            fh.write("---\nformat: %s\n---\n" % store.FORMAT)
        text = make(1, ["- 1.1 The oven MUST hold its heat."], title="The oven")
        self.write(os.path.join(top, "spec", "0001-decision.md"), text)
        speclog.append(os.path.join(top, "spec", speclog.LOG),
                       speclog.record("accept", record.parse(text), text, "2027-01-01"))
        self.write(os.path.join(top, "features", "oven.feature"),
                   "Feature: The oven\n\n  @spec-%s\n  Scenario: It holds\n    Then it is hot\n"
                   % cited)


class Line1Check(Repo):
    """`status --check [--json] --repo DIR`, with one revision waiting and with none."""

    def test_one_waiting_and_none(self):
        self.desk()
        self.write(self.live, file_of("loans", 3))
        for argv in CHECK:
            p = self.same(argv)
            self.assertEqual(p.returncode, 0)
        self.assertEqual(json.loads(self.same(["--check", "--json"]).stdout)["waiting"][0]["path"],
                         self.live)
        self.assertTrue(self.same(["--check"]).stdout.endswith(
            b"; run: agentik spec intake requirements/loans.md\n"))
        self.write(self.live, file_of("loans", 1))
        for argv in CHECK:
            self.assertEqual(self.same(argv).returncode, 0)
        self.assertEqual(json.loads(self.same(["--check", "--json"]).stdout)["waiting"], [])

    def test_an_unreadable_file_is_shown_as_from_inside(self):
        self.write(os.path.join(self.req, "broken.md"), file_of("broken").replace(b"format:",
                                                                                  b"form:"))
        self.assertEqual(self.same(["--check"]).stdout,
                         b"spec: requirements/broken.md: front matter unreadable\n")


class Line2States(Repo):
    """`status`, `status <key>`, `status --json`, `status <key> --json` with `--repo DIR`."""

    def test_the_desk_and_two_folders_of_states(self):
        lists = self.desk() + self.load("order")
        for argv in forms("loans", with_lists(lists)) + forms(KEY, with_lists(lists)):
            self.assertEqual(self.same(argv).returncode, 0, argv)
        other = self.checkout("bakehouse")
        more = states_fixture.copy_into(os.path.join(other, "requirements", KEY), "stale")
        for argv in forms(KEY, with_lists(more)):
            p = self.same(argv, inside=other)
            self.assertEqual(p.returncode, 0, argv)
        with open(os.path.join(states_fixture.TOP, "stale", "status.json"), "rb") as fh:
            self.assertEqual(self.same([KEY, "--json"] + with_lists(more), inside=other).stdout,
                             fh.read())

    def test_a_checkout_with_its_own_store_read_with_no_statements(self):
        top = self.checkout("oven-app")
        states_fixture.copy_into(os.path.join(top, "requirements", KEY), "specified")
        self.store_of(top)
        for argv in forms(KEY, []):
            self.assertEqual(self.same(argv, inside=top).returncode, 0, argv)
        obj = json.loads(self.same(["--json"], inside=top).stdout)
        self.assertEqual((obj["lists"], obj["unread"]), (["oven-app"], []))

    def test_a_key_with_no_intake_log_is_refused_as_from_inside(self):
        self.desk()
        for argv in (["absent"], ["absent", "--json"]):
            p = self.same(argv)
            self.assertEqual(p.returncode, 2)
            self.assertIn(os.path.join(self.req, "absent").encode(), p.stderr)

    def test_with_no_repo_the_working_folder_is_read(self):
        lists = self.desk()
        inside = self.run_tool("status", "loans", "--json", *with_lists(lists))
        self.assertEqual(inside.returncode, 0, inside.stderr)
        away = self.run_tool("status", "loans", "--json", *with_lists(lists), cwd=self.away)
        self.assertEqual(away.returncode, 2)
        self.assertIn(b"is in no git checkout, so it has no records holder", away.stderr)


class TheFolderGiven(Repo):
    """`DIR` relative, with a trailing slash, and a folder under the checkout's top: what the
    store's verbs take for their `--repo`."""

    def test_relative_trailing_slash_and_subfolder(self):
        lists = with_lists(self.desk())
        self.write(self.live, file_of("loans", 3))
        docs = os.path.join(self.repo, "docs")
        os.makedirs(docs)
        name = os.path.basename(self.repo)
        for argv in list(CHECK) + forms("loans", lists):
            for repo in (name, name + "/", name + "//"):
                self.same(argv, repo=repo, cwd=self.tmp)
            self.same(argv, inside=docs, repo=os.path.join(name, "docs"), cwd=self.tmp)
            self.assertEqual(self.run_tool("statements", "--json", "--repo",
                                           os.path.join(name, "docs"), cwd=self.tmp).returncode,
                             0)
        line = self.same(["--check"], inside=docs).stdout.decode("utf-8")
        self.assertTrue(line.endswith("intake %s\n" % self.live), line)

    def test_a_link_to_the_checkout(self):
        link = os.path.join(self.away, "link")
        os.symlink(self.repo, link)
        self.write(self.live, file_of("loans", 1))
        for argv in CHECK:
            self.same(argv, inside=link, repo=link)


class Refusals(Repo):
    """Each refusal of `--repo` is exit 2 on one line, in the store's words where they fit,
    with the error object under `--json`; nothing written."""

    def one_line(self, argv, cwd=None):
        before = self.snapshot()
        p = self.run_tool("status", *argv, cwd=cwd or self.away)
        line = p.stderr.decode("utf-8")
        self.assertEqual((p.returncode, line.count("\n")), (2, 1), (argv, line))
        self.assertTrue(line.startswith("status: ") and "Traceback" not in line, line)
        if "--json" in argv:
            obj = json.loads(p.stdout)
            self.assertEqual((obj["ok"], obj["error"]["message"]),
                             (False, line[len("status: "):-1]))
            self.assertEqual(obj["schema"], "agentik.spec.status-check/1" if "--check" in argv
                             else "agentik.spec.status/1")
        else:
            self.assertEqual(p.stdout, b"")
        self.assertEqual(self.snapshot(), before)
        return line[len("status: "):]

    def stores(self, argv):
        """The store's line for `statements --json` with the same `--repo` words."""
        p = self.run_tool("statements", "--json", *argv, cwd=self.away)
        self.assertEqual(p.returncode, 2, p.stderr)
        return p.stderr.decode("utf-8")[len("statements: "):].replace(
            "agentik spec statements --help", "agentik spec status --help")

    def test_each_refusal_in_every_form(self):
        self.desk()
        absent = os.path.join(self.tmp, "absent")
        a_file = self.write(os.path.join(self.tmp, "a-file"), b"x\n")
        loose = os.path.join(self.tmp, "loose")
        os.makedirs(os.path.join(loose, "requirements"))
        self.write(os.path.join(loose, "requirements", "fresh.md"), file_of("fresh"))
        cases = [["--repo", self.repo, "--repo", self.repo],
                 ["--repo=" + self.repo, "--repo", self.repo], ["--repo"], ["--repo", "--json"],
                 ["--repo", absent], ["--repo=" + absent], ["--repo", a_file]]
        for form in ([], ["loans"], ["--check"]):
            for words in cases:
                for js in ([], ["--json"]):
                    argv = form + js + words
                    with self.subTest(argv=argv):
                        said = self.one_line(argv)
                        if "--json" not in words:
                            self.assertEqual(said, self.stores(words))
            for js in ([], ["--json"]):
                said = self.one_line(form + js + ["--repo", loose])
                self.assertEqual(said, "%s is in no git checkout, so it has no records holder\n"
                                 % loose)
        self.assertEqual(self.one_line(["--repo", absent]), "%s is no folder\n" % absent)
        self.assertIn("needs a value and the next word is `--json`",
                      self.one_line(["--check", "--repo", "--json"]))

    def test_check_beside_repo_is_allowed_and_beside_a_key_is_not(self):
        self.desk()
        for argv in (["--check", "loans", "--repo", self.repo],
                     ["--check", "--write", "--repo", self.repo],
                     ["--check", "--statements", "x", "--repo", self.repo],
                     ["--check", "--json", "--repo", self.repo, "loans"]):
            self.one_line(argv)
        for argv in (["--check", "--repo", self.repo], ["--repo", self.repo, "--check"]):
            self.assertEqual(self.run_tool("status", *argv, cwd=self.away).returncode, 0)

    def test_a_records_holder_unset_reads_as_from_inside(self):
        # a checkout whose records are declared and unset is a checkout: `--check` reads as
        # from inside it, and the states' form is refused as from inside it
        self.write(os.path.join(self.repo, ".hygiene-allow"), b"records: out\n")
        for argv in list(CHECK) + [["--json"]]:
            self.same(argv)
