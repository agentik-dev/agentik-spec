---
adr: 1
title: The requirements file is the product side's, and its lint is one file
status: proposed
area: Format
date: 2026-12-10
---
# ADR 1: The requirements file is the product side's, and its lint is one file

## Context

A product keeps its requirements in a file of format requirements/1, which the product's people write and own. This tool reads that file and takes ready revisions in; it never edits one. The format's checker, `reqlint.py`, also runs in a product-side repository that does not install this tool, so it travels as one file, told from another copy by its SHA-256, and `agentik spec lint` must give the same verdict as that copy.

## Decision
- 1.1 A verb MUST leave a live requirements file unchanged.
- 1.2 `reqlint` MUST import the standard library alone and MUST run as one file copied out of the repo.
- 1.3 `lint` MUST give the output and the exit code that `reqlint` gives for the same input.

## Consequences

A product-side check pins its copy of `reqlint.py` by the sum in `plugin/lib/reqlint.sha256`, and `make check` fails where that sum is stale. A change to the format's rules is a change to `reqlint.py` and to its page, `docs/requirements-1.md`, in one release. A verb that would rewrite a requirements file, such as a fixer, is out of scope while this holds.
