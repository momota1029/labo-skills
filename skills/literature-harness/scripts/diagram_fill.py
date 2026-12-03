# -*- coding: utf-8 -*-
"""Lines of a map from what the literature holds.

For every two nodes of a map whose genes are joined by relation records (`relations.py`), a line from the one to the other, its type
taken from the relations (phosphorylates, activates, inhibits, binds) and the relation records as its `basis`: the line then says
whom it rests on, and the panel lists the records with their PubMed IDs. A line the map already has between the same two nodes keeps
its own type and basis and gains the relation records. A node may name phenotypes (`phenotypes: [Proliferation, ...]`, the names the
relation source uses) to take the relations that end in an outcome. Nothing is drawn that no record holds. A line is not made up
to join two boxes, and the lines that only repeat a longer route are left to the person (`max_new` keeps a map readable, the
strongest first).

    lit.py diagram-fill --diagram ID [--apply] [--max-new N] [--min-score X]
"""
from collections import Counter, defaultdict

import yaml

import lit
import relations as R

OTHER_JA = {"dephosphorylates": "脱リン酸化", "ubiquitinates": "ユビキチン化", "cleaves": "切断"}      # not types of the diagrams: `other` with this label
TYPE_PRIORITY = ["phosphorylates", "dephosphorylates", "ubiquitinates", "cleaves", "binds", "activates", "inhibits"]


def plan(P, did, max_new=40, min_score=0.0, per_edge=6, dg=None):
    dg = dg if dg is not None else P.diagrams[did]
    nodes = dg.get("nodes") or {}
    gene_node = defaultdict(list)
    pheno_node = defaultdict(list)
    for nid, n in nodes.items():
        for g in lit.keys_of(n):
            gene_node[g.upper()].append(nid)
        for p in n.get("phenotypes") or []:
            pheno_node[str(p).lower()].append(nid)
    have = {}
    for ed in dg.get("edges") or []:
        have[(ed.get("from"), ed.get("to"))] = ed
    groups = defaultdict(list)
    for rid, r in P.records.items():
        if r.get("kind") != "relation":
            continue
        a = ((r.get("about") or {}).get(P.schema.get("key_role", "target")) or "").upper()
        v = r.get("value") or {}
        b = str(v.get("to") or "")
        src = gene_node.get(a)
        dst = (pheno_node.get(b.lower()) if v.get("to_type") == "phenotype" else gene_node.get(b.upper()))
        for x in src or []:
            for y in dst or []:
                if x != y:
                    groups[(x, y)].append(r)
    add, extend = [], []
    for (x, y), rs in groups.items():
        rs = sorted(rs, key=lambda r: -(r["value"].get("score") or 0))
        if (rs[0]["value"].get("score") or 0) < min_score:
            continue
        ids = [r["id"] for r in rs[:per_edge]]
        types = Counter(r["value"].get("type") for r in rs)
        typ = next((t for t in TYPE_PRIORITY if types.get(t)), "activates")
        both = {"activates", "inhibits"} <= set(types)
        label = None
        if typ in OTHER_JA:
            typ, label = "other", OTHER_JA[typ]
        item = {"from": x, "to": y, "type": typ, "label": label, "basis": ids, "n": len(rs), "mixed": both,
                "score": rs[0]["value"].get("score") or 0, "id": f"r-{x}-{y}".lower()}
        ex = have.get((x, y)) or have.get((y, x)) if typ != "binds" else (have.get((x, y)) or have.get((y, x)))
        if ex is not None:
            extend.append((ex, item))
        else:
            add.append(item)
    add.sort(key=lambda i: (-i["n"], -i["score"]))
    return add[:max_new], extend, len(add)


def apply(P, did, add, extend):
    p = P.path_of_diagram(did) if hasattr(P, "path_of_diagram") else P.root / f"pool/diagrams/{did}.yaml"
    d = yaml.safe_load(p.read_text(encoding="utf-8"))
    byid = {e["id"]: e for e in d.get("edges") or []}
    for ex, item in extend:
        e = byid.get(ex.get("id"))
        if e is not None:
            b = list(e.get("basis") or [])
            e["basis"] = b + [x for x in item["basis"] if x not in b]
    for item in add:
        e = {"id": item["id"], "from": item["from"], "to": item["to"], "type": item["type"], "basis": item["basis"]}
        if item["mixed"]:
            e["label"] = "向きは条件による"
        elif item.get("label"):
            e["label"] = item["label"]
        d.setdefault("edges", []).append(e)
    p.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False, width=140), encoding="utf-8")
    return p


def report(P, did, max_new=40, min_score=0.0):
    add, extend, total = plan(P, did, max_new, min_score)
    lines = [f"{did}: {len(extend)} lines the map has get relation records; {len(add)} new lines (of {total} possible; strongest first)"]
    for i in add:
        lines.append(f"  + {i['from']} -{i['type']}-> {i['to']}  ({i['n']} relations{', direction depends' if i['mixed'] else ''})")
    return "\n".join(lines)
