"""Packet s4b-raise, the verb (R3, R4, R5): `agentik spec raise <key> --kind K (--against ID)...
--from TEXT --reason TEXT [--proposed SENTENCE] [--dry-run] [--json]`.

Every run of the verb is a child process in a temp home, inside a git checkout the test makes
under its temp folder, with the user's git configuration switched off. Each refusal leaves the
temp folder's listing and bytes as they were.
"""

import io
import json
import os
from unittest import mock

from tests.test_s2_intake import desk
from tests.test_s4a_allocation_write import Desk
from tests.test_s4b_proposals_reader import props

DATE = "2026-12-01"
R1_4 = ("If the member already holds as many loans as the member's tier allows, then the desk "
        "shall refuse the loan and list the member's loans.")
SLIP = "The desk shall print a slip that lists every item the member holds."


class Sink:
    """A stream of bytes, as reqlint's `write` takes one."""

    def __init__(self):
        self.buffer = io.BytesIO()

    def flush(self):
        pass


class Raise(Desk):
    def setUp(self):
        Desk.setUp(self)
        self.p = props()
        self.plog = os.path.join(self.keydir, "proposals.jsonl")

    def raised(self, *argv, **env):
        env.setdefault("AGENTIK_SPEC_DATE", DATE)
        p = self.run_tool("raise", "desk", *argv, **env)
        self.assertEqual((p.returncode, p.stderr), (0, b""), (p.stdout, p.stderr))
        return p.stdout.decode("utf-8")

    def records(self):
        if not os.path.exists(self.plog):
            return []
        return [json.loads(x) for x in self.read(self.plog).decode("utf-8").splitlines()]

    def kept(self, code, *argv, cwd=None):
        """A refused run: its exit, its stdout and stderr, and the temp folder as it was."""
        before = self.snapshot()
        p = self.run_tool("raise", *argv, cwd=cwd)
        self.assertEqual(p.returncode, code, (p.stdout, p.stderr))
        self.assertEqual(self.snapshot(), before)
        if code == 2:
            self.assertEqual(len(p.stderr.splitlines()), 1, p.stderr)
            self.assertTrue(p.stderr.startswith(b"raise: "), p.stderr)
            if "--json" in argv:
                obj = json.loads(p.stdout)
                self.assertEqual((obj["schema"], obj["ok"]), ("agentik.spec.raise/1", False))
            else:
                self.assertEqual(p.stdout, b"")
        return p


