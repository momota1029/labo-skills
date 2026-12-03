# -*- coding: utf-8 -*-
"""Tags on items: a column of the user's own table (a screen result, a class, a priority) kept as a facet
the readings can be asked for. `pool/tags.yaml`:

    <facet>:
      label: name shown for the facet
      values: {value: label, ...}        # order = order shown
      expect: {value: direction}         # optional: the direction a paper would show for that value
      untagged: label for the items the table does not name
      items: {item-id: value}

A tag is the user's material, not a statement of a paper; it is never a record and counts for no claim."""
import re
from collections import OrderedDict

import lit

UNTAGGED = "-"


def load(P):
    d = lit.load_yaml(P.root / "pool/tags.yaml", {}) or {}
    return OrderedDict((str(k), v) for k, v in d.items() if isinstance(v, dict))


def facets(P):
    if not hasattr(P, "_tags"):
        P._tags = load(P)
    return P._tags


def values(P, facet):
    """[(value, label)] in the order the tag declares, the untagged value last."""
    t = facets(P)[facet]
    out = [(str(v), str(l or v)) for v, l in (t.get("values") or {}).items()]
    return out + [(UNTAGGED, str(t.get("untagged") or "（表にない）"))]


def value_of(P, facet, item):
    return str((facets(P)[facet].get("items") or {}).get(item, UNTAGGED))


def items_with(P, facet, vals):
    """Item ids (in the project's order) whose tag is one of `vals`; UNTAGGED takes every item the table lacks."""
    return [i["id"] for i in P.items or [] if isinstance(i, dict) and value_of(P, facet, i["id"]) in set(vals)]


def label_of(P, facet, v):
    return dict(values(P, facet)).get(v, v)


def match_items(P, names):
    """Item ids for names or ids (case, spacing and dashes ignored; the name as written in a table counts)."""
    k = lambda s: re.sub(r"[\s\-_/()]+", "", str(s)).lower()  # noqa: E731
    by = {}
    for it in P.items or []:
        if isinstance(it, dict):
            for n in (it["id"], it.get("name"), it.get("as_written")):
                if n:
                    by.setdefault(k(n), it["id"])
    return [by.get(k(n)) for n in names]


def tags_import(P, path, facet, label, item_col, value_col, expect=None, untagged=None):
    """Read a table (TSV or CSV) into pool/tags.yaml under `facet`. Returns (assigned, items not found)."""
    import yaml
    rows = lit.read_table(path)
    names = [(r.get(item_col) or "").strip() for r in rows]
    vals = [(r.get(value_col) or "").strip() for r in rows]
    ids = match_items(P, names)
    t = facets(P).get(facet) or {}
    t.setdefault("label", label or facet)
    t.setdefault("values", {})
    t.setdefault("items", {})
    missing = []
    for n, v, i in zip(names, vals, ids):
        if not n or not v:
            continue
        if i is None:
            missing.append(n); continue
        t["values"].setdefault(v, v)
        t["items"][i] = v
    if expect:
        t["expect"] = dict(expect)
    if untagged:
        t["untagged"] = untagged
    allt = dict(facets(P))
    allt[facet] = t
    (P.root / "pool/tags.yaml").write_text(yaml.safe_dump(dict(allt), allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
    P._tags = load(P)
    return len(t["items"]), missing


def check(P, E):
    ids = {i["id"] for i in P.items or [] if isinstance(i, dict)}
    for f, t in facets(P).items():
        vs = set(str(v) for v in (t.get("values") or {}))
        for i, v in (t.get("items") or {}).items():
            if i not in ids:
                E.append(("ERR", "TAG-ITEM", f, f"{i} is not an item"))
            if str(v) not in vs:
                E.append(("ERR", "TAG-VALUE", f, f"{i}: {v!r} is not among the values {sorted(vs)}"))
        if f in ("list", "target", "item", "system", "direction", "class", "source", "pathway", "q", "order", "mark"):
            E.append(("ERR", "TAG-NAME", f, "this name is a facet of the readings already"))


LOOK = {"down": ("▼", "#a12a2a"), "up": ("▲", "#1f5f8b"), "none": ("＝", "#5b6673")}      # by the direction a value expects


def mark_facet(P):
    """The tag whose value the marks of the drugs on a map show: `[maps].mark_tag` of harness.toml, else the first tag; '' for none."""
    cfg = (P.cfg.get("maps") or {})
    if "mark_tag" in cfg:
        return str(cfg["mark_tag"] or "")
    return next(iter(facets(P)), "")


def look(P, facet, value):
    """(glyph, colour) a value is drawn with, or None (an item the table does not name is drawn plainly). A value may say
    `look: {value: {glyph, color}}` in tags.yaml; otherwise the direction it expects (down, up, none) decides."""
    if not facet or value in (None, UNTAGGED):
        return None
    t = facets(P).get(facet) or {}
    own = (t.get("look") or {}).get(value)
    if isinstance(own, dict):
        return own.get("glyph") or "", own.get("color") or "#5b6673"
    return LOOK.get((t.get("expect") or {}).get(value))
