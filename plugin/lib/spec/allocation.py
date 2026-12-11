"""The allocation log of a requirements key: its line, its reader and its writer.

`requirements/<key>/allocation.jsonl` sits in the records holder beside the intake log. A line
sends a sentence or a quality of the key, at a revision taken in, to statements and/or choices
named with their repo, to a deferral with its reason, or to a proposal. The log is append-only;
the newest line of an id is the one in force. A line's bytes follow the intake log's rules:
keys sorted, no space, UTF-8 as itself, one newline.

    agentik spec allocation <key> <id>... (--to <repo>/<N.K>)... (--choice <repo>/<N>)...
                            [--dry-run] [--json]
    agentik spec allocation <key> <id>... --defer <reason> [--dry-run] [--json]

The writer finds the holder from the working folder, as `status --check` does, takes the intake
log's last revision and the date as the intake reads it, and appends one line for each id in
one write, or nothing. It checks no statement against a store and commits nothing.
"""

import datetime
import json
import os
import re

import reqlint

from .intake import Refusal

FORMAT = "agentik.spec-allocation/1"
LOG = "allocation.jsonl"
FIELDS = ("format", "key", "id", "revision", "date")
TARGETS = ("statements", "choices", "deferred", "proposal")
# a repo as `statements --json` names it: the base name of a checkout's folder
_REPO = r"[A-Za-z0-9_][A-Za-z0-9._-]{0,99}"
_NUMBER = r"[1-9][0-9]{0,8}"
# a statement's id as the store reads it (`N.K`, K from 0), and a record's number
STATEMENT = re.compile(r"^%s/%s\.(?:0|%s)\Z" % (_REPO, _NUMBER, _NUMBER))
CHOICE = re.compile(r"^%s/%s\Z" % (_REPO, _NUMBER))
PROPOSAL = re.compile(r"^P[1-9][0-9]*\Z")
DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
FORMS = {"statements": (STATEMENT, "<repo>/<N.K>"), "choices": (CHOICE, "<repo>/<N>")}
KNOWN = frozenset(FIELDS + TARGETS)
TAKES = ("sentence", "quality")

# ---- the line ----------------------------------------------------------------------------

def line_bytes(key, id_, revision, date, target):
    """One line's bytes: `target` is a dict of `statements` and/or `choices` (lists), or of
    `deferred` (the reason) or `proposal` (`P<n>`)."""
    obj = {"format": FORMAT, "key": key, "id": id_, "revision": revision, "date": date}
    obj.update(target)
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            + "\n").encode("utf-8")


def target_of(line):
    """The target fields of a line read back, as a dict."""
    return dict((k, line[k]) for k in TARGETS if k in line)


# ---- the reader --------------------------------------------------------------------------

def _pairs(pairs):
    found = {}
    for name, value in pairs:
        if name in found:
            raise ValueError("twice: %s" % name)
        found[name] = value
    return found


def _whole(s):
    # a number too long to be a revision reads as None, as reqlint reads the intake log
    return int(s) if len(s) <= 20 else None


def _shown(value):
    return reqlint.shown(value) if isinstance(value, str) else json.dumps(value)[:40]


def _values(n, obj, name):
    values = obj[name]
    form, words = FORMS[name]
    if not isinstance(values, list) or not values:
        return "line %d's `%s` is no list of one or more values" % (n, name)
    seen = set()
    for value in values:
        if not isinstance(value, str) or not form.match(value):
            return "line %d's `%s` holds `%s`, not of the form %s" % (n, name, _shown(value),
                                                                      words)
        if value in seen:
            return "line %d's `%s` holds `%s` twice" % (n, name, _shown(value))
        seen.add(value)
    return None


def one_line(text):
    """Whether a deferral's reason is one line of text, not empty."""
    return isinstance(text, str) and bool(text.strip()) and "\n" not in text \
        and "\r" not in text


