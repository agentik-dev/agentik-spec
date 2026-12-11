"""The proposals log of a requirements key: its line, its reader and `raise`.

`requirements/<key>/proposals.jsonl` sits in the records holder beside the allocation log. A
line is a record, which raises a proposal against the product side, or a close, which ends one.
The log is append-only, and its bytes follow the intake log's rules: keys sorted, no space,
UTF-8 as itself, one newline.

    agentik spec raise <key> --kind K (--against ID)... --from TEXT --reason TEXT
                       [--proposed SENTENCE] [--dry-run] [--json]

`raise` finds the holder, the revision and the date as the allocation's writer does, and appends
one record in one write, or nothing. The allocation line that names a proposal is the
allocation writer's (`--proposal P<n>`), so each log has one writer. Nothing in this release
writes a close: the intake writes it, from the release after this one.
"""

import collections
import json
import os

import reqlint

from .intake import Refusal, error_object, shown_path, today
from . import allocation, intake

FORMAT = "agentik.spec-proposal/1"
RAISE_SCHEMA = "agentik.spec.raise/1"
LOG = "proposals.jsonl"
KINDS = ("question", "cannot-meet", "diverged", "uncovered", "remark")
# the kinds that name one or more ids; `uncovered` and `remark` may name none
NAMING = ("question", "cannot-meet", "diverged")
CLOSES = ("taken", "answered", "declined", "removed")
FIELDS = ("format", "key", "id", "revision", "date")
RECORD = ("kind", "against", "from", "reason", "proposed")
CLOSE = ("closed", "as", "text")
KNOWN = frozenset(FIELDS + RECORD + CLOSE)

# one proposal of a key: its record, and its close or None
Proposal = collections.namedtuple("Proposal", "id record close")


# ---- the line ----------------------------------------------------------------------------

def _bytes(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            + "\n").encode("utf-8")


def record_bytes(key, id_, revision, date, kind, against, from_, reason, proposed):
    """A record's bytes: `against` a list of ids, `proposed` a sentence or None."""
    return _bytes({"format": FORMAT, "key": key, "id": id_, "revision": revision, "date": date,
                   "kind": kind, "against": list(against), "from": from_, "reason": reason,
                   "proposed": proposed})


def close_bytes(key, id_, revision, date, closed, as_=None, text=None):
    """A close's bytes: `as_` goes with `taken`, `text` with `answered` and `declined`."""
    obj = {"format": FORMAT, "key": key, "id": id_, "revision": revision, "date": date,
           "closed": closed}
    if as_ is not None:
        obj["as"] = as_
    if text is not None:
        obj["text"] = text
    return _bytes(obj)


# ---- the reader --------------------------------------------------------------------------

_shown = allocation._shown


def _text(n, obj, name):
    if not allocation.one_line(obj[name]):
        return "line %d's `%s` is not one line of text" % (n, name)
    return None


def _record_fault(n, obj, recorded):
    for name in CLOSE:
        if name in obj:
            return "line %d's record holds `%s`, a close's field" % (n, name)
    for name in RECORD:
        if name not in obj:
            return "line %d's record has no `%s`" % (n, name)
    want = "P%d" % (len(recorded) + 1)
    if obj["id"] != want:
        return "line %d's record is %s, and the next record is %s" % (n, obj["id"], want)
    if obj["kind"] not in KINDS:
        return "line %d's kind `%s` is none of %s" % (n, _shown(obj["kind"]), ", ".join(KINDS))
    against = obj["against"]
    if not isinstance(against, list):
        return "line %d's `against` is no list of ids" % n
    seen = set()
    for id_ in against:
        if not isinstance(id_, str) or reqlint.kind_of(id_) not in allocation.TAKES:
            return "line %d's `against` holds `%s`, no sentence or quality" % (n, _shown(id_))
        if id_ in seen:
            return "line %d's `against` holds `%s` twice" % (n, id_)
        seen.add(id_)
    for name in ("from", "reason"):
        fault = _text(n, obj, name)
        if fault:
            return fault
    if obj["proposed"] is not None and not allocation.one_line(obj["proposed"]):
        return "line %d's `proposed` is neither one line of text nor null" % n
    return None


