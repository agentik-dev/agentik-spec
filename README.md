# agentik-spec

You get a product requirements file whose format is checked, whose ready revisions are taken in, and whose every requirement is followed to the behaviour statements and tests that prove it.
Use it when a product's requirements live in one file and you want to know which of them a test proves.
Type the first line in a terminal, then the second in a new Claude Code session:

```
claude plugin marketplace add agentik-dev/agentik-commons; claude plugin install spec@agentik
/spec:doctor
```

Needs Claude Code and Python 3.9 or later; nothing else of the suite.
Part of the agentik suite: [github.com/agentik-dev](https://github.com/agentik-dev).

## Why it exists

A requirements file and the tests of a product drift apart: a requirement is changed and no test follows, or a test proves a behaviour no requirement asks for. agentik-spec will hold the file to one format (requirements/1), take each revision a person marks ready into the repository, and report each requirement with the behaviour statements and the tests that cover it.

## What it does

Version 0.1.0 is the repository and its command, nothing more. It has:

- the plugin `spec` with two commands, `/spec:doctor` and `/spec:install-cli`;
- the command `agentik-spec` (reached as `agentik spec <verb>`), which answers `--help`, `--version`, `describe --json`, `doctor [--json]` and `install-cli`.

Not built yet: the lint (the format's checker), the intake (the step that takes a ready revision in) and the status (each requirement's coverage). Each comes with a later release; until then `agentik spec lint`, `intake` and `status` exit 2 as unknown verbs.

## Does it work?

`agentik spec doctor` checks the interpreter, the command on PATH, the `agentik` marketplace and the plugin, one row each, and exits 0 when none failed and none could not be read.

## Install

The two lines at the top install the plugin, which runs without the terminal command. To put `agentik-spec` on the terminal's PATH as well, type `/spec:install-cli` in a session; it freezes the plugin's code under `~/.local/share/agentik-spec/` and writes `~/.local/bin/agentik-spec`.

## Commands and skills

| command | what it does |
|---|---|
| `agentik spec --help` | lists the verbs and the exit codes |
| `agentik spec --version` | prints `agentik-spec 0.1.0` |
| `agentik spec describe --json` | prints what the suite reads of the tool, one `agentik.describe/1` object |
| `agentik spec doctor [--json]` | checks this machine for the tool, one row a check |
| `agentik spec install-cli [--prefix P]` | places the command on PATH |

No skill, agent or hook.

Exit codes: 0 done, 1 a check failed, 2 usage (an unknown verb or option), 3 a check that could not be read.

## Design of record

The suite's design record for this tool sets its place in the suite and its build order; this repository's own rules are its ADR ledger at the repository's top, which the suite's ledger tool renders. It holds no ADR yet.

## Tests

`make check` runs the tests under the dev interpreter and again under `/usr/bin/python3`, the lint, the plugin's validation and the hygiene scan. The tests use the standard library's `unittest`, a temporary home and a stub `claude`, and never reach the network.

## Conventions shared with the sibling plugins

The repository follows the suite's layout: the plugin under `plugin/`, its code in `plugin/lib/` on the standard library at a floor of Python 3.9, the shared scripts copied from agentik-commons and held by their sums in `scripts/vendored.sha256`, and one command surface across the tools.

## What can go wrong

- `agentik-spec` not on PATH: `doctor` warns and names `/spec:install-cli`.
- The marketplace does not list `spec` yet: `doctor` warns on the plugin row and names the install line.
- `claude` prints a list that cannot be read: that row is unknown and `doctor` exits 3.

## Status

Status: version 0.1.0. The repository, `describe` and `doctor`; the format's checker comes next.

## Layout

```
plugin/                 the plugin: .claude-plugin/plugin.json, commands/, bin/, lib/
plugin/lib/spec/        the command's code
scripts/                the shared scripts and scripts/stamp
tests/                  the test suite
CLAUDE.md               the ledger's rendered block
```

## License

MIT; see `LICENSE`.
