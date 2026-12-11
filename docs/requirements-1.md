# The requirements file, format `requirements/1`

A product keeps its requirements in one Markdown file per area of the product. The file says what problem the area solves, what it aims for and leaves out, and, in numbered groups, the sentences a test can prove: each sentence one condition and one response, in a fixed pattern. Each revision a person marks ready is taken into the product's repository, and every sentence keeps its id for good, so a test, a review or a later revision can name it.

`reqlint.py` checks that a file has this form. It is one Python file on the standard library alone (Python 3.9 or later); a product-side repository may carry a copy of it (see [Carrying reqlint.py](#carrying-reqlintpy)). `agentik spec lint` runs the same code. The lint checks form only: whether a requirement is right is the reader's call.

A whole file of this format is [examples/queue.md](examples/queue.md); every file under `docs/examples/` passes the lint.

## The front matter

Line 1 is `---`. Then one `key: value` line for each of these five keys, each once, in any order, then a line `---`.

| key | value |
|---|---|
| `format` | `requirements/1` |
| `key` | the area's short name: a lower-case letter, then lower-case letters, digits and `-`, 32 characters at most |
| `title` | the area's title, not empty |
| `revision` | a whole number from 1 to 999999999, with no sign and no leading zero |
| `status` | `draft` or `ready` |

The lint does not refuse a draft; it checks form. Only blank lines stand between the front matter and the first section, and between one part of the file and the next.

The file is UTF-8 with lines ending in a newline. The lint drops the spaces and tabs at the end of each line before it reads the line, so `Priority: must` and `---` read the same with a space after them. A carriage return at a line's end (a file with CRLF line ends) and a byte-order mark at the file's start are refused: line 1 is then not `---`, the finding says which of the two it holds, and the lint stops there, as it does for an empty file.

## The sections

Each section is a `## ` heading with one of these names, in this order, each at most once. `Problem` and `Requirements` are required; the others may be left out or left empty.

| section | what it holds | one item |
|---|---|---|
| `Problem` | prose, any lines but headings | |
| `Goals` | what the area aims for, each measurable | `- G1: <text>` |
| `Non-goals` | what the area leaves out | `- N1: <text>` |
| `Requirements` | the requirement groups | see [A requirement group](#a-requirement-group) |
| `Qualities` | a measured quality | `- Q1: <name>. Scale: <unit>. Meter: <how measured>. Must: <threshold>.` |
| `Terms` | the area's words | `- **<term>**: <definition>` |
| `Open questions` | a question not yet settled, naming the ids it bears on | `- ?1 (R3.2, Q1): <question>` |
| `Answered` | the answer to a proposal | `- P7: taken`, `- P9: taken as R13.1`, `- P7: answered: <text>`, `- P7: declined: <reason>` |
| `Removed` | an id taken out, with the reason | `- R2.3: <reason>` |

Every section but `Problem` and `Requirements` is a list of one-line items. A `# ` heading, another `## ` name, or a `### ` heading outside `Requirements` is refused.

### Ids

| kind | form | defined by |
|---|---|---|
| goal | `G<n>` | an item of `Goals` |
| non-goal | `N<n>` | an item of `Non-goals` |
| group | `R<n>` | a `### R<n>: <heading>` line in `Requirements` |
| sentence | `R<n>.<k>` | an item of group `R<n>` |
| quality | `Q<n>` | an item of `Qualities` |
| question | `?<n>` | an item of `Open questions` |
| proposal | `P<n>` | named in `Answered`; a proposals log defines it |

`<n>` and `<k>` are whole numbers of 1 or more with no leading zero. Ids need not be in order or without gaps: an id is never renumbered. An id is defined once. An id that leaves the file gets a line under `## Removed`; a group's removed line stands for every sentence the group had. A removed id is never defined again.

A question names ids that the file defines; naming a group names all of its sentences. A `taken as` answer names a sentence that the file defines.

## A requirement group

In this order:

1. the heading `### R<n>: <heading>`;
2. the line `Priority: must`, `Priority: should` or `Priority: could`, the first line under the heading;
3. at most one story line, `As <role>, I want <aim>, so that <benefit>.`;
4. one or more sentences, `- R<n>.<k>: <sentence>`, each of this group;
5. zero or more examples: a line `Example for <id>: <title>`, where the id is the group's or one of its sentences, then indented steps opening `Given`, `When` and `Then`, in that order, each once or more. A step opening `And` or `But` continues the step before it. A blank line ends the example; a blank line between two of its steps is refused.

Any other line in a group is refused: prose that is no story line, a sentence after an example, or an item of another section's form.

## How the lint reads a sentence

A sentence is one EARS sentence. The lint reads its text as its digest reads it (see [Digests](#digests)): each run of white space, a tab or a no-break space among them, is one space, and the ends are trimmed. So two texts of one digest always get one verdict. Then it reads the text in five steps, so a writer can predict the verdict:

1. It ends with one full stop and holds the word `shall` exactly once, in lower case. A `Shall` counts toward the one. An item holds one sentence: a full stop followed by a space anywhere before the last one is refused, while a full stop inside a number or a version, as in `1.5` or `v2.1`, is fine.
2. The text before ` shall ` is split at each comma followed by a space. The last piece is the subject: `the <subject>`, or `then the <subject>` after an `If` clause. The subject holds no comma. The text after `shall` is the response, free text, not empty. A piece, a clause's text after its word, or the response that begins or ends with a comma or a space is refused, so a doubled comma is.
3. A sentence whose text before ` shall ` is the subject alone has no clause. Otherwise each earlier piece that opens with the word `where`, `while`, `when` or `if`, in any letter case, starts a clause, and a piece that opens with another word continues the clause before it. The first earlier piece must open with one of the four words. A clause with no text after its word is refused.
4. The clauses come in this order: at most one `Where`, then any number of `While`, then at most one `When` or one `If`, never both. An `If` clause takes `then` before the subject, and no other clause does.
5. The first clause word is written `Where`, `While`, `When` or `If`, exactly; a later clause's word, `then` and the subject's `the` are in lower case. With no clause, the sentence opens `The`.

| step | passes | refused | as |
|---|---|---|---|
| 1 | `The queue shall keep one log a day.` | `The queue shall keep one log a day and shall rotate it.` | `shall` |
| 1 | `The queue shall keep one log a day.` | `The queue shall keep one log a day` | `pattern` |
| 1 | `The queue shall keep v2.1 of the log for 1.5 days.` | `The queue shall keep one log a day. It rotates at midnight.` | `pattern` |
| 2 | `If the disk is full, then the queue shall stop new checks.` | `When the disk is full, it shall stop new checks.` | `pattern` |
| 2 | `If the disk is full, then the queue shall stop new checks.` | `If the disk is full, the queue shall stop new checks.` | `pattern` |
| 2 | `When a check ends, the queue shall start the clean-up job.` | `When a check ends,, the queue shall start the clean-up job.` | `pattern` |
| 3 | `When a check ends, fails or is cancelled, the queue shall start the clean-up job.` | `Every night, the queue shall start the clean-up job.` | `pattern` |
| 3 | `The queue shall keep one log a day.` | `When , the queue shall start the clean-up job.` | `pattern` |
| 4 | `While a check runs, when the disk passes 80 percent full, the queue shall start the clean-up job.` | `When the disk passes 80 percent full, while a check runs, the queue shall start the clean-up job.` | `clause-order` |
| 4 | `While a check runs, when the disk passes 80 percent full, the queue shall start the clean-up job.` | `When the disk passes 80 percent full,  while a check runs, the queue shall start the clean-up job.` | `clause-order` |
| 5 | `Where a repository keeps no worktrees, the queue shall skip it.` | `Where a repository keeps no worktrees, The queue shall skip it.` | `pattern` |
| 5 | `When a check ends, the queue shall start the clean-up job.` | `WHEN a check ends, the queue shall start the clean-up job.` | `pattern` |

A comma inside a clause is fine, as step 3's passing sentence shows, unless the piece after it opens with one of the four words.

## Phrases

The lint reads goals, non-goals, sentences and qualities for these, as whole words, in any letter case:

| hit | level | why |
|---|---|---|
| `and/or`, `etc` (with or without its full stop), `TBD`, `as appropriate`, `if possible` | refused | each leaves the meaning open |
| `some`, `about`, `fast`, `easy` | warning | a vague word: give a number or a test |
| a backticked span holding `_`, `(`, `/` or `.` | warning | it reads as a name in code; a requirement names behaviour |
| a goal with no digit | warning | a goal is measurable |

## The history input

`reqlint.py <file> --history <log>` also reads an intake log: one JSON object a line, one line for each revision taken in, the oldest first. A line holds:

| field | value |
|---|---|
| `format` | `agentik.spec-intake/1` |
| `key` | the file's key |
| `revision` | the revision's number, a whole number from 1 to 999999999 |
| `date` | the day it was taken in, `YYYY-MM-DD` |
| `ids` | each goal, non-goal, sentence and quality id to its digest |
| `groups` | each group id to its digest |
| `questions` | each question id to the ids it names |
| `removed` | the ids with a `## Removed` line at that revision |
| `answered` | each proposal id to its answer, as written after `- P<n>: ` |

The lint reads `key`, `revision`, `ids`, `groups` and `removed` of every line, and refuses an id of `ids` or `groups` that is neither in the file nor on a removed line (its own or its group's), an id of `removed` whose removed line is gone, and an id of `removed` that the file defines again. So a reworded sentence, a raised priority, a text restored to an earlier wording or a sentence's text moved to a new id all pass; a renumbered group does not. An empty log passes. A log that cannot be read, a blank line inside it, a line that is no object of that format, a line with no `revision` from 1 to 999999999, or a line of another key stops the lint with exit 2, and the message names the line; the newline that ends the last line is no blank line. A line's key is compared with the file's only where the file's key has the right form, so a file with a bad key shows its `key` finding. A `history-missing` or `history-removed-line` finding is placed on the line of `## Removed`, or on the file's last line where it has no such section; a `history-reused` finding is placed on the line that defines the id again. [examples/queue.intake.jsonl](examples/queue.intake.jsonl) is revision 1's line of the example file.

## Digests

`--json` prints a digest for each id and each group of a file that passes; the intake writes them in the log. The lint compares none of them yet.

- An id's digest (goal, non-goal, sentence, quality): the SHA-256, in lower-case hex, of the item's text after `- <id>: `, in UTF-8, with each run of white space made one space and the ends trimmed.
- A group's digest: the SHA-256 of its `Priority:` line followed by every line of its examples in file order, joined by newlines, then made one line in the same way. Its heading, its story line and its sentences are not in it, so a group's digest changes with its priority or its examples alone. `Priority: must` alone gives `7f315721ecd96fea0bc676b82b3ace3d420186075f214128e78e9ccfb1072069`.

## Output and exit codes

The plain output is one line a finding, in line order, then one closing line, on stdout, in UTF-8 whatever the locale and with no colour on any terminal. In a finding's text and in its file's path, which is never cut, a control or format character (Unicode categories Cc and Cf) is shown as `?`:

```
refused/clause-order.md:29: clause-order: the clauses are not in the order Where, While, When or If
reqlint: refused/clause-order.md: 1 refused, 0 warned
```

A warning reads `<file>:<line>: warning: <rule>: <message>`. A file that passes closes with `reqlint: <file>: ok, revision <n>, <status>, <count> sentences`, and `, <w> warned` where there are warnings. The lint reports every finding it can in one run: a bad sentence does not hide the next. Where the front matter cannot be read at all (line 1 is not `---`, or no closing `---`), it stops there.

`--json` prints one object and a newline, schema `agentik.reqlint/1`: `schema`, `ok` (true: the lint ran), `tool` (`spec`, the tool that owns this format; a program reading the object of a carried copy reads `schema`), `file`, `key`, `title`, `revision`, `status`, `refused`, `warned`, `findings` (each with `line`, `level` of `refused` or `warning`, `rule`, `id` or null, and `message`), and, where nothing is refused, `ids`, `groups`, `questions`, `removed` and `answered` as a log line holds them.

| exit | meaning |
|---|---|
| 0 | nothing refused; warnings pass |
| 1 | one or more findings refused |
| 2 | usage: a bad argument, or a file or log that cannot be read, or a file that is not UTF-8. One line on stderr; with `--json`, also `{"schema": "agentik.reqlint/1", "ok": false, "tool": "spec", "error": {"code": ..., "message": ..., "remedy": null}}` on stdout, where `code` is `usage` for a bad argument, `bad_file` for a file or log that cannot be opened or is not UTF-8, and `bad_log` for a log whose text cannot be read as intake lines |

## Every rule

A rule's name is the name a finding carries.

| rule | level | meaning |
|---|---|---|
| `front-matter` | refused | line 1 is not `---` (an empty file, a carriage return at its end, a byte-order mark before it); no closing `---`; a line that is not `key: value`; a key outside the five; a key missing or given twice |
| `format` | refused | the format is not `requirements/1` |
| `key` | refused | the key is not a lower-case letter then lower-case letters, digits and `-`, 32 at most |
| `title` | refused | the title is empty |
| `revision` | refused | the revision is not a whole number from 1 to 999999999 without a sign or a leading zero |
| `status` | refused | the status is neither `draft` nor `ready` |
| `section-unknown` | refused | a `## ` heading of another name; a `# ` heading; a `### ` heading outside `Requirements` |
| `section-order` | refused | a section out of order or given twice |
| `section-missing` | refused | no `Problem` or it holds no text; no `Requirements` or it holds no group |
| `stray-text` | refused | text before the first section, or a line of a list section that is not an item |
| `id-form` | refused | an id not of its section's form; an item with no text after its id |
| `id-duplicate` | refused | an id defined twice |
| `id-group` | refused | a sentence's `R<n>` is not its group's |
| `priority` | refused | the first line under a group's heading is not a `Priority:` line with one of the three words |
| `story` | refused | a second story line; a line opening `As ` that is not the story's form |
| `group-empty` | refused | a group with no sentence |
| `group-line` | refused | another line in a group: prose, a sentence after an example, an item of another section's form |
| `example` | refused | an example names an id that is neither its group's nor one of its sentences; its steps are out of order, one of the three is missing, or a blank line stands between two of them |
| `shall` | refused | a sentence with no `shall`, or more than one |
| `pattern` | refused | a sentence fails step 1's full stops, step 2, step 3's first word or empty clause, or step 5 |
| `clause-order` | refused | a sentence fails step 4's order |
| `quality` | refused | a quality without its four parts in order, one empty, or no closing full stop |
| `term` | refused | a term in another form, with an empty definition, or given twice (letter case ignored) |
| `question` | refused | a question in another form, with no id in its brackets, or a `?<n>` given twice |
| `question-id` | refused | a question names an id that the file does not define, a removed id among them |
| `answered` | refused | an answer in another form, with an empty text or reason, a `P<n>` given twice, or `taken as` an id the file does not define as a sentence |
| `removed` | refused | a removed line in another form, with an empty reason, an id given twice, or a `?` or `P` id |
| `removed-present` | refused | a removed id that the file also defines |
| `phrase` | refused | `and/or`, `etc`, `TBD`, `as appropriate` or `if possible` |
| `vague` | warning | `some`, `about`, `fast` or `easy` |
| `identifier` | warning | a backticked span holding `_`, `(`, `/` or `.` |
| `goal-number` | warning | a goal with no digit |
| `history-missing` | refused | an id of the log that is neither in the file nor on a removed line |
| `history-removed-line` | refused | an id the log lists as removed whose removed line is gone |
| `history-reused` | refused | an id the log lists as removed, or a sentence of such a group, defined in the file again |

## Carrying reqlint.py

A product-side repository may run the lint without this tool. Copy `plugin/lib/reqlint.py` of a release into the repository, and the line of `plugin/lib/reqlint.sha256` beside it, with the path in the line changed to where the copy stands. `shasum -a 256 -c reqlint.sha256` then proves the copy is the release's file, byte for byte; a check can run it before the lint. To move to a later release, copy both files again.

`reqlint.py --version` prints `reqlint requirements/1`: the format the copy reads, not a release number. Two copies are told apart by their sums. The copy imports nothing but the standard library, writes nothing, and runs as `/usr/bin/python3 reqlint.py <file> [--history <log>] [--json]`.
