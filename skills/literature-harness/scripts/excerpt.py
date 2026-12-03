# -*- coding: utf-8 -*-
"""Excerpts: a chosen few of the items of a group, kept as a list that can be changed.

`pool/excerpts.yaml` is a list of {id, label, from, items, dropped, order, note}. `from` says where the
candidates were taken (`{screen: [down]}`); `items` is the excerpt itself, in the order it is read; `dropped`
are the candidates a person took out, so a later suggestion does not offer them again. The machine proposes
(`suggest`); a person decides (`add`, `drop`, or editing the file). Nothing here reads a paper: the
candidates are ranked from the pool — where the literature differs from what the table says, which
statements conflict, which are strongest, which items have nothing yet."""
import re
from collections import OrderedDict

import yaml

import lit
import tags

SCORE = {"differs": 100, "mixed": 60, "conflict": 50, "agrees": 10, "nothing": 5}
STRENGTH = {"common": 3, "conditional": 2, "single": 1}
REASON_JA = {"differs": "文献の向きが表と違う", "mixed": "文献の向きが割れている", "conflict": "食い違いの文がある",
             "agrees": "文献の向きが表と合う", "nothing": "この項目の文がまだない"}


CAND = 12     # how many the machine proposes as candidates of a group


def path(P):
    return P.root / "pool/excerpts.yaml"


def load(P):
    d = lit.load_yaml(path(P), []) or []
    return [x for x in d if isinstance(x, dict) and x.get("id")]


