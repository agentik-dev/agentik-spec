"""Packet sb4-except R10, section 3 line 6: the store page's sections on `propose
--statement` and on the vocabulary file. The page's worked example is written into a temp
checkout, then each command of the two sections prints what the page shows under it."""

import json
import re
import shlex
import unittest

from tests.test_sb1_store import PAGE, Temp

FILE = re.compile(r"^File `([^`]+)`:\n\n```[a-z]*\n(.*?)^```\n", re.MULTILINE | re.DOTALL)
SHOWN = re.compile(r"^The (?:draft|file) `([^`]+)`(?: it wrote)?:\n\n```[a-z]*\n(.*?)^```\n",
                   re.MULTILINE | re.DOTALL)
CONSOLE = re.compile(r"^```console\n(.*?)^```\n", re.MULTILINE | re.DOTALL)
FLAGS = "\n## The statements on the command line\n"
VOCABULARY = "\n## The vocabulary file\n"


def page():
    with open(PAGE, encoding="utf-8", newline="") as handle:
        return handle.read()


def commands(text):
    """(argv, the lines printed) for each `$ ` line of the console blocks of `text`; a line is
    read up to `\\n` alone."""
    found = []
    for block in CONSOLE.findall(text):
        for line in block.split("\n")[:-1]:
            if line.startswith("$ "):
                found.append((shlex.split(line[2:]), []))
            else:
                found[-1][1].append(line + "\n")
    return [(argv, "".join(lines)) for argv, lines in found]


class ThePage(Temp):

    def run_section(self, text):
        for argv, expected in commands(text):
            with self.subTest(argv=argv):
                self.assertEqual(argv[:2], ["agentik", "spec"])
                p = self.run_tool(*argv[2:])
                said = p.stdout.decode("utf-8") + p.stderr.decode("utf-8")
                self.assertEqual(said, expected)
                self.assertEqual(p.returncode, 1 if "Nothing written." in expected else 0)

    def test_each_command_of_the_two_sections_prints_what_the_page_shows(self):
        text = page()
        for name, body in FILE.findall(text):
            self.write(name, body)
        flags = text.split(FLAGS, 1)[1].split(VOCABULARY, 1)[0]
        vocabulary = text.split(VOCABULARY, 1)[1]
        self.assertEqual(len(commands(flags)), 2)
        self.assertEqual(len(commands(vocabulary)), 3)
        self.run_section(flags)
        [(name, draft)] = SHOWN.findall(flags)
        self.assertEqual(self.read(name), draft)
        [(name, vocab)] = SHOWN.findall(vocabulary)
        self.assertEqual(name, ".agentik/vocabulary.yaml")
        self.write(name, vocab)
        self.run_section(vocabulary)
        self.assertEqual(self.run_tool("render", "--check").returncode, 0)


class TheSurface(Temp):
    """R10: the help of `propose`, `describe --json` and the exit table name the flags."""

    def test_the_help_and_describe_name_the_flags(self):
        out = self.ok("propose", "--help")
        for word in ("[--statement S ...] [--retires A.B ...]", "(unbuilt)",
                     ".agentik/vocabulary.yaml", "     propose: a draft the check refuses;"):
            self.assertIn(word, out)
        answer = json.loads(self.ok("describe", "--json"))
        [summary] = [verb["summary"] for verb in answer["verbs"] if verb["name"] == "propose"]
        self.assertIn("--statement", summary)
        self.assertIn("--retires", summary)
        self.assertIn("     propose: a draft the check refuses;", self.ok("--help"))


if __name__ == "__main__":
    unittest.main()
