"""Two fixes of the allocation found on packet s4b-raise's path: a statements list's `removed`
entry whose `by` lacks the `statement` key is a bad list, and a value holding a lone surrogate
(Unicode category Cs, what a byte that is not UTF-8 becomes in an argument) is no line of text.

Every run of the verb is a child process in a temp home, inside a git checkout the test makes
under its temp folder, with the user's git configuration switched off.
"""

from tests.test_s2_intake import desk
from tests.test_s4a_allocation_check import ALL_BUT_HELD, Check


class TheStatementKey(Check):
    def test_a_by_with_no_statement_key_is_a_bad_list(self):
        self.take(desk(1))
        self.all_to("counter/2.2", ALL_BUT_HELD)
        a = self.stmts("counter", ["1.1"], removed={"2.2": {"record": 3, "kind": "retires"}})
        self.usage("desk", "--statements", a,
                   said="is no agentik.spec.statements/1 object of `agentik spec statements "
                        "--json`")
        a = self.stmts("counter", ["1.1"], removed={"2.2": {"record": 3, "kind": "retires",
                                                            "statement": None}})
        self.assertEqual(self.checked(1, "desk", "--statements", a).splitlines()[0],
                         "allocation: desk: R1.1: not in force: counter/2.2, retired by spec "
                         "record 3")
