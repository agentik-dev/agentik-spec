"""The proof tests that waited for `adopt`, carried with their stores made by `adopt` from an
export the test writes: the ledger tool's milestone-row tests R2 (`--manual`), R3 (a milestone
accepted twice) and R4's first three (the refusals before the lock end with `nothing
written`). Fixtures A to D are sb2's, each record taken over from an export of ADRs 3, 4 and 9.
"""

import json
import os
import subprocess
import tempfile

from spec import record as rec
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
