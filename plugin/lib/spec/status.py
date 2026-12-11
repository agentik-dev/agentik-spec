"""`agentik spec status --check [--json]`: the requirements files whose ready revision waits for
an intake.

For each `requirements/*.md` of the records holder found from the working folder, in name
order, it reads the front matter up to its closing `---` and no further, with reqlint's
front-matter reader, and the last line of `requirements/<key>/intake.jsonl`, with reqlint's log
reader. It starts no process but the resolver's, writes nothing, and exits 0 whatever it finds,
so it never fails a caller; only a usage error exits 2.
"""

import json
import os
import re

import reqlint

from .intake import Refusal, error_object, holder_of, is_live, shown_path

SCHEMA = "agentik.spec.status-check/1"
BLOCK = 65536
# a word is echoed back only where it is plain, as the command line's own refusals do
PLAIN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def read_front(path):
    """The file's front matter as reqlint reads it, from its bytes up to the closing `---`;
    None where it cannot be read, or where reading it gives any finding."""
    chunks = []
    try:
        with open(path, "rb") as fh:
            for n, raw in enumerate(fh):
                chunks.append(raw)
                line = (raw[:-1] if raw.endswith(b"\n") else raw).rstrip(b" \t")
                if n == 0:
                    if line != b"---":
                        break
                elif line == b"---":
                    break
    except OSError:
        return None
    try:
        text = b"".join(chunks).decode("utf-8")
    except UnicodeDecodeError:
        return None
    doc = reqlint.front(text)
    return None if doc.stopped or doc.findings else doc


def last_line(path):
    """The log's last non-empty line, read from its end; None for a log with no line."""
    with open(path, "rb") as fh:
        fh.seek(0, os.SEEK_END)
        at, data = fh.tell(), b""
        while at > 0:
            step = min(BLOCK, at)
            at -= step
            fh.seek(at)
            data = fh.read(step) + data
            if b"\n" in data.rstrip(b"\n"):
                break
    body = data.rstrip(b"\n")
    return body.rsplit(b"\n", 1)[-1] if body else None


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
                                                  shown_path(path))))
    for path, what in unreadable:
        lines.append((path, "spec: %s: %s unreadable" % (shown_path(path), what)))
    lines.sort(key=lambda pair: pair[0])
    if lines:
        reqlint.write(out, "".join(line + "\n" for _, line in lines))
    return 0