def _fault(n, obj, key, before):
    """What makes line `n` no line of the log, or None."""
    if not isinstance(obj, dict) or not isinstance(obj.get("format"), str):
        return "line %d is no %s object" % (n, FORMAT)
    if obj["format"] != FORMAT:
        return "line %d is of format `%s`, not %s" % (n, _shown(obj["format"]), FORMAT)
    for name in obj:
        if name not in KNOWN:
            return "line %d has the unknown field `%s`" % (n, reqlint.shown(name))
    if not isinstance(obj.get("key"), str):
        return "line %d has no key" % n
    if key is not None and obj["key"] != key:
        return "line %d is of key `%s`, not `%s`" % (n, _shown(obj["key"]), key)
    id_ = obj.get("id")
    if not isinstance(id_, str) or reqlint.kind_of(id_) not in TAKES:
        return "line %d's id `%s` is no sentence or quality" % (n, _shown(id_))
    revision = obj.get("revision")
    if type(revision) is not int or not 1 <= revision <= reqlint.LAST_REVISION:
        return "line %d has no revision, a whole number from 1 to %d" % (
            n, reqlint.LAST_REVISION)
    if before is not None and revision < before:
        return "line %d's revision %d is below line %d's, %d" % (n, revision, n - 1, before)
    date = obj.get("date")
    if not isinstance(date, str) or not DATE.match(date) or not _real_date(date):
        return "line %d has no date of the form YYYY-MM-DD" % n
    present = [name for name in TARGETS if name in obj]
    if not present:
        return "line %d has no target: statements, choices, deferred or proposal" % n
    if len(present) > 1 and present != ["statements", "choices"]:
        alone = [p for p in present if p in ("deferred", "proposal")][0]
        other = [p for p in present if p != alone][0]
        return "line %d has `%s` beside `%s`" % (n, alone, other)
    for name in present:
        if name in FORMS:
            fault = _values(n, obj, name)
            if fault:
                return fault
        elif name == "deferred" and not one_line(obj[name]):
            return "line %d's `deferred` is not one line of text" % n
        elif name == "proposal" and (not isinstance(obj[name], str)
                                     or not PROPOSAL.match(obj[name])):
            return "line %d's `proposal` `%s` is not of the form P<n>" % (n, _shown(obj[name]))
    return None


def _real_date(text):
    try:
        datetime.date(int(text[:4]), int(text[5:7]), int(text[8:]))
    except ValueError:
        return False
    return True


def read_lines(data, key=None):
    """The lines of a log's bytes, as objects, oldest first; a Refusal (`bad_log`) that names
    the line. A log is zero bytes or lines each ended by one newline."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise Refusal("line %d is not UTF-8" % (data.count(b"\n", 0, exc.start) + 1),
                      "bad_log")
    raws = text.split("\n")
    last = raws.pop()
    if last:
        raise Refusal("line %d has no newline at its end" % (len(raws) + 1), "bad_log")
    found, before = [], None
    loads = json.JSONDecoder(object_pairs_hook=_pairs, parse_int=_whole).decode
    for n, raw in enumerate(raws, 1):
        if not raw.strip():
            raise Refusal("line %d is blank" % n, "bad_log")
        try:
            obj = loads(raw)
        except (ValueError, RecursionError):
            raise Refusal("line %d is not JSON" % n, "bad_log")
        fault = _fault(n, obj, key, before)
        if fault:
            raise Refusal(fault, "bad_log")
        before = obj["revision"]
        found.append(obj)
    return found


def read_log(path, key):
    """The allocation log's lines; an absent log is an empty one. A log that cannot be read is
    a Refusal that names the path and the line."""
    if not os.path.lexists(path):
        return []
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        raise Refusal("%s: cannot read the allocation log (%s)" % (
            reqlint.shown(path, None), exc.strerror or exc.__class__.__name__), "bad_log")
    try:
        return read_lines(data, key)
    except Refusal as exc:
        raise Refusal("%s: %s" % (reqlint.shown(path, None), exc.message), exc.code)
