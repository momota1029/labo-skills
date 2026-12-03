# -*- coding: utf-8 -*-
"""A map built from a declaration, its lines from the relation records, laid out by the direction of its lines.

`pool/map-groups.yaml`:
    <map id>:
      title: ...
      intro: ...
      classes: [class of the list, ...]          # a node for each: label = the class, genes = what `genes.class_genes` gives
      nodes:   [{id, label, genes: [...], phenotypes: [...], kind, shape}, ...]       # anything else
      outcomes:[{id, label, phenotypes: [...]}, ...]                                   # the outcomes the lines may end in
      max_lines: 60                              # the strongest relation lines kept, so that the map stays readable
    <overview id>:
      kind: overview                             # the map of the maps (overview_map.build): a region for each map in `parts`
      title: ...                                 # (every other map when absent), every box of them once, the classes of the list
      parts: [map id, ...]                       # no map shows in a region of their own, lines between regions counting the
      outcomes: [{id, label, match: [word]}]     # relations that cross them; no drug marks, the tag counts under each box
      themes: [{id, label, maps: [map id]}]      # the regions by function (else a region a map); with themes a map for each
      families: [{label, note, theme, members}]  # region is built too (`region_maps`, default on): the region's boxes opened
      region_maps: true                          # into their targets, a frame a kind, drugs marked (`<overview>-<n>-<theme>`).
      region_max_lines: 70                       # A declared map of a theme is then kept as a source only (`source_only`, not
                                                 # on the pages); a map written by a person is a topic map under its region.
    A family may also carry `desc` (what the kind is, under its frame), `placed` (why it sits in a region the source does not put it
    in: shown as 「置き場所：…」, and `check` no longer warns KIND-PLACE) and `foot: true` (a row of its own at the foot of its region,
    and the last frame, below the rest, of the region map).

The lines are those of `diagram_fill.plan`: the relation records between the genes of two nodes, nothing else. A node that no
relation joins to another is put in a row of its own at the foot ("no relation found among these"), not joined by a guess. A
layer is the longest path from a node nothing points to; the order within a layer follows the nodes that point at it. The drug
marks come from `auto_interventions` as on every map.

    lit.py diagram-build [--only ID] [--from pool/map-groups.yaml]
"""
import re
from collections import defaultdict

import yaml

import lit
import diagram_fill as DF


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")[:28] or "x"


def short(label):
    return re.sub(r"\s*\(.*?\)\s*", " ", str(label)).strip()[:26]


def official_name(P, genes, limit=42):
    """The species' official gene name (NCBI Gene) of a box: one gene's name, or the words the names share and their ends
    ("lysine methyltransferase 5B/5C"); '' when the gene layer has none."""
    import genes as G
    info = G.load(P)
    names = [((info.get(g) or {}).get("mouse") or {}).get("name") for g in genes]
    names = [x for x in names if x]
    if not names:
        return ""
    if len(set(names)) == 1:
        out = names[0]
    else:
        words = [x.split() for x in names]
        common = []
        for col in zip(*words):
            if len(set(col)) != 1:
                break
            common.append(col[0])
        if common:
            rest = sorted({" ".join(w[len(common):]) for w in words if len(w) > len(common)})
            out = " ".join(common) + (" " + "/".join(rest) if rest else "")
        else:
            out = names[0] + " ほか"
    return out if len(out) <= limit else out[:limit - 1] + "…"


def layers(nodes, edges):
    """{node: layer}: the longest path from a node nothing points to (a line that would close a cycle is ignored)."""
    out = defaultdict(list)
    for e in edges:
        out[e["from"]].append(e["to"])
    state, order = {}, []

    def dfs(n):
        state[n] = 1
        for m in out.get(n, []):
            if state.get(m) is None:
                dfs(m)
        state[n] = 2
        order.append(n)
    for n in nodes:
        if state.get(n) is None:
            dfs(n)
    pos = {n: i for i, n in enumerate(reversed(order))}          # a topological order of the graph without its back lines
    layer = {n: 0 for n in nodes}
    for n in sorted(nodes, key=lambda x: pos[x]):
        for m in out.get(n, []):
            if pos[m] > pos[n]:
                layer[m] = max(layer[m], layer[n] + 1)
    return layer


