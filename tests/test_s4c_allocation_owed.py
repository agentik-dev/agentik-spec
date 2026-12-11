"""`owed` by a closed proposal: each id a closed proposal's `against` holds is owed until a line
at a revision not below the close's accounts for it, whatever its line in force names; a line
that names a closed proposal accounts for nothing, and a proposal closed `removed` owes nothing.

Every run is a child process in a temp home, inside a git checkout under the test's temp folder,
with the user's git configuration switched off.
"""

import json

from tests.test_s2_intake import desk
from tests.test_s4a_allocation_check import ALL_BUT_HELD, closing
from tests.test_s4a_allocation_line import line
from tests.test_s4b_allocation_proposal import DATE, Proposal

N = len(ALL_BUT_HELD)


class Owed(Proposal):
    def setUp(self):
        Proposal.setUp(self)
        self.take(desk(1))
        self.all_to("counter/2.2")
        self.raise_("--kind", "diverged", "--against", "R1.2")
        self.raise_("--kind", "question", "--against", "R1.3")
        self.raise_("--kind", "cannot-meet", "--against", "R2.1")
        self.raise_("--kind", "question", "--against", "R2.3")
        self.take(desk(1).replace(b"revision: 1\n", b"revision: 2\n", 1))
        self.raise_("--kind", "question", "--against", "R2.1")
        self.a = self.stmts("counter", ["2.2"])

    def close(self, n, word, as_=None, text=None, revision=2):
        with open(self.plog, "ab") as fh:
            fh.write(self.p.close_bytes("desk", "P%d" % n, revision, DATE, word, as_, text))

    def check(self, code):
        return self.checked(code, "desk", "--statements", self.a)


class Line6ClosedOwes(Owed):
    def test_with_no_close_the_counts_are_as_before(self):
        self.assertEqual(self.check(0), closing("desk", 2, allocated=N, held=1))

    def test_each_close_word_owes_the_ids_it_names_and_names_the_proposal(self):
        self.close(1, "declined", text="The code comes back to the requirement.")
        self.close(2, "answered", text="Each count includes the job in progress.")
        self.close(3, "taken", as_="R2.1")
        self.assertEqual(self.check(1),
                         "allocation: desk: R1.2: owed since revision 2: P1 closed declined\n"
                         "allocation: desk: R1.3: owed since revision 2: P2 closed answered\n"
                         "allocation: desk: R2.1: owed since revision 2: P3 closed taken\n"
                         + closing("desk", 2, allocated=N - 3, held=1, owed=3))
        obj = json.loads(self.checked(1, "desk", "--statements", self.a, "--json"))
        r12 = [i for i in obj["keys"][0]["ids"] if i["id"] == "R1.2"][0]
        self.assertEqual((r12["due"], r12["state"], r12["line"], r12["closed"]),
                         (2, "owed", None, {"proposal": "P1", "closed": "declined"}))
        self.assertEqual([i["closed"] for i in obj["keys"][0]["ids"] if i["id"] == "R1.1"],
                         [None])
        self.assertEqual([p["id"] for p in obj["keys"][0]["proposals"]], ["P4", "P5"])

    def test_a_diverged_proposal_declined_then_a_line_to_the_same_statements_at_2(self):
        self.close(1, "declined", text="The code comes back to the requirement.")
        self.check(1)
        self.ok("desk", "R1.2", "--to", "counter/2.2")
        self.assertEqual(self.check(0), closing("desk", 2, allocated=N, held=1))

    def test_a_line_to_a_deferral_or_to_an_open_proposal_at_2_accounts_for_the_id(self):
        self.close(2, "answered", text="Each count includes the job in progress.")
        self.close(3, "declined", text="The proposal is not taken.")
        self.ok("desk", "R1.3", "--defer", "waits for the answer's rows")
        self.ok("desk", "R2.1", "--proposal", "P5")
        self.assertEqual(self.check(0),
                         closing("desk", 2, allocated=N - 2, deferred=1, proposal=1, held=1))

    def test_a_line_that_names_a_closed_proposal_accounts_for_nothing_at_any_revision(self):
        self.close(1, "declined", text="The code comes back to the requirement.")
        with open(self.alog, "ab") as fh:
            fh.write(line(id="R1.2", revision=2, statements=None, proposal="P1"))
            fh.write(line(id="R1.2", revision=3, statements=None, proposal="P1"))
        self.assertEqual(self.check(1).splitlines()[0],
                         "allocation: desk: R1.2: owed since revision 2: P1 closed declined")

    def test_a_line_below_the_closes_revision_is_history(self):
        self.close(1, "declined", text="No.", revision=3)
        self.ok("desk", "R1.2", "--to", "counter/2.2")
        self.assertEqual(self.check(1).splitlines()[0],
                         "allocation: desk: R1.2: owed since revision 3: P1 closed declined")

    def test_a_proposal_closed_removed_owes_nothing(self):
        self.close(4, "removed")
        self.assertEqual(self.check(0), closing("desk", 2, allocated=N, held=1))

    def test_an_id_of_an_open_proposals_against_is_as_before(self):
        self.ok("desk", "R2.1", "--proposal", "P5")
        self.assertEqual(self.check(0),
                         closing("desk", 2, allocated=N - 1, proposal=1, held=1))