def _close_fault(n, obj, recorded, closed):
    for name in RECORD:
        if name in obj:
            return "line %d's close holds `%s`, a record's field" % (n, name)
    word = obj["closed"]
    if word not in CLOSES:
        return "line %d's close `%s` is none of %s" % (n, _shown(word), ", ".join(CLOSES))
    if "as" in obj:
        if word != "taken":
            return "line %d has `as` with `%s`: `as` goes with `taken` alone" % (n, word)
        if not isinstance(obj["as"], str) or reqlint.kind_of(obj["as"]) != "sentence":
            return "line %d's `as` `%s` is no sentence's id" % (n, _shown(obj["as"]))
    if "text" in obj:
        if word not in ("answered", "declined"):
            return "line %d has `text` with `%s`: `text` goes with `answered` and `declined`" \
                % (n, word)
        fault = _text(n, obj, "text")
        if fault:
            return fault
    if obj["id"] not in recorded:
        return "line %d closes %s, which no record of the log raised" % (n, obj["id"])
    if obj["id"] in closed:
        return "line %d closes %s, closed at line %d" % (n, obj["id"], closed[obj["id"]])
    return None


def _fault(n, obj, key, before, recorded, closed):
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
    if not isinstance(id_, str) or not allocation.PROPOSAL.match(id_):
        return "line %d's id `%s` is not of the form P<n>" % (n, _shown(id_))
    revision = obj.get("revision")
    if type(revision) is not int or not 1 <= revision <= reqlint.LAST_REVISION:
        return "line %d has no revision, a whole number from 1 to %d" % (
            n, reqlint.LAST_REVISION)
    if before is not None and revision < before:
        return "line %d's revision %d is below line %d's, %d" % (n, revision, n - 1, before)
    date = obj.get("date")
    if not isinstance(date, str) or not allocation.DATE.match(date) \
            or not allocation._real_date(date):
        return "line %d has no date of the form YYYY-MM-DD" % n
    if "kind" in obj and "closed" in obj:
        return "line %d holds both `kind` and `closed`: a line is a record or a close" % n
    if "kind" in obj:
        return _record_fault(n, obj, recorded)
    if "closed" in obj:
        return _close_fault(n, obj, recorded, closed)
    return "line %d is neither a record (`kind`) nor a close (`closed`)" % n


def read_lines(data, key=None):
    """The lines of a log's bytes, as objects, oldest first; a Refusal (`bad_log`) that names
    the line. A log is zero bytes or lines each ended by one newline."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise Refusal("line %d is not UTF-8" % (data.count(b"\n", 0, exc.start) + 1),
                      "bad_log")
    raws = text.split("\n")
    if raws.pop():
        raise Refusal("line %d has no newline at its end" % (len(raws) + 1), "bad_log")
    found, before, recorded, closed = [], None, set(), {}
    loads = json.JSONDecoder(object_pairs_hook=allocation._pairs,
                             parse_int=allocation._whole).decode
    for n, raw in enumerate(raws, 1):
        if not raw.strip():
            raise Refusal("line %d is blank" % n, "bad_log")
        try:
            obj = loads(raw)
        except (ValueError, RecursionError):
            raise Refusal("line %d is not JSON" % n, "bad_log")
        fault = _fault(n, obj, key, before, recorded, closed)
        if fault:
            raise Refusal(fault, "bad_log")
        before = obj["revision"]
        if "kind" in obj:
            recorded.add(obj["id"])
        else:
            closed[obj["id"]] = n
        found.append(obj)
    return found


def read_log(path, key):
    """The proposals log's lines; an absent log is an empty one. A log that cannot be read is
    a Refusal that names the path and the line."""
    if not os.path.lexists(path):
        return []
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        raise Refusal("%s: cannot read the proposals log (%s)" % (
            reqlint.shown(path, None), exc.strerror or exc.__class__.__name__), "bad_log")
    try:
        return read_lines(data, key)
    except Refusal as exc:
        raise Refusal("%s: %s" % (reqlint.shown(path, None), exc.message), exc.code)


def proposals_of(lines):
    """Each proposal of a log's lines, by id in number order: a `Proposal` of its record and
    its close or None."""
    found = collections.OrderedDict()
    for line in lines:
        if "kind" in line:
            found[line["id"]] = Proposal(line["id"], line, None)
        else:
            found[line["id"]] = found[line["id"]]._replace(close=line)
    return found


def proposals_at(place, key):
    """Each proposal of `key`, read from its log at `place` (an allocation `Place`)."""
    return proposals_of(read_log(place.proposals, key))