def build(P, did, spec):
    classes = spec.get("classes") or []
    import genes as G
    cg = G.class_genes(P)
    nodes = {}
    same = {}                                                    # classes with the same genes are one box (a vendor lists a class under several names)
    for c in classes:
        gs = (cg.get(c) or ([], ""))[0]
        same.setdefault(frozenset(gs) if gs else ("class", c), []).append((c, list(gs)))
    for grp in same.values():
        c0, gs = grp[0]
        label = short(c0) + (f"（ほか {len(grp) - 1}）" if len(grp) > 1 else "")
        nodes[slug(c0)] = {"label": label, "genes": gs}
        if len(grp) > 1:
            nodes[slug(c0)]["desc"] = "一覧の標的の分類：" + "、".join(c for c, _g in grp)
    for n in spec.get("nodes") or []:
        nodes[n["id"]] = {k: v for k, v in n.items() if k != "id"}
    for o in spec.get("outcomes") or []:
        nodes[o["id"]] = {"label": o["label"], "kind": "readout", "shape": "outcome", "phenotypes": o.get("phenotypes") or []}
    notes = lit.load_yaml(P.root / str((P.cfg.get("maps") or {}).get("notes") or "pool/class-notes.yaml"), {}) or {}
    for c in classes:                                   # a short note under a box of a fine class (written by a person, or drafted and marked so)
        k = slug(c)
        if k in nodes and notes.get(c) and not nodes[k].get("sub"):
            nodes[k]["sub"] = str(notes[c])
    for k, n in nodes.items():
        if not n.get("sub") and notes.get(n.get("label")):
            n["sub"] = str(notes[n["label"]])
    if str((P.cfg.get("maps") or {}).get("notes_fallback", "ncbi")) == "ncbi":     # a box no note covers: the official name of its gene
        for k, n in nodes.items():
            if not n.get("sub") and n.get("genes"):
                n["sub"] = official_name(P, n["genes"])
    draft = {"nodes": {k: dict(v, xy=[0, 0]) for k, v in nodes.items()}, "edges": []}
    add, _ext, total = DF.plan(P, did, int(spec.get("max_lines") or 60), 0.0, 6, dg=draft)
    edges = [{"id": i["id"], "from": i["from"], "to": i["to"], "type": i["type"], "basis": i["basis"],
              **({"label": "向きは条件による"} if i["mixed"] else ({"label": i["label"]} if i.get("label") else {}))} for i in add]
    linked = {e["from"] for e in edges} | {e["to"] for e in edges}
    outcome_ids = {o["id"] for o in spec.get("outcomes") or []}
    deep = layers([n for n in nodes if n in linked], edges)          # the longest path from a box nothing points to
    COLS = int(spec.get("columns") or 6)
    # a long chain would make a tall thin map: the boxes are taken in the order of their depth and set in rows of COLS, the outcomes last
    body_nodes = sorted((n for n in linked if n not in outcome_ids), key=lambda n: (deep[n], n))
    if max((deep[n] for n in body_nodes), default=0) <= int(spec.get("max_layers") or 5):
        lay = {n: deep[n] for n in body_nodes}                       # a shallow map keeps its layers: the direction of the lines is the direction of the page
    else:
        lay = {n: i // COLS for i, n in enumerate(body_nodes)}
    last = (max(lay.values()) if lay else -1) + 1
    for o in outcome_ids:
        if o in linked:
            lay[o] = last
    rows = defaultdict(list)
    for n in nodes:
        if n in lay:
            rows[lay[n]].append(n)
    preds = defaultdict(list)
    for e in edges:
        preds[e["to"]].append(e["from"])
        preds[e["from"]]                                                # (touch)
    xpos = {}
    DX, DY, X0, Y0 = 210, 150, 110, 60
    for L in sorted(rows):
        rows[L].sort(key=lambda n: (sum(xpos.get(p, 0) for p in preds[n] if p in xpos) / max(1, len([p for p in preds[n] if p in xpos])), n))
        for i, n in enumerate(rows[L]):
            xpos[n] = X0 + i * DX
            nodes[n]["xy"] = [xpos[n], Y0 + L * DY]
    lone = [n for n in nodes if n not in lay]
    ymax = Y0 + (max(rows) if rows else 0) * DY
    per = max(1, int(max((len(v) for v in rows.values()), default=6)))
    for i, n in enumerate(lone):
        nodes[n]["xy"] = [X0 + (i % max(per, 6)) * DX, ymax + 160 + (i // max(per, 6)) * 90]
    width = max([xy["xy"][0] for xy in nodes.values()] + [600]) + 160
    height = max([xy["xy"][1] for xy in nodes.values()] + [400]) + 100
    note = (f" 線は、関係のデータベース（SIGNOR）が持っている関係だけ。互いの関係が見つからなかった標的は、下の段に並べた（線を作り上げて"
            f"つないではいない）。{len(lone)} 個。" if lone else " 線は、関係のデータベース（SIGNOR）が持っている関係だけ。")
    dg = {"title": spec.get("title") or did, "intro": (spec.get("intro") or "") + note, "size": [width, height],
          "auto_interventions": True, "marks_max": 4, "marks_per_row": 2, "edge_labels": False, "generated": True,
          "nodes": nodes, "edges": edges}
    return dg, total, len(lone)


def write(P, did, spec):
    if spec.get("kind") == "overview":                  # the map of the maps: built from the other maps (overview_map.build)
        import overview_map as OV
        dg, nreg, nbox, nlinks = OV.build(P, did, spec)
        total, lone = nlinks, 0
    else:
        dg, total, lone = build(P, did, spec)
    if spec.get("source_only"):                         # a source of an overview's region maps: kept, not shown
        dg["source_only"] = True
        P.diagrams.pop(did, None)
        P.source_diagrams = dict(getattr(P, "source_diagrams", {}) or {}, **{did: dg})
    else:
        P.diagrams[did] = dg
    p = save(P, did, dg)
    if spec.get("kind") == "overview":                  # the maps of its regions; those of an earlier build that are gone, removed
        made = getattr(P, "_region_maps", {}) or {}
        for rid, rdg in made.items():
            P.diagrams[rid] = rdg
            save(P, rid, rdg)
        for old in list(P.diagrams):
            if (P.diagrams[old] or {}).get("region_of") == did and old not in made:
                del P.diagrams[old]
                (P.root / f"pool/diagrams/{old}.yaml").unlink(missing_ok=True)
    return p, len(dg["nodes"]), len(dg["edges"]), total, lone


def save(P, did, dg):
    p = P.root / f"pool/diagrams/{did}.yaml"
    p.write_text("# 生成された地図（diagram_layout.py）。宣言は pool/map-groups.yaml。手で直すときは generated を消す。\n"
                 + yaml.safe_dump(dg, allow_unicode=True, sort_keys=False, width=140), encoding="utf-8")
    return p


def run(P, only=None, src="pool/map-groups.yaml"):
    spec = lit.load_yaml(P.root / src, {}) or {}
    out = []
    order = [d for d, s in spec.items() if s.get("kind") != "overview"] + [d for d, s in spec.items() if s.get("kind") == "overview"]
    for o in [s for s in spec.values() if s.get("kind") == "overview" and s.get("region_maps", bool(s.get("themes")))]:
        for t in o.get("themes") or []:                  # a declared map of a theme gives way to the region's map: a source only
            for m in t.get("maps") or []:
                if m in spec and spec[m].get("kind") != "overview":
                    spec[m] = dict(spec[m], source_only=True)
    for did in order:                                    # the overview last: it is made of the maps just built
        if only and did != only:
            continue
        out.append((did,) + write(P, did, spec[did]))
    return out
