"""The proof tests that waited for `adopt`, carried with their stores made by `adopt` from an
export the test writes: the ledger tool's milestone-row tests. R2 (`--manual`), R3 (a milestone
accepted twice) and R4 (the refusals before the lock end with `nothing written`) use sb2's
fixtures A to D, each record taken over from an export of ADRs 3, 4 and 9. M1R1 uses the
ledger tool's fixture L, its import and its conversion of ADRs 2 and 3, as an export.
"""

import json
import os
import subprocess
import tempfile

from spec import adopt, record as rec
from spec import speclog
from tests.test_sb2_milestone_accept import Base as AcceptBase
from tests.test_sb2_milestone_open import ACCEPT1, OPEN1, git
from tests.test_sb2_trace import ADR3, ADR4, ADR9, DIAG, DUMPS
from tests.sb2_fixture import snapshot

TAGS = {"tag-adr": "spec", "tag-reverses": "reverses-spec", "tag-milestone": "milestone",
        "tag-pending": "pending", "tag-manual": "manual"}


def ledger_adr(parsed, status):
    statements, retires = [], []
    for op in parsed.operations:
        if op.adds:
            statements.append({"id": op.adds, "text": op.sentence,
                               "rewords": list(op.removes) if op.kind == "rewords" else [],
                               "replaces": list(op.removes) if op.kind == "replaces" else []})
        else:
            retires.extend({"id": old, "unbuilt": op.kind == "unbuilt"} for old in op.removes)
    return {"adr": parsed.number, "title": parsed.title, "area": parsed.area,
            "date": parsed.date, "source": "the owner", "status": status,
            "digest": "sha256:" + "0" * 64, "proof": None, "supersedes": [],
            "superseded_by": None, "prose": False, "statements": statements,
            "retires": retires, "coverage": None}


def export_of(b):
    """The export of ADRs 3, 4 and 9 accepted in turn, milestone 1 opened and accepted
    between 4 and 9 where `b`."""
    parsed = {number: rec.parse(text) for number, text in ((3, ADR3), (4, ADR4), (9, ADR9))}
    events = []
    for number in (3, 4, 9):
        if number == 9 and b:
            events += [json.loads(OPEN1), json.loads(ACCEPT1)]
        events.append({"event": "accept", "adr": number, "date": "2027-03-01",
                       "digest": "sha256:" + "0" * 64, "adds": list(parsed[number].adds),
                       "retires": list(parsed[number].removes)})
    spec_events = [dict(e, event="adopt", spec=e["adr"], **{"as": "accept"})
                   if e["event"] == "accept" else e for e in events]
    state = speclog._fold(parsed, spec_events)
    in_force = [{"id": i, "text": s, "adr": n, "area": a}
                for i, (s, n, a) in sorted(state.live.items(), key=lambda x: rec.ident_key(x[0]))]
    removed = [{"id": i, "how": how, "by": n, "into": [by] if by else []}
               for i, (how, by, n) in sorted(state.removed.items(),
                                            key=lambda x: rec.ident_key(x[0]))]
    adrs = [ledger_adr(parsed[n], state.status(n)) for n in (3, 4, 9)]
    milestones = [{"milestone": 1, "title": "Dumps and tags", "open": 3, "accept": 4,
                   "log": 3}] if b else []
    return {"schema": "agentik.decisions.statements-export/1", "tags": TAGS, "next": 10,
            "adrs": adrs, "log": [{"line": i, "event": e} for i, e in enumerate(events, 1)],
            "milestones": milestones, "in_force": in_force, "removed": removed}


