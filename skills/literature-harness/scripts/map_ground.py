# -*- coding: utf-8 -*-
"""Where a kind and a region of the overview sit, from an open pathway source instead of a guess.

The position of a box (which region it is in, which kind it belongs to) rests on the Reactome hierarchy (CC0): a kind is grounded
by the few Reactome pathways that hold its targets (the smallest that hold the most, at most three, never a top-level one); a
region by the top-level pathways most of its targets fall under. What the lines say (promotes, inhibits) stays coarse and comes
from the maps and the relation records; this module only says where things sit.

    tree(P)                      the hierarchy of the project's species: {parent: {id: [ids]}, name: {id: name}, top: [ids], size: {id: n}}
    kind_basis(P, genes)         [{id, name, genes}] and the genes no pathway holds
    region_basis(P, genes)       [(top id, name, n)] the top levels of a region's genes, most first
    draft(P)                     a draft overview declaration (themes, families) from the classes of the list

The tree is read from the Reactome download files (ReactomePathwaysRelation.txt, ReactomePathways.txt and the gene memberships
of NCBI2Reactome_All_Levels.txt), fetched once into the project cache and condensed to `<cache>/reactome-tree.json`; a test or
an offline project may write that file itself. The memberships of the genes are the `pathway-sets` records (`lit.py pathway-sets`).
"""
import json
from collections import Counter

import lit

BASE = "https://reactome.org/download/current/"
PREFIX = {"Mus musculus": "R-MMU-", "Homo sapiens": "R-HSA-"}


def _species(P):
    return (P.cfg.get("genes") or {}).get("organism") or "Mus musculus"


def tree(P, offline=False):
    """The Reactome hierarchy of the project's species, cached as one small JSON."""
    memo = getattr(P, "_reactome_tree", None)
    if memo is not None:
        return memo
    path = P.path("cache", "cache") / "reactome-tree.json"
    if path.is_file():
        P._reactome_tree = json.loads(path.read_text(encoding="utf-8"))
        return P._reactome_tree
    from adapters.http import Fetcher
    F = Fetcher(P.path("cache", "cache"), offline=offline, delay=0.4)
    sp = _species(P)
    pre = PREFIX.get(sp, "R-MMU-")
    parent, name, size = {}, {}, Counter()
    for line in F.get(BASE + "ReactomePathwaysRelation.txt").splitlines():
        a, _t, b = line.partition("\t")
        if a.startswith(pre) and b.startswith(pre):
            parent.setdefault(b.strip(), []).append(a.strip())
    for line in F.get(BASE + "ReactomePathways.txt").splitlines():
        c = line.split("\t")
        if len(c) >= 3 and c[0].startswith(pre):
            name[c[0]] = c[1]
    seen = set()
    for line in F.get(BASE + "NCBI2Reactome_All_Levels.txt").splitlines():
        c = line.split("\t")
        if len(c) >= 6 and c[1].startswith(pre) and (c[0], c[1]) not in seen:
            seen.add((c[0], c[1])); size[c[1]] += 1
    top = sorted(p for p in name if p not in parent)
    P._reactome_tree = {"species": sp, "parent": parent, "name": name, "top": top, "size": dict(size),
                        "source": "Reactome current (ReactomePathwaysRelation.txt, ReactomePathways.txt, NCBI2Reactome_All_Levels.txt)"}
    path.write_text(json.dumps(P._reactome_tree, ensure_ascii=False), encoding="utf-8")
    return P._reactome_tree


def _members(P):
    memo = getattr(P, "_reactome_members", None)
    if memo is None:
        import pathway_sets
        memo = P._reactome_members = {str(g).upper(): m for g, m in pathway_sets.memberships(P, "reactome").items()}
    return memo


def tops_of(P, pid, T=None):
    """The top-level pathways above a pathway (itself when it is one)."""
    T = T or tree(P)
    out, todo, seen = set(), [pid], set()
    while todo:
        x = todo.pop()
        if x in seen:
            continue
        seen.add(x)
        ps = T["parent"].get(x) or []
        if not ps:
            out.add(x)
        todo += ps
    return out


def kind_basis(P, genes, most=3, max_size=600):
    """The pathways that ground a kind: greedily the one holding the most of its genes not yet held (a smaller one first on a
    tie), never a top-level one nor one larger than `max_size` genes, at most `most`. Returns ([{id, name, genes}], [genes no
    Reactome holds no pathway of])."""
    T, M = tree(P), _members(P)
    top = set(T["top"])
    gs = [str(g).upper() for g in genes]
    cand = {}
    for g in gs:
        for pid in M.get(g) or {}:
            if pid not in top and T["size"].get(pid, 0) <= max_size:
                cand.setdefault(pid, set()).add(g)
    left, out = set(g for g in gs if M.get(g)), []
    while left and cand and len(out) < most:
        pid, held = max(cand.items(), key=lambda kv: (len(kv[1] & left), -T["size"].get(kv[0], 10 ** 6), kv[0]))
        if not held & left or (out and len(held & left) < 2):   # a later pathway must add two genes: one is noise
            break
        out.append({"id": pid, "name": T["name"].get(pid, pid), "genes": sorted(held)})
        left -= held
    return out, sorted(g for g in set(gs) if not M.get(g))


def region_basis(P, genes):
    """[(top id, name, number of the genes under it)] most first: where Reactome puts the genes of a region or a kind."""
    T, M = tree(P), _members(P)
    top = set(T["top"])
    c = Counter()
    for g in {str(x).upper() for x in genes}:
        for pid in {p for p in (M.get(g) or {}) if p in top}:
            c[pid] += 1
    return [(pid, T["name"].get(pid, pid), n) for pid, n in c.most_common()]


