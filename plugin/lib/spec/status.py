"""`agentik spec status --check [--json]`: the requirements files whose ready revision waits for
an intake.

For each `requirements/*.md` of the records holder found from the working folder, in name
order, it reads the front matter up to its closing `---` and no further, at most 64 KB, with
reqlint's front-matter reader, and the last line of `requirements/<key>/intake.jsonl`, with reqlint's log
reader. It starts no process but the resolver's, writes nothing, and exits 0 whatever it finds,
so it never fails a caller; only a usage error exits 2.
"""

import json
import os
import re
import shlex

import reqlint

from .intake import Refusal, error_object, holder_of, is_live, shown_path

SCHEMA = "agentik.spec.status-check/1"
BLOCK = 65536
# the most of a requirements file read for its front matter
FRONT = 65536
# a word is echoed back only where it is plain, as the command line's own refusals do
PLAIN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
SAFE = re.compile(r"^[A-Za-z0-9/._-]+$")


def read_front(path):
    """The file's front matter as reqlint reads it, from its bytes up to the closing `---`, of
    which at most FRONT bytes are read; None where it cannot be read, where it is not closed
    inside that bound, or where reading it gives any finding."""
    try:
        with open(path, "rb") as fh:
            data = fh.read(FRONT)
    except OSError:
        return None
    whole = len(data) < FRONT      # else a last line with no newline may be cut by the bound
    at = end = n = 0
    while end == 0:
        nl = data.find(b"\n", at)
        if nl < 0 and not whole:
            return None
        stop = len(data) if nl < 0 else nl + 1
        line = data[at:stop].rstrip(b"\n").rstrip(b" \t")
        if n == 0 and line != b"---":
            return None
        if n > 0 and line == b"---":
            end = stop
        elif nl < 0:
            return None
        at, n = stop, n + 1
    try:
        text = data[:end].decode("utf-8")
    except UnicodeDecodeError:
        return None
    doc = reqlint.front(text)
    return None if doc.stopped or doc.findings else doc


def last_line(path):
    """The log's last line, read from its end, as intake reads a log for this: None for a log of
    zero bytes, and a Usage where the log does not end in exactly one newline or its last line
    is blank."""
    with open(path, "rb") as fh:
        fh.seek(0, os.SEEK_END)
        at, data = fh.tell(), b""
        while at > 0:
            step = min(BLOCK, at)
            at -= step
            fh.seek(at)
            data = fh.read(step) + data
            if b"\n" in data[:-1]:
                break
    if not data:
        return None
    if not data.endswith(b"\n"):
        raise reqlint.Usage("the last line has no newline at its end", "bad_log")
    line = data[:-1].rsplit(b"\n", 1)[-1]
    if not line.strip():
        raise reqlint.Usage("the last line is blank", "bad_log")
    return line


def for_shell(path):
    """`path` quoted for a shell, in the form of the standard library's `shlex.quote`, where it
    holds a character outside letters, digits and `/._-`; as it is where it holds none."""
    if SAFE.match(path):
        return path
    quoted = shlex.quote(path)
    return quoted if quoted != path else "'" + path + "'"


def last_revision(log, key):
    """(readable, the revision of the log's last line or None)."""
    if not os.path.lexists(log):
        return True, None
    try:
        raw = last_line(log)
        if raw is None:
            return True, None
        return True, reqlint.read_history(raw.decode("utf-8") + "\n", key)[-1]["revision"]
    except (OSError, UnicodeDecodeError, reqlint.Usage):
        return False, None


def scan(start):
    """(waiting, unreadable): each waiting file as (key, revision, last, path) and each
    unreadable one as (path, what), in name order."""
    try:
        holder = holder_of(start)
    except Refusal:
        return [], []
    folder = os.path.join(holder, "requirements")
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return [], []
    base = os.path.realpath(folder) + os.sep
    waiting, unreadable = [], []
    for name in names:
        path = os.path.join(folder, name)
        if not name.endswith(".md") or not os.path.realpath(path).startswith(base) \
                or not os.path.isfile(path):
            continue
        doc = read_front(path)
        key = doc.value("key") if doc is not None else None
        if not key or not is_live(folder, key, path):
            unreadable.append((path, "front matter"))
            continue
        if doc.value("status") != "ready":
            continue
        ok, last = last_revision(os.path.join(folder, key, "intake.jsonl"), key)
        if not ok:
            unreadable.append((path, "intake log"))
            continue
        revision = int(doc.value("revision"))
        if last is None or revision > last:
            waiting.append((key, revision, last, path))
    return waiting, unreadable


def parse_args(argv):
    check = as_json = False
    for word in argv:
        if word == "--check" and not check:
            check = True
        elif word == "--json" and not as_json:
            as_json = True
        elif PLAIN.match(word):
            raise Refusal("status takes no word `%s`; agentik spec status --help" % word)
        else:
            raise Refusal("status takes no such word; agentik spec status --help")
    if not check:
        raise Refusal("status needs --check, the one form built: agentik spec status --check")
    return as_json


def main(argv, out, err):
    argv = list(argv)
    try:
        as_json = parse_args(argv)
    except Refusal as exc:
        if "--json" in argv:
            reqlint.write(out, error_object(SCHEMA, exc))
        reqlint.write(err, "status: %s\n" % exc.message)
        return 2
    waiting, unreadable = scan(os.getcwd())
    if as_json:
        reqlint.write(out, json.dumps({
            "schema": SCHEMA, "ok": True, "tool": "spec",
            "waiting": [{"key": key, "revision": revision, "last": last, "path": path}
                        for key, revision, last, path in waiting],
            "unreadable": [path for path, _ in unreadable]}, ensure_ascii=True) + "\n")
        return 0
    lines = []
    for key, revision, last, path in waiting:
        lines.append((path, "spec: %s revision %d is ready and not taken in (last %s); run: "
                      "agentik spec intake %s" % (key, revision, "none" if last is None else last,
                                                  for_shell(shown_path(path)))))
    for path, what in unreadable:
        lines.append((path, "spec: %s: %s unreadable" % (shown_path(path), what)))
    lines.sort(key=lambda pair: pair[0])
    if lines:
        reqlint.write(out, "".join(line + "\n" for _, line in lines))
    return 0