def save(P, sets):
    path(P).write_text(yaml.safe_dump(sets, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")


def parse_from(P, specs):
    """['screen=down', 'screen=up'] -> {'screen': ['down', 'up']}"""
    out = OrderedDict()
    for s in specs or []:
        k, _, v = s.partition("=")
        out.setdefault(k, []).append(v)
    for k in out:
        if k not in tags.facets(P) and k != "list":
            raise SystemExit(f"--from {k}: not a tag of pool/tags.yaml (tags: {', '.join(tags.facets(P)) or 'none'})")
    return dict(out)


def base_items(P, frm):
    """Items every filter of `frm` takes (a tag value, or a class of the list)."""
    got = None
    import extract
    lc = extract.list_classes(P)
    for k, vs in (frm or {}).items():
        ids = set(sum((lc.get(v, []) for v in vs), [])) if k == "list" else set(tags.items_with(P, k, vs))
        got = ids if got is None else got & ids
    order = [i["id"] for i in P.items or [] if isinstance(i, dict)]
    return [i for i in order if got is None or i in got]


def literature(P, item):
    """What the pool says of an item: its statements, their classes and the directions their supports show."""
    sub = P.schema["subject"]
    cl, dirs, classes = [], set(), []
    for cid, c in P.claims.items():
        if c.kind != "claim" or item not in ((c.get("scope") or {}).get(sub) or []):
            continue
        cl.append(cid)
        classes.append(lit.classify(P, c.fm))
        for r in c.get("supports", []):
            d = (P.records.get(r) or {}).get("direction")
            if d:
                dirs.add(d)
    return {"claims": cl, "classes": classes, "dirs": dirs}


def judge(P, item, frm):
    """(score, [reasons]) for an item against the expectations its tags declare."""
    lt = literature(P, item)
    why = []
    if not lt["claims"]:
        return SCORE["nothing"], ["nothing"], lt
    score = 0
    for k in frm or {}:
        v = tags.value_of(P, k, item)
        exp = (tags.facets(P)[k].get("expect") or {}).get(v)
        if exp:
            if exp not in lt["dirs"]:
                why.append("differs"); score += SCORE["differs"]
            elif len(lt["dirs"]) > 1:
                why.append("mixed"); score += SCORE["mixed"]
            else:
                why.append("agrees"); score += SCORE["agrees"]
    if "conflict" in lt["classes"]:
        why.append("conflict"); score += SCORE["conflict"]
    score += max((STRENGTH.get(c, 0) for c in lt["classes"]), default=0)
    return score, why or ["agrees"], lt


def suggest(P, frm, exclude=(), n=None):
    """[(score, item, reasons, lit)] best first; the items in `exclude` are not offered."""
    rows = []
    for i in base_items(P, frm):
        if i in set(exclude):
            continue
        s, why, lt = judge(P, i, frm)
        rows.append((s, i, why, lt))
    # by how much the literature says (statements, most first); the hints above only break ties; items with nothing stay, last
    rows.sort(key=lambda r: (-len(r[3]["claims"]), -r[0], str(P.item(r[1]).get("name") if P.item(r[1]) else r[1]).lower()))
    return rows[:n] if n else rows


def get(P, sid):
    for s in load(P):
        if s["id"] == sid:
            return s
    raise SystemExit(f"{sid}: no such excerpt (pool/excerpts.yaml: {', '.join(s['id'] for s in load(P)) or 'none'})")


def new(P, sid, frm, label=None, n=12, order=None):
    sets = load(P)
    if any(s["id"] == sid for s in sets):
        raise SystemExit(f"{sid} already exists")
    items = [r[1] for r in suggest(P, frm, n=n)]
    s = {"id": sid, "label": label or sid, "from": frm, "order": order or "conflict", "items": items, "dropped": []}
    sets.append(s)
    save(P, sets)
    return s


def bound(P):
    """{(facet, value): excerpt} for the excerpts that are one value of one tag: their items are the marks of that value."""
    out = {}
    for s in load(P):
        f = s.get("from") or {}
        if len(f) == 1:
            (k, vs), = f.items()
            if k != "list" and len(vs) == 1:
                out[(k, vs[0])] = s
    return out


def marked(P, facet, value):
    """The items a tag value marks now: those kept in its excerpt, or every item of the value when none is kept."""
    ex = bound(P).get((facet, value))
    return [i for i in ex.get("items") or [] if P.item(i)] if ex else tags.items_with(P, facet, [value])


def for_tag(P, facet, value):
    """The excerpt that marks the items of a tag value: the one already kept, or a new one holding all of them."""
    got = bound(P).get((facet, value))
    if got:
        return got
    if facet not in tags.facets(P) or value not in dict(tags.values(P, facet)):
        raise SystemExit(f"{facet}={value}: not a tag value")
    sid, k = f"ex-{facet}-{value}", 1
    taken = {s["id"] for s in load(P)}
    while sid in taken:
        k += 1
        sid = f"ex-{facet}-{value}-{k}"
    return new(P, sid, {facet: [value]}, f"{tags.label_of(P, facet, value)}", n=None)


def change(P, sid, names, add):
    sets = load(P)
    s = next((x for x in sets if x["id"] == sid), None)
    if s is None:
        raise SystemExit(f"{sid}: no such excerpt")
    ids = tags.match_items(P, names)
    bad = [n for n, i in zip(names, ids) if i is None]
    if bad:
        raise SystemExit("not items of the list: " + ", ".join(bad))
    items, dropped = list(s.get("items") or []), list(s.get("dropped") or [])
    for i in ids:
        if add:
            if i not in items:
                items.append(i)
            if i in dropped:
                dropped.remove(i)
        else:
            if i in items:
                items.remove(i)
            if i not in dropped:
                dropped.append(i)
    s["items"], s["dropped"] = items, dropped
    save(P, sets)
    return s


def check(P, E):
    ids = {i["id"] for i in P.items or [] if isinstance(i, dict)}
    seen = set()
    for s in load(P):
        if s["id"] in seen:
            E.append(("ERR", "EXCERPT-ID", s["id"], "two excerpts with this id"))
        seen.add(s["id"])
        for i in list(s.get("items") or []) + list(s.get("dropped") or []):
            if i not in ids:
                E.append(("ERR", "EXCERPT-ITEM", s["id"], f"{i} is not an item"))
        for k in (s.get("from") or {}):
            if k not in tags.facets(P) and k != "list":
                E.append(("ERR", "EXCERPT-FROM", s["id"], f"from {k!r}: not a tag"))
        if not s.get("items"):
            E.append(("WARN", "EXCERPT-EMPTY", s["id"], "no item"))