def ground(P, nodes, regions, members_of):
    """Write the grounding onto a built overview: each box `reactome` ([{id, name, genes}]), `unplaced` (genes no pathway holds) and
    `top` (its top levels); each region `reactome` (top levels holding at least a fifth of its genes). Returns the boxes whose
    top level is not one of their region's ([(box, region, top name)]) — a kind placed where the source does not put it."""
    if not _members(P):
        return None
    try:
        tree(P, offline=True)                          # a build never fetches: `pathway-sets` and `map-draft` do
    except Exception:                                  # no Reactome to hand: the map stays ungrounded
        return None
    off = []
    for r in regions:
        gs = set().union(*[set(nodes[b].get("genes") or []) for b in r["boxes"]]) if r["boxes"] else set()
        rb = region_basis(P, gs)
        held = len({g for g in gs if _members(P).get(g.upper())}) or 1
        r["reactome"] = [{"id": i, "name": nm, "n": n} for i, nm, n in rb if n * 5 >= held][:3]
        for b in r["boxes"]:
            gb = nodes[b].get("genes") or []
            kb, unplaced = kind_basis(P, gb)
            nodes[b]["reactome"] = kb
            if unplaced:
                nodes[b]["unplaced"] = unplaced
            tb = region_basis(P, gb)
            if tb:
                nodes[b]["top"] = [{"id": i, "name": nm, "n": n} for i, nm, n in tb[:2]]
                if r["reactome"] and tb[0][0] not in {x["id"] for x in r["reactome"]} and not any(
                        t[0] in {x["id"] for x in r["reactome"]} and t[2] * 2 >= tb[0][2] for t in tb):
                    off.append((b, r["id"], tb[0][1]))
    return off


def basis_text(basis, unplaced=()):
    if not basis:
        return "資料での位置：Reactome の対応表（この種）に、この標的がない。" if unplaced else ""
    s = "資料での位置（Reactome）：" + "、".join(f"「{b['name']}」（{'・'.join(b['genes'][:6])}{' ほか' if len(b['genes']) > 6 else ''}）"
                                            for b in basis)
    if unplaced:
        s += "。Reactome の対応表（この種）にないもの：" + "・".join(unplaced[:8])
    return s + "。"


def draft(P, regions=5, max_kind=8):
    """A first overview declaration from the classes of the list and Reactome, for a project that has none: each class goes to
    the pathway just under a top level that holds most of its genes, classes sharing that pathway are one kind (labelled by the
    pathway, at most `max_kind` classes), a kind goes to the top level most of its genes fall under, the `regions` largest top levels are the
    regions and the others join 「そのほか」. Labels are Reactome's names: rename them in the project's language before use."""
    import genes as G
    import extract
    lc = extract.list_classes(P)
    T = tree(P)
    M = _members(P)
    top = set(T["top"])
    second = {c for c, ps in T["parent"].items() if any(p in top for p in ps)}     # the pathways just under a top level
    kinds = {}
    for cls, (gs, _how) in G.class_genes(P).items():
        if cls not in lc or not gs:
            continue
        held = Counter(p for g in {str(x).upper() for x in gs} for p in (M.get(g) or {}) if p in second)
        key = max(held, key=lambda p: (held[p], -T["size"].get(p, 10 ** 6), p)) if held else "-"
        kinds.setdefault(key, []).append((cls, list(gs)))
    fam, size = [], Counter()
    for pid, cs in sorted(kinds.items(), key=lambda kv: -len(kv[1])):
        for i in range(0, len(cs), max_kind):
            part = cs[i:i + max_kind]
            gs = sorted({g for _c, g_ in part for g in g_})
            rb = dict((t, n) for t, _nm, n in region_basis(P, gs))
            ups = tops_of(P, pid, T) if pid != "-" else set()       # the kind's own pathway decides its region
            top = max(ups, key=lambda t: (rb.get(t, 0), t)) if ups else "rest"
            size[top] += len(gs)
            fam.append({"label": T["name"].get(pid, "Reactome にない標的") + (f" {i // max_kind + 1}" if len(cs) > max_kind else ""),
                        "note": "", "reactome": [pid] if pid != "-" else [], "theme": top, "members": [c for c, _g in part]})
    keep = [t for t, _n in size.most_common() if t != "rest"][:regions]
    themes = [{"id": lit_slug(t), "label": T["name"].get(t, t), "reactome": [t], "maps": []} for t in keep]
    for f in fam:
        f["theme"] = lit_slug(f["theme"]) if f["theme"] in keep else "rest"
    merged = []                                        # a kind of one class: with the others of its region in 「…のそのほか」
    for t in [x["id"] for x in themes] + ["rest"]:
        alone = [f for f in fam if f["theme"] == t and len(f["members"]) == 1]
        if len(alone) > 1:
            name = next((x["label"] for x in themes if x["id"] == t), "どの区画にもない標的")
            merged.append({"label": f"{name}のそのほか" if t != "rest" else name, "note": "", "reactome": sorted({b for f in alone for b in f["reactome"]}),
                           "theme": t, "members": [m for f in alone for m in f["members"]]})
            fam = [f for f in fam if f not in alone]
    fam += merged
    return {"kind": "overview", "title": "全体図（下書き）", "themes": themes, "families": fam, "max_lines": 60}


def lit_slug(s):
    import re
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-") or "x"
