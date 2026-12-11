"""Packet s4a-allocation, the fixture: `tests/fixtures/requirements/desk/allocation.jsonl` and
two statements lists beside it, `statements-<repo>.json`, of made-up repos.

The writer's commands for each line that is no proposal give the fixture's bytes, after the
intake of revisions 1 and 2; a line to a proposal is appended as it stands, since the writer of
such a line is a later row's. `--check` on the fixture exits 0 with the closing line's counts;
with one line removed it names that id `owed`. Every run is a child process in a temp git
checkout with a temp home.
"""

import json
import os

from tests.test_s2_intake import DESK, Checkout, desk

ALLOCATION = os.path.join(DESK, "allocation.jsonl")
LISTS = [os.path.join(DESK, "statements-counter-app.json"),
         os.path.join(DESK, "statements-till-service.json")]
CLOSING = ("allocation: loans revision 2: 24 allocated, 0 by choices alone, 1 deferred, "
           "2 to a proposal, 0 held, 0 owed\n")
SPARE = ("unallocated: counter-app/4: counter-app/4.1 counter-app/4.2\n"
         "unallocated: till-service/4: till-service/4.1 till-service/4.2\n")


def fixture_lines():
    with open(ALLOCATION, "rb") as fh:
        data = fh.read()
    return data, [json.loads(x) for x in data.decode("utf-8").split("\n") if x]


def commands(lines):
    """The writer's runs, in order: each run of lines of one revision, date and target as
    {"step": (revision, date, target), "ids": [...]}, and a line to a proposal alone as
    {"proposal": line}."""
    found = []
    for line in lines:
        target = dict((k, line[k]) for k in ("statements", "choices", "deferred", "proposal")
                      if k in line)
        if "proposal" in target:
            found.append({"proposal": line})
            continue
        step = (line["revision"], line["date"], target)
        if found and found[-1].get("step") == step:
            found[-1]["ids"].append(line["id"])
        else:
            found.append({"step": step, "ids": [line["id"]]})
    return found


def argv_of(target):
    argv = []
    for value in target.get("statements", []):
        argv += ["--to", value]
    for value in target.get("choices", []):
        argv += ["--choice", value]
    if "deferred" in target:
        argv += ["--defer", target["deferred"]]
    return argv


class TheFixture(Checkout):
    def setUp(self):
        Checkout.setUp(self)
        from tests.test_s4a_allocation_line import alloc
        self.allocation = alloc()
        self.alog = os.path.join(self.keydir, "allocation.jsonl")
        # the proposals the lines to P1 and P2 name (packet s4b-raise, R7)
        from tests.test_s4b_proposals_reader import props
        self.write(os.path.join(self.keydir, "proposals.jsonl"), b"".join(
            props().record_bytes("loans", "P%d" % n, 1, "2026-12-01", "question", [id_],
                                 "conversion", "Two readings.", None)
            for n, id_ in ((1, "R3.5"), (2, "R6.2"))))

    def check(self, code, *argv):
        p = self.run_tool("allocation", "--check", *argv)
        self.assertEqual((p.returncode, p.stderr), (code, b""), p.stdout)
        return p.stdout.decode("utf-8")

    def test_the_writers_commands_give_the_fixtures_bytes(self):
        data, lines = fixture_lines()
        self.assertEqual(sorted(set(x["revision"] for x in lines)), [1, 2])
        self.taken(desk(1))
        for run in commands(lines):
            if "proposal" in run:
                line = run["proposal"]
                with open(self.alog, "ab") as fh:
                    fh.write(self.allocation.line_bytes(
                        "loans", line["id"], line["revision"], line["date"],
                        {"proposal": line["proposal"]}))
                continue
            revision, date, target = run["step"]
            if revision == 2 and len(self.allocation.intake.read_log(self.log, "loans")) == 1:
                self.taken(desk(2))
            p = self.run_tool("allocation", "loans", *(run["ids"] + argv_of(target)),
                              AGENTIK_SPEC_DATE=date)
            self.assertEqual((p.returncode, p.stderr), (0, b""), p.stdout)
        self.assertEqual(self.read(self.alog), data)
        self.assertEqual(self.check(0, "loans", "--statements", LISTS[0], "--statements",
                                    LISTS[1]), SPARE + CLOSING)

    def test_the_shape_two_proposals_a_held_quality_and_statements_serving_two_ids(self):
        _data, lines = fixture_lines()
        first = [x for x in lines if x["revision"] == 1]
        self.assertEqual(sorted(x["proposal"] for x in first if "proposal" in x), ["P1", "P2"])
        self.assertNotIn("Q2", [x["id"] for x in first])
        self.assertEqual([x["id"] for x in lines if x["revision"] == 2], ["R1.4", "R5.2", "Q2"])
        repos = [set(v.split("/")[0] for v in x["statements"]) for x in first
                 if "statements" in x]
        self.assertGreaterEqual(len([r for r in repos if len(r) == 2]), 2)
        named = [v for x in first for v in x.get("statements", [])]
        self.assertGreaterEqual(len(set(v for v in named if named.count(v) > 1)), 2)
        for path in LISTS:
            with open(path, encoding="utf-8") as fh:
                obj = json.load(fh)
            self.assertEqual("statements-%s.json" % obj["repo"], os.path.basename(path))

    def test_check_on_the_fixture_exits_0_and_one_line_removed_is_owed(self):
        self.taken(desk(1))
        self.taken(desk(2))
        data, _lines = fixture_lines()
        self.write(self.alog, data)
        lists = ["--statements", LISTS[0], "--statements", LISTS[1]]
        self.assertEqual(self.check(0, "loans", *lists), SPARE + CLOSING)
        self.assertEqual(self.check(0, *lists), SPARE + CLOSING)
        kept = [x for x in data.split(b"\n") if x and b'"id":"R2.3"' not in x]
        self.write(self.alog, b"".join(x + b"\n" for x in kept))
        self.assertEqual(self.check(1, "loans", *lists),
                         "allocation: loans: R2.3: owed since revision 1\n"
                         "unallocated: counter-app/2: counter-app/2.2\n" + SPARE
                         + CLOSING.replace("24 allocated", "23 allocated").replace(
                             "0 owed", "1 owed"))
