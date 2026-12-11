# From a requirement to its statements: `agentik spec allocation`

A requirements file ([requirements-1.md](requirements-1.md)) says what the product side wants;
a spec store ([spec-store.md](spec-store.md)) holds the behaviour statements that serve it. The
allocation log is the one place the link between the two is stored: a line sends one product id,
at one revision taken in, to statements and choices, to a deferral with its reason, or to a
proposal. A statement's text and id never change when the requirement it serves is revised, or
when it comes to serve another one: a new line says so.

## The log

The log of key `<key>` is `requirements/<key>/allocation.jsonl` in the records holder, beside
the intake log ([The folder](requirements-1.md#the-folder)). It is append-only, the oldest line
first; the caller commits what the writer appends.

```
requirements/
  loans.md                 the live file
  loans/1.md               the frozen copy of revision 1
  loans/intake.jsonl       the intake log, one line a revision taken in
  loans/allocation.jsonl   the allocation log, one line an id sent somewhere
```

## The line

A line is one JSON object written by the intake log's byte rules
([The log line](requirements-1.md#the-log-line)): its keys in sorted order, no space after a
`,` or a `:`, every character outside ASCII written as itself in UTF-8, then one newline.

| field | value |
|---|---|
| `format` | `agentik.spec-allocation/1` |
| `key` | the file's key |
| `id` | a sentence `R<n>.<k>` or a quality `Q<n>`; a goal, a non-goal and a group take no line |
| `revision` | the revision taken in that the line answers, a whole number from 1 to 999999999 |
| `date` | the day the line was written, `YYYY-MM-DD` |

and one target:

| target | value |
|---|---|
| `statements` | a list of `<repo>/<N.K>`, a statement's id as the store reads it after the `repo` value of that repo's `agentik spec statements --json` |
| `choices` | a list of `<repo>/<N>`, a choice in force by its number; beside `statements` or in its place |
| `deferred` | the reason, one line, not empty |
| `proposal` | `P<n>`, a proposal of the return path |

Each list holds one value or more, in the order given, no value twice. `statements` and
`choices` may stand together; `deferred` and `proposal` each stand alone.

```
{"date":"2026-12-01","format":"agentik.spec-allocation/1","id":"R1.1","key":"loans","revision":1,"statements":["counter/3.1","shelf/2.4"]}
{"date":"2026-12-01","deferred":"waits for the kiosk's screen","format":"agentik.spec-allocation/1","id":"Q1","key":"loans","revision":1}
```

The newest line of an id is the one that holds; an earlier one is history.

### Reading the log

A missing log is an empty one. A log is zero bytes, or lines each ended by one newline. A line
is split on the newline alone. The reader refuses the whole log, naming the first line it
cannot take, where:

- the bytes are not UTF-8, a line is blank, or the last line has no newline;
- a line is not JSON, names a field twice, or is no object of format
  `agentik.spec-allocation/1`;
- a line has a field the table does not name, another `key`, an `id` that is no sentence or
  quality, or a date not of the form `YYYY-MM-DD`;
- its `revision` is no whole number from 1 to 999999999 (`"1"`, `1.0` and `true` are none) or
  falls below the line before it;
- it has no target, `deferred` or `proposal` beside another target, an empty list, a value
  twice in one list, a value not of its list's form, a `deferred` that is not one line of text,
  or a `proposal` not of the form `P<n>` (`P0` and `P01` are not).

A command that reads a log the reader refuses exits 2.

## The writer

```
agentik spec allocation <key> <id>... (--to <repo>/<N.K>)... (--choice <repo>/<N>)... [--dry-run] [--json]
agentik spec allocation <key> <id>... --defer <reason> [--dry-run] [--json]
```

It finds the records holder from the working folder, as `status --check` does, reads the intake
log of `<key>` and its allocation log, and appends one line for each id, in the order given:
the statements of each `--to` and the choices of each `--choice` in the order given, or the
reason of `--defer`. Every line takes the revision of the intake log's last line and the date as
the intake reads it (the variable `AGENTIK_SPEC_DATE` where it is set, else the local date). So
the writer writes at the newest revision alone, and a log's revisions never fall. An option's
value is the next word, or the part after `=` in `--to=VALUE`; a next word that starts with
`--` is refused.

The lines are appended in one write, or none: a write cut short is undone, and a log whose last
line has no newline is never appended to. An id given twice counts once. An id whose newest line
has the same revision and the same target, its lists in the same order, is left out, and one line
says so; a run that leaves every id out writes nothing and exits 0. The same id sent to another
target at the same revision is written, and that newer line holds. The writer checks no
statement against a store: `allocation --check` does. It commits nothing.

The plain output is the line of the ids left out, where there are any, then one closing line:

```
allocation: loans: left out, its newest line already says this at revision 1: R1.1
allocation: loans revision 1: R1.2 R1.3 appended to requirements/loans/allocation.jsonl
```

with `would be appended` under `--dry-run`, which runs every check and writes nothing, and
`nothing to write` where no line is left. The path is relative to the working folder where it
lies under it. `--json` prints one object, schema `agentik.spec.allocation-write/1`: `schema`,
`ok`, `tool`, `key`, `revision`, `written` (false under `--dry-run` and where no line is left),
`log` (the absolute path), `lines` (each line written, or that would be, as an object) and
`same` (the ids left out).

### What the writer refuses

The usage and the places come first; then each id is read, and where any is refused, nothing is
written.

| exit | refused when |
|---|---|
| 2 | a bad argument: no key or no id, an unknown option, no target, `--defer` beside `--to` or `--choice`, a value of `--to` or `--choice` not of the line's form or given twice, a reason that is not one line, or `--proposal`, which is not built in this version (the reader takes a line to a proposal) |
| 2 | the date variable is set and is no date of the form `YYYY-MM-DD` |
| 2 | the key is not of lower-case letters, digits and `-`, a letter first |
| 2 | the working folder is in no git checkout, or the checkout's records setting is set and does not resolve |
| 2 | the key has no folder `requirements/<key>/` |
| 2 | that folder, the intake log or the allocation log leads out of `requirements/` through a link |
| 2 | the intake log or the allocation log cannot be read, or cannot be written |
| 1 | no revision of the key is taken in |
| 1 | an id is a goal, a non-goal or a group |
| 1 | an id was removed, itself or by its group, at a revision taken in |
| 1 | an id is not among the ids of the last revision taken in |
| 1 | an open question of the last revision names the id, itself or by its group |

A refusal of exit 1 prints one line for each refused id, `allocation: <key>: <id>: <reason>`;
with `--json`, the object above with `written` false, `lines` and `same` empty, and `refused`
(each `id` with its `reason`). A refusal of exit 2 prints one line on stderr; with `--json`,
also the error object on stdout, as the intake's. A refused run leaves every file as it was.
