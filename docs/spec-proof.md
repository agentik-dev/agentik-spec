# The proof: `trace`, `milestone` and `log`

A spec store says which statements are in force (the page [spec-store.md](spec-store.md)). The
proof says which `.feature` test cites each, and records in the store's log what was proven
when a milestone is accepted. The tool runs no test and no runner: a runner's Cucumber JSON
report is an optional input.

## The tags and the keys that rename them

| tag | what it says | key of `SPEC.md`'s front matter |
|---|---|---|
| `@spec-N.K`, `@spec-N` | the test proves statement N.K, or every statement record N added | `tag-adr` |
| `@reverses-spec-N.K`, `@reverses-spec-N` | the test proves a removed statement no longer holds | `tag-reverses` |
| `@milestone-M` | the test belongs to milestone M, an integer from 0 | `tag-milestone` |
| `@pending` | the test's result is not read | `tag-pending` |
| `@manual` | a person checks the test; `--manual WHO` counts it | `tag-manual` |

The key `features` names the folders read, relative to the store's top, separated by a comma
and a space (default `features`). A store that took a ledger's statements over names
`tag-adr: adr` and `tag-reverses: reverses-adr`; in such a store a `@spec-` or
`@reverses-spec-` tag cites nothing, and `trace --lint` names it.

## What `trace` prints

Each statement in force is `cited`, `pending` or `uncited`, with the places of the tests that
cite it; with `--results FILE...` it is `proven` when a citing test passed and none failed, and
`contradicted` when one failed, each failed place followed by `failed`. The uncited statements
of a record whose `proof` key is `none` follow `no proof expected:`. Each removed statement
but a reworded or unbuilt one prints `replaced` or `retired by spec record N`, with its
reversing tests or `no reversing test`; each stale test prints `stale: path:line cites N.K`.
`--lint` checks the tags, one `path:line: sentence` each, exit 1 on a problem.

The report is the file godog (`--godog.format=cucumber`), Cucumber.js (`--format json`) and
pytest-bdd (`--cucumberjson`) write, at most 50 MB; a file that is no such report is refused,
exit 2.

## The two milestone events

`milestone open M --title T` appends `{"event":"milestone-open","milestone":M,"date":...,
"title":T}` to `spec/log.jsonl`, for an M above every milestone the log holds. `milestone
accept M --source S (--results FILE... | --no-results) [--manual WHO]` appends
`milestone-accept` with the date, S, each folder's commit, one `sha256:` digest over the
`.feature` files read, `log` (the log's length at the acceptance) and the statements proven.
Each write runs in the main working tree on the store's branch, under the store's lock,
after the lint. An acceptance is refused, exit 1, every reason printed and nothing written,
while a test of M that is not `@pending` did not pass, a test is stale, a removal since the
last acceptance has no reversing test that passed, or a `.feature` file read is modified,
staged, untracked or deleted in git. `render --check` names a milestone opened twice or
accepted twice, an accept line no earlier line opens, and a `log` not below its own line.

## A worked example

On the store page's three records, with `features/diag.feature` citing `@spec-2.1` and
`@reverses-spec-1.2` under `@milestone-1`, and its changes committed:

    agentik spec milestone open 1 --title "Diagnostics for operators"
    agentik spec trace --milestone 1
    agentik spec milestone accept 1 --source "the owner" --results report.json
    agentik spec log --milestone 1

The last prints the open line, the accept line with its `log`, then each statement in force
at the acceptance as `proven` or `in force`.