class Line1TheVerb(Raise):
    def test_a_question_is_p1_a_second_is_p2_and_a_dry_run_names_the_id(self):
        self.take(desk(1))
        argv = ("--kind", "question", "--against", "R1.4", "--from", "conversion",
                "--reason", "Two readings of the tier's limit hold.", "--proposed", R1_4)
        self.assertEqual(self.raised(*argv),
                         "raise: desk revision 1: P1 appended to "
                         "requirements/desk/proposals.jsonl\n")
        self.assertEqual(self.read(self.plog), self.p.record_bytes(
            "desk", "P1", 1, DATE, "question", ["R1.4"], "conversion",
            "Two readings of the tier's limit hold.", R1_4))
        before = self.snapshot()
        self.assertEqual(self.raised(*(argv + ("--dry-run",))),
                         "raise: desk revision 1: P2 would be appended to "
                         "requirements/desk/proposals.jsonl\n")
        self.assertEqual(self.snapshot(), before)
        self.raised(*argv)
        self.assertEqual([x["id"] for x in self.records()], ["P1", "P2"])
        self.assertEqual(len(self.p.read_log(self.plog, "desk")), 2)

    def test_each_kind_with_the_most_and_the_least_it_may_hold(self):
        self.take(desk(1))
        least = {"question": ["--against", "R1.1"], "cannot-meet": ["--against", "R1.1"],
                 "diverged": ["--against", "Q1"], "uncovered": ["--proposed", SLIP],
                 "remark": []}
        most = {"question": ["--against", "R1.1", "--against", "R1.2", "--against", "Q1"],
                "cannot-meet": ["--against", "R1.5", "--proposed", SLIP],
                "diverged": ["--against", "R1.5", "--proposed", SLIP],
                "uncovered": ["--against", "R1.5", "--proposed", SLIP],
                "remark": ["--against", "R1.5", "--proposed", SLIP]}
        n = 0
        for table in (least, most):
            for kind, more in table.items():
                with self.subTest(kind=kind, more=more):
                    self.raised("--kind", kind, "--from", "a person", "--reason", "Said so.",
                                *more)
                    n += 1
                    rec = self.records()[-1]
                    self.assertEqual((rec["id"], rec["kind"]), ("P%d" % n, kind))
                    self.assertEqual(rec["against"], more[1::2] if "--proposed" not in more
                                     else [v for v in more[1::2] if v != SLIP])
                    self.assertEqual(rec["proposed"], SLIP if SLIP in more else None)
        self.assertEqual(len(self.p.read_log(self.plog, "desk")), 10)

    def test_an_id_given_twice_counts_once_and_a_reason_of_three_lines_is_one(self):
        self.take(desk(1))
        self.raised("--kind", "question", "--against", "R1.1", "--against=R1.1", "--from",
                    "row 4", "--reason", "  The tier's limit\nis read two ways\r\n\n  by staff. ")
        rec = self.records()[0]
        self.assertEqual(rec["against"], ["R1.1"])
        self.assertEqual(rec["reason"], "The tier's limit is read two ways by staff.")

    def test_uncovered_and_remark_with_no_id_and_with_one(self):
        self.take(desk(1))
        self.raised("--kind", "uncovered", "--from", "a failed test", "--reason", "It does.",
                    "--proposed", SLIP)
        self.raised("--kind", "uncovered", "--against", "R1.5", "--from", "a failed test",
                    "--reason", "It does.", "--proposed", SLIP)
        self.raised("--kind", "remark", "--from", "a person", "--reason", "Keep it short.")
        self.raised("--kind", "remark", "--against", "R2.1", "--from", "a person",
                    "--reason", "Keep it short.")
        self.assertEqual([x["against"] for x in self.records()], [[], ["R1.5"], [], ["R2.1"]])

    def test_the_date_is_the_intakes_date_variable(self):
        self.take(desk(1))
        self.raised("--kind", "remark", "--from", "a person", "--reason", "Later.",
                    AGENTIK_SPEC_DATE="2027-01-02")
        self.assertEqual(self.records()[0]["date"], "2027-01-02")
        before = self.snapshot()
        p = self.run_tool("raise", "desk", "--kind", "remark", "--from", "a", "--reason", "b",
                          AGENTIK_SPEC_DATE="2027-02-30")
        self.assertEqual((p.returncode, p.stdout), (2, b""))
        self.assertIn(b"AGENTIK_SPEC_DATE", p.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_json_is_one_object_of_the_raise_schema(self):
        self.take(desk(1))
        p = self.run_tool("raise", "desk", "--kind", "question", "--against", "R1.4", "--from",
                          "conversion", "--reason", "Two readings.", "--json",
                          AGENTIK_SPEC_DATE=DATE)
        self.assertEqual((p.returncode, p.stderr), (0, b""))
        obj = json.loads(p.stdout)
        self.assertEqual(p.stdout.count(b"\n"), 1)
        self.assertEqual((obj["schema"], obj["ok"], obj["tool"], obj["key"], obj["revision"],
                          obj["written"], obj["log"]),
                         ("agentik.spec.raise/1", True, "spec", "desk", 1, True,
                          os.path.realpath(self.plog)))
        self.assertEqual(obj["record"], self.records()[0])
        p = self.run_tool("raise", "desk", "--kind", "remark", "--from", "a", "--reason", "b",
                          "--json", "--dry-run")
        self.assertEqual((json.loads(p.stdout)["written"], json.loads(p.stdout)["record"]["id"]),
                         (False, "P2"))


class Line2Refusals(Raise):
    GOOD = ("--from", "conversion", "--reason", "Two readings.")

    def test_exit_1_no_intake_line_an_id_the_last_line_lacks_or_of_no_form(self):
        self.write(os.path.join(self.keydir, "intake.jsonl"), b"")
        p = self.kept(1, "desk", "--kind", "remark", *self.GOOD)
        self.assertEqual(p.stdout, b"raise: desk: no revision of this key is taken in\n")
        self.take(desk(1))
        for value, said in (("R9.9", b"raise: desk: R9.9: not in revision 1, the last taken in"),
                            ("R1", b"raise: desk: R1: not of the form of a sentence or a quality"),
                            ("G1", b"raise: desk: G1: not of the form of a sentence or a quality"),
                            ("?1", b"raise: desk: ?1: not of the form of a sentence or a quality")):
            with self.subTest(value=value):
                p = self.kept(1, "desk", "--kind", "question", "--against", value, *self.GOOD)
                self.assertEqual(p.stdout, said + b"\n")
        p = self.kept(1, "desk", "--kind", "question", "--against", "R9.9", "--json",
                      *self.GOOD)
        obj = json.loads(p.stdout)
        self.assertEqual((obj["written"], obj["record"], obj["refused"]),
                         (False, None, [{"id": "R9.9",
                                         "reason": "not in revision 1, the last taken in"}]))

    def test_a_proposed_sentence_with_no_keyword_or_two_is_refused_and_a_warning_passes(self):
        self.take(desk(1))
        for text, said in (("The desk prints a slip.", b"shall: a sentence holds the word "),
                           ("The desk shall print a slip it shall keep.", b"shall: "),
                           ("The desk shall print a slip etc.", b"phrase: `etc`")):
            with self.subTest(text=text):
                p = self.kept(1, "desk", "--kind", "uncovered", "--proposed", text, *self.GOOD)
                self.assertTrue(p.stdout.startswith(b"raise: desk: the proposed sentence: "
                                                    + said), p.stdout)
        p = self.run_tool("raise", "desk", "--kind", "uncovered", "--proposed",
                          "The desk shall print the slip fast.", *self.GOOD)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr, b"raise: desk: warning: the proposed sentence: vague: "
                                   b"`fast`, a vague word: give a number or a test\n")
        self.assertEqual(self.records()[0]["proposed"], "The desk shall print the slip fast.")

    def test_usage_errors_exit_2_on_one_stderr_line(self):
        self.take(desk(1))
        cases = (
            (("desk", "--kind", "wish") + self.GOOD, b"--kind `wish` is none of"),
            (("desk", "--against", "R1.1") + self.GOOD, b"give --kind"),
            (("desk", "--kind", "remark", "--reason", "b"), b"give --from"),
            (("desk", "--kind", "remark", "--from", "a"), b"give --reason"),
            (("desk", "--kind", "remark", "--from", "", "--reason", "b"), b"--from takes one"),
            (("desk", "--kind", "remark", "--from", "a\tb", "--reason", "b"), b"--from takes"),
            (("desk", "--kind", "remark", "--from", "a", "--reason", " \n "), b"--reason takes"),
            (("desk", "--kind", "remark", "--from", "a", "--reason", "a\x1bb"),
             b"--reason takes"),
            (("desk", "--kind", "uncovered", "--proposed", "") + self.GOOD,
             b"--proposed takes a sentence"),
            (("desk", "--kind", "question", "--against", "") + self.GOOD,
             b"--against takes an id"),
            (("desk", "--kind", "question") + self.GOOD, b"--kind question names one or more"),
            (("desk", "--kind", "diverged") + self.GOOD, b"--kind diverged names one or more"),
            (("desk", "--kind", "uncovered") + self.GOOD, b"--kind uncovered needs --proposed"),
            (("desk", "--kind", "question", "--against", "R1.1", "--against", "R1.2",
              "--proposed", SLIP) + self.GOOD, b"--proposed names at most one id"),
            (("desk", "--kind", "remark", "--kind", "remark") + self.GOOD, b"--kind is given"),
            (("desk", "--kind", "remark", "--to", "a/1.1") + self.GOOD, b"no option `--to`"),
            (("desk", "R1.1", "--kind", "remark") + self.GOOD, b"one key"),
            (("--kind", "remark") + self.GOOD, b"name a key"),
            (("desk", "--kind"), b"--kind needs a value"),
            (("desk", "--kind", "remark", "--from", "--reason", "b"), b"--from needs a value"),
        )
        for argv, said in cases:
            for more in ((), ("--json",), ("--dry-run",)):
                with self.subTest(argv=argv, more=more):
                    p = self.kept(2, *(argv + more))
                    self.assertIn(said, p.stderr)

    def test_the_places_as_the_allocation_writer_has_them(self):
        for argv, said in ((("Desk",), b"is no key"), (("till",), b"key `till` has no folder")):
            with self.subTest(argv=argv):
                p = self.kept(2, *(argv + ("--kind", "remark") + self.GOOD))
                self.assertIn(said, p.stderr)
        self.take(desk(1))
        outside = os.path.join(self.tmp, "elsewhere.jsonl")
        self.write(outside, b"")
        os.symlink(outside, self.plog)
        p = self.kept(2, "desk", "--kind", "remark", *self.GOOD)
        self.assertIn(b"the proposals log", p.stderr)
        self.assertIn(b"leads out of", p.stderr)
        os.remove(self.plog)
        nowhere = os.path.join(self.tmp, "nowhere")
        os.makedirs(nowhere)
        p = self.kept(2, "desk", "--kind", "remark", *self.GOOD, cwd=nowhere)

    def test_a_log_the_reader_refuses_or_above_the_intake_is_exit_2(self):
        self.take(desk(1))
        self.write(self.plog, b"{\n")
        p = self.kept(2, "desk", "--kind", "remark", *self.GOOD)
        self.assertIn(b"proposals.jsonl: line 1 is not JSON", p.stderr)
        self.write(self.plog, self.p.record_bytes("desk", "P1", 2, DATE, "remark", [], "a",
                                                  "b", None))
        p = self.kept(2, "desk", "--kind", "remark", *self.GOOD)
        self.assertIn(b"desk: the proposals log's last line is at revision 2, above the "
                      b"intake log's last revision, 1; nothing written", p.stderr)


class CutShort(Raise):
    def test_a_write_cut_short_leaves_the_logs_bytes(self):
        self.take(desk(1))
        self.raised("--kind", "remark", "--from", "a", "--reason", "b")
        good = self.read(self.plog)
        real, here = os.write, os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(self.repo)
        out, err = Sink(), Sink()
        with mock.patch("os.write", lambda fd, data: real(fd, data[:7])):
            code = self.p.main(["desk", "--kind", "remark", "--from", "a", "--reason", "b"],
                               out, err, env={"AGENTIK_SPEC_DATE": DATE})
        self.assertEqual((code, out.buffer.getvalue()), (2, b""))
        self.assertIn(b"cannot append to the proposals log", err.buffer.getvalue())
        self.assertEqual(self.read(self.plog), good)
