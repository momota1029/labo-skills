# -*- coding: utf-8 -*-
"""Which pathways the statements touch. A statement names a target; the target stands for genes (the family
declared in vocab.yaml); the project's `pathways` records (Reactome, from the genes' UniProt entries) say which
pathways each gene is in. Put together: for every pathway, the genes among the statements' targets, the
statements about them, and which way the records of those statements go. It is a count of what the survey
holds, not a statement about the pathway: a gene sits in many pathways, a statement may stop or raise the target,
and the direction is that of the readout the records measured."""
from collections import Counter, OrderedDict

DIRS = ("down", "up", "none", "mixed")


def claim_genes(P, cid):
    scope = P.claims[cid].get("scope") or {}
    role = P.schema.get("key_role", "target")
    vals = scope.get(role) or []
    vals = vals if isinstance(vals, list) else [vals]
    genes = []
    for v in vals:
        for g in P.key_members(v):
            if g not in genes:
                genes.append(g)
    return genes


def claim_direction(P, cid):
    """The direction most of the claim's supporting records go, or 'mixed' when they split evenly."""
    c = P.claims[cid]
    ds = Counter(P.records[r].get("direction") for r in (c.get("supports") or []) if r in P.records)
    ds.pop(None, None)
    if not ds:
        return None
    top = ds.most_common()
    if len(top) > 1 and top[0][1] == top[1][1]:
        return "mixed"
    return top[0][0]


def gene_pathways(P):
    """{gene: [(id, name), ...]} from the project's pathways records."""
    out = {}
    for r in P.records.values():
        if r.get("kind") == "pathways":
            g = (r.get("about") or {}).get(P.schema.get("key_role", "target"))
            if g:
                out.setdefault(g, [])
                for p in r.get("value") or []:
                    if isinstance(p, dict) and p.get("id") and (p["id"], p.get("name")) not in out[g]:
                        out[g].append((p["id"], p.get("name")))
    return out


def table(P, min_genes=2):
    """Rows, most statements first: pathway id and name, the genes touched, the statements, the direction counts."""
    gp = gene_pathways(P)
    genes_of = {cid: claim_genes(P, cid) for cid in P.claims if P.claims[cid].kind != "gap"}
    dirs = {cid: claim_direction(P, cid) for cid in genes_of}
    by = OrderedDict()
    for cid, gs in genes_of.items():
        seen = set()
        for g in gs:
            for pid, name in gp.get(g, []):
                row = by.setdefault(pid, {"id": pid, "name": name, "genes": set(), "claims": []})
                row["genes"].add(g)
                if (pid, cid) not in seen:
                    row["claims"].append(cid)
                    seen.add((pid, cid))
    rows = []
    for row in by.values():
        if len(row["genes"]) < min_genes:
            continue
        row["genes"] = sorted(row["genes"])
        row["dirs"] = Counter(dirs[c] for c in row["claims"] if dirs[c])
        rows.append(row)
    rows.sort(key=lambda r: (-len(r["claims"]), -len(r["genes"]), r["name"] or ""))
    return rows