class Base(AcceptBase):

    def build(self, b=False):
        """Fixture A, or B with `b`, its store made by `adopt`."""
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="spec-sb3-"))
        self.addCleanup(subprocess.run, ["rm", "-rf", self.tmp])
        self.repo = os.path.join(self.tmp, "spoold")
        os.makedirs(self.repo)
        git(self.repo, "init", "-q", "-b", "main")
        os.chdir(self.repo)
        path = os.path.join(self.tmp, "export.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(export_of(b), handle)
        self.ok("adopt", path)
        self.write("features/diag.feature", DIAG)
        self.write("features/dumps.feature", DUMPS)
        return self.repo


class R2(Base):
    """`--manual` counts a `@manual` test that no report shows failed; `--no-results` alone
    counts none."""

    def test_r2_manual_counts_no_failed_manual_test(self):
        self.build_d()
        self.edit("features/diag.feature", "  @spec-9.1\n", "  @spec-9.1 @manual\n")
        self.assertEqual(self.reasons("--results", self.report((15,), (7,)), "--manual",
                                      "an operator"),
                         ["features/diag.feature:7 did not pass"])

    def test_r2_no_results_alone_counts_no_manual_test(self):
        self.build_d()
        self.edit("features/diag.feature", "  @spec-9.1\n", "  @spec-9.1 @manual\n")
        self.assertEqual(self.reasons("--no-results"),
                         ["features/diag.feature:7 is @manual, and --manual names who "
                          "checked it"])

    def test_r2_no_results_with_manual_counts_it(self):
        self.build_d()
        self.edit("features/diag.feature", "  @spec-9.1\n", "  @spec-9.1 @manual\n")
        event = self.accepted("--no-results", "--manual", "an operator")
        self.assertEqual(event["manual"], "an operator")


class R3(Base):
    """`log --milestone M` on a log that accepts M twice."""

    def test_r3_a_milestone_accepted_twice(self):
        self.build_d()
        event = self.accepted("--no-results")
        speclog.append(self.log, dict(event, date="2027-04-01"))
        code, out, err = self.run_cli("render", "--check")
        said = [line for line in (out + err).splitlines() if "accepted again" in line]
        self.assertEqual(len(said), 1, out + err)
        line = said[0][said[0].index(speclog.LOG):]
        self.assertEqual(self.run_cli("log", "--milestone", "2"), (1, "", "log: %s\n" % line))
        self.assertEqual(self.run_cli("log", "--milestone", "1")[0], 0)


class R4(Base):
    """The refusals before the lock end with `nothing written`."""

    def refusal(self, *argv):
        before = snapshot(self.tmp)
        code, out, err = self.accepting(*argv)
        self.assertEqual((code, out), (2, ""), err)
        self.assertEqual(snapshot(self.tmp), before)
        said = err.strip().splitlines()[-1].strip()
        self.assertTrue(said.startswith("milestone accept: "), err)
        self.assertTrue(said.endswith("; nothing written"), err)
        self.assertEqual(said.count("nothing written"), 1, err)
        return said

    def test_r4_settings(self):
        self.build_d()
        self.front("features: features, features")
        self.assertIn("names features twice", self.refusal("--no-results"))

    def test_r4_read_tests(self):
        self.build_d()
        self.front("features: nowhere")
        self.assertIn("which is not a folder", self.refusal("--no-results"))

    def test_r4_cucumber_read(self):
        self.build_d()
        bad = os.path.join(self.tmp, "bad.json")
        with open(bad, "w", encoding="utf-8") as handle:
            handle.write("{")
        self.assertIn("not JSON", self.refusal("--results", bad))


# The ledger tool's fixture L imported, and its ADRs 2 and 3 converted, as an export: the
# statement `N.0` of each entry in force, and the files the conversion writes.
SOURCE = "the owner"
SENTENCE1 = ("The daemon keeps three limits: (1) at most ten jobs queued; (2) at most one "
             "printer per job; (3) no job older than a day.")
SENTENCE2 = "Each limit is a setting."
S24 = "`spoold` MUST log each job it drops."
PRINCIPLES = ("Two principles hold.", "First, a job keeps its order.",
              "Second, a failed job is retried once, as RULE7 (2) asks.")
FOLDER = ("The folder moved on 2026-01-05.", "Commit 3f2a9c1 holds the change.",
          "The daemon MUST keep the folder.", "It reads `/var/spool/spoold/jobs` at start.")
IMPORTED = {
    1: ("Queue first", "Every session", "`spoold` writes each job to the queue before it "
        "prints. A job that fails stays in the queue."),
    2: ("Three limits", "Build", SENTENCE1 + " " + SENTENCE2),
    3: ("Two principles", "Build", " ".join(PRINCIPLES)),
    4: ("Spool folder", "Build", " ".join(FOLDER))}
D2_STATEMENTS = (("2.1", "`spoold` MUST queue at most ten jobs, as `queue_max` sets."),
                 ("2.2", "`spoold` MUST give a job at most one printer, as `printers_max` "
                         "sets."),
                 ("2.3", "`spoold` MUST drop a job older than a day, as `age_max` sets."),
                 ("2.4", S24))
D2_COVERAGE = ("- 2.1 to 2.3: %s\n- dropped (restates the settings file): %s"
               % (SENTENCE1, SENTENCE2))
D3_COVERAGE = "\n".join("- context: " + sentence for sentence in PRINCIPLES)
LIMITS = ("@milestone-1 @milestone-2 @milestone-3\nFeature: Limits\n\n"
          "  Scenario: A job waits\n    Then the job waits\n")
REVERSAL = ("\n  @reverses-spec-2.0\n  Scenario: The settings file is not restated\n"
            "    Then nothing restates it\n")
ADDED = "2.4   uncited"
DROPPED = "2.0   dropped by spec record 2's conversion; no reversing test"
ZERO = "sha256:" + "0" * 64


def converted_item(number):
    """ADR `number` of fixture L as the export gives it once converted: 2 to 2.1 to 2.4, 2.4
    from no sentence of 2.0; 3 to no statement."""
    title, area, _ = IMPORTED[number]
    item = {"adr": number, "title": title, "area": area, "date": "2026-01-%02d" % (number + 1),
            "source": SOURCE, "status": "accepted", "digest": ZERO, "proof": None,
            "supersedes": [], "superseded_by": None, "prose": False, "statements": [],
            "retires": [], "coverage": None}
    if number == 2:
        item.update(statements=[{"id": i, "text": t, "rewords": [], "replaces": []}
                                for i, t in D2_STATEMENTS], coverage=D2_COVERAGE)
    elif number == 3:
        item.update(status="superseded", coverage=D3_COVERAGE)
    else:
        text = IMPORTED[number][2]
        item.update(status="imported", statements=[{"id": "%d.0" % number, "text": text,
                                                    "rewords": [], "replaces": []}])
    return item


def conversion_export(steps):
    """Fixture L's export: its import, then each of `steps` in turn, `("open", M, title)`,
    `("accept", M)` or `("convert",)`, which converts ADRs 2 and 3. The views `in_force`
    and `removed` are the fold's of the records and lines the export names."""
    converted = ("convert",) in steps
    items = [converted_item(n) if converted and n in (2, 3) else
             converted_item(n) if n in (1, 4) else
             dict(converted_item(1), adr=n, title=IMPORTED[n][0], area=IMPORTED[n][1],
                  statements=[{"id": "%d.0" % n, "text": IMPORTED[n][2], "rewords": [],
                               "replaces": []}])
             for n in (1, 2, 3, 4)]
    events = [{"event": "migrate", "date": "2026-12-01"}]
    events += [{"event": "import", "adr": n, "date": "2026-12-01", "digest": ZERO,
                "adds": ["%d.0" % n], "retires": [], "source": "the import"}
               for n in (1, 2, 3, 4)]
    milestones = {}
    for step in steps:
        if step[0] == "open":
            events.append({"event": "milestone-open", "milestone": step[1],
                           "date": "2026-12-05", "title": step[2]})
            milestones[step[1]] = {"milestone": step[1], "title": step[2],
                                   "open": len(events), "accept": None, "log": None}
        elif step[0] == "accept":
            events.append({"event": "milestone-accept", "milestone": step[1],
                           "date": "2026-12-05", "digest": ZERO, "source": SOURCE,
                           "commits": {"features": "0123abc", "docs": None},
                           "log": len(events)})
            milestones[step[1]].update(accept=len(events), log=len(events) - 1)
        else:
            events.append({"event": "convert", "adr": 2, "date": "2026-12-09",
                           "digest": ZERO, "adds": [i for i, _ in D2_STATEMENTS],
                           "retires": ["2.0"], "source": "the owner's conversion"})
            events.append({"event": "convert", "adr": 3, "date": "2026-12-09",
                           "digest": ZERO, "adds": [], "retires": ["3.0"],
                           "source": "the owner's conversion"})
    parsed = {item["adr"]: rec.parse(adopt.record_text(item, SOURCE)) for item in items}
    spec_events = []
    for each in events:
        if each["event"] in ("import", "convert"):
            spec_events.append({"event": "adopt", "spec": each["adr"], "date": each["date"],
                                "digest": ZERO, "adds": each["adds"],
                                "retires": each["retires"], "source": each["source"],
                                "as": each["event"]})
        elif each["event"] == "milestone-accept":
            # the spec log holds no line for `migrate`
            spec_events.append(dict(each, log=each["log"] - 1))
        elif each["event"] != "migrate":
            spec_events.append(each)
    state = speclog._fold(parsed, spec_events)
    in_force = [{"id": i, "text": s, "adr": n, "area": a}
                for i, (s, n, a) in sorted(state.live.items(), key=lambda x: rec.ident_key(x[0]))]
    removed = [{"id": i, "how": how, "by": n,
                "into": sorted(state.reworded.get(i, ())) if how == "rewords" and by is None
                else [by] if by else []}
               for i, (how, by, n) in sorted(state.removed.items(),
                                            key=lambda x: rec.ident_key(x[0]))]
    return {"schema": "agentik.decisions.statements-export/1", "tags": TAGS, "next": 5,
            "adrs": items, "log": [{"line": i, "event": e} for i, e in enumerate(events, 1)],
            "milestones": [milestones[m] for m in sorted(milestones)], "in_force": in_force,
            "removed": removed}


class Conversion(Base):
    """Fixture L imported, its milestones and its conversion of ADRs 2 and 3, taken over by
    `adopt`; `features/limits.feature` written and every file committed."""

    def build_l(self, *steps):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="spec-sb3-"))
        self.addCleanup(subprocess.run, ["rm", "-rf", self.tmp])
        self.repo = os.path.join(self.tmp, "spoold")
        os.makedirs(self.repo)
        git(self.repo, "init", "-q", "-b", "main")
        os.chdir(self.repo)
        path = os.path.join(self.tmp, "export.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(conversion_export(steps), handle)
        self.ok("adopt", path)
        self.write("features/limits.feature", LIMITS)
        self.commit()
        return self.repo

    def first(self, *more):
        """Milestone 1 opened and accepted, then `more`."""
        return self.build_l(("open", 1, "First"), ("accept", 1), *more)

    def milestone(self, *argv, code=0):
        said = self.run_cli("milestone", *argv)
        self.assertEqual(said[0], code, (argv,) + said)
        return said

    def log_of(self, number):
        code, out, err = self.run_cli("log", "--milestone", str(number))
        self.assertEqual((code, err), (0, ""), out)
        return out

    def commit(self):
        self.committed()


class M1R1(Conversion):
    """The ledger tool's m1 R1: before N's convert line a milestone's view holds N.0, rebuilt
    from the coverage rows."""

    def test_r1_log_milestone_is_the_same_after_a_conversion(self):
        self.first()
        before = self.log_of(1)
        for ident in ("1.0", "2.0", "3.0", "4.0"):
            self.assertIn("%s   in force\n" % ident, before)
        self.first(("convert",))
        self.assertEqual(self.log_of(1), before)

    def test_r1_the_first_milestone_opened_after_owes_new_and_dropped(self):
        self.first(("convert",))
        out = self.milestone("open", "2", "--title", "Second")[1]
        lines = out.splitlines()
        self.assertEqual(lines[1:5], ["added since milestone 1's acceptance:", ADDED,
                                      "removed since milestone 1's acceptance:", DROPPED])
        for ident in ("2.1", "2.2", "2.3", "3.0"):
            self.assertNotIn(ident, out)
        self.assertEqual(self.milestone("open", "2")[1], "\n".join(lines[:5]) + "\n"
                         + "".join(line + "\n" for line in lines[5:]
                                   if not line.startswith("gate")))
        skeleton = self.milestone("open", "2", "--skeleton")[1].splitlines()
        self.assertEqual(skeleton[2:], ["", "  @spec-2.4", "  Rule: 2.4 " + S24, "",
                                        "  @reverses-spec-2.0",
                                        "  Rule: 2.0 no longer holds: " + SENTENCE2])
        self.commit()
        # the proof page's exit for a refused acceptance is 1, where the ledger tool's is 2
        said = self.milestone("accept", "2", "--source", SOURCE, "--no-results", code=1)
        self.assertIn("milestone accept: 2.0 dropped by spec record 2's conversion; no "
                      "reversing test passed\n", said[2])
        self.write("features/limits.feature", LIMITS + REVERSAL)
        self.commit()
        out = self.milestone("open", "2")[1]
        self.assertIn("2.0   dropped by spec record 2's conversion; reversed by "
                      "features/limits.feature:8\n", out)
        self.milestone("accept", "2", "--source", SOURCE, "--no-results")

    def test_r1_a_milestone_opened_before_owes_nothing_and_the_next_owes_it(self):
        self.first(("open", 2, "Second"), ("convert",))
        out = self.milestone("open", "2")[1]
        self.assertNotIn("since", out)
        self.milestone("accept", "2", "--source", SOURCE, "--no-results")
        self.milestone("open", "3", "--title", "Third")
        out = self.milestone("open", "3")[1].splitlines()
        self.assertEqual(out[1:5], ["added since milestone 2's acceptance:", ADDED,
                                    "removed since milestone 2's acceptance:", DROPPED])
        log = self.log_of(2)
        self.assertIn("2.4   in force\n", log)
        self.assertNotIn("2.0", log)

    def test_r1_n2_a_milestone_accepted_after_the_conversion_delivers_it(self):
        """Milestone 1, opened before the conversion and accepted after it, owes and
        delivers the converted statements; milestone 2 owes none of them."""
        self.build_l(("open", 1, "First"), ("convert",))
        out = self.milestone("open", "1")[1]
        self.assertIn("added since the log's start:\n", out)
        for ident in ("2.1", "2.2", "2.3", "2.4"):
            self.assertIn(ident, out)
        self.milestone("accept", "1", "--source", SOURCE, "--no-results")
        self.assertIn("2.4   in force\n", self.log_of(1))
        out = self.milestone("open", "2", "--title", "Second")[1]
        self.assertNotIn("since", out)
        self.assertNotIn("2.0", out)
        self.assertNotIn("2.4", out)
        self.commit()
        self.milestone("accept", "2", "--source", SOURCE, "--no-results")
