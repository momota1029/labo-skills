# -*- coding: utf-8 -*-
"""Which pathways the statements touch. A statement names a target; the target stands for genes (the family
declared in vocab.yaml); the project's `pathways` records (Reactome, from the genes' UniProt entries) say which
pathways each gene is in. Put together: for every pathway, the genes among the statements' targets, the
statements about them, and which way the records of those statements go. It is a count of what the survey
holds, not a statement about the pathway: a gene sits in many pathways, a statement may stop or raise the target,
and the direction is that of the readout the records measured."""
from collections import Counter, OrderedDict

import re

DIRS = ("down", "up", "none", "mixed")
OPS = ("reduce", "increase")
OP_JA = {"reduce": "止める・減らす操作", "increase": "増やす・活性化する操作"}
REDUCE_KEY = re.compile(r"(^|[-_])(sirna|shrna|kd|ko|cko|mko|knockdown|knockout|deletion|loss|antisense|morpholino|crispri?|inhibitor|dominant-negative|mo|sud|neutralizing|antibody|ab)([-_]|$)", re.I)
INCREASE_KEY = re.compile(r"(^|[-_])(oe|overexpression|agonist|activator|mimic|recombinant|rec|induction|tg)([-_]|$)", re.I)
REDUCE_JA = re.compile(r"阻害|欠損|欠失|ノックダウン|ノックアウト|枯渇|抑制|不活性化|減らす|低下|siRNA|shRNA|アンチセンス|モルフォリノ|拮抗|中和|優性阻害|不活性")
INCREASE_JA = re.compile(r"過剰発現|活性化剤|作動薬|アゴニスト|mimic|ミミック|組換え|添加|誘導発現|増や|恒常活性")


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
    ops = {cid: claim_op(P, cid) for cid in genes_of}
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
        row["by_op"] = {op: Counter(dirs[c] for c in row["claims"] if dirs[c] and ops[c] == op) for op in OPS}
        row["op_unknown"] = sum(1 for c in row["claims"] if dirs[c] and ops[c] is None)
        rows.append(row)
    rows.sort(key=lambda r: (-len(r["claims"]), -len(r["genes"]), r["name"] or ""))
    return rows


def operation_of(P, iv):
    """'reduce', 'increase' or None for one intervention value: a list item by what the vendor and ChEMBL
    say it does, any other by its name and the note vocab.yaml gives it."""
    it = P.item(iv) if hasattr(P, "item") else None
    if it is not None:
        acts = {str(m.get("action") or "").upper() for m in (it.get("mechanisms") or [])}
        if acts & {"INHIBITOR", "ANTAGONIST", "BLOCKER", "NEGATIVE ALLOSTERIC MODULATOR"}:
            return "reduce"
        if acts & {"AGONIST", "ACTIVATOR", "POSITIVE ALLOSTERIC MODULATOR", "OPENER"}:
            return "increase"
        for r in P.records.values():
            if r.get("kind") == "description" and (r.get("about") or {}).get(P.schema["subject"]) == iv:
                txt = str((r.get("value") or {}).get("text") or "")
                if re.search(r"inhibitor|antagonist|blocker|inhibits", txt, re.I):
                    return "reduce"
                if re.search(r"activator|agonist|promotes|activates|inducer", txt, re.I):
                    return "increase"
        return None
    note = str(((P.vocab or {}).get(P.schema["subject"]) or {}).get(iv, {}).get("note") or "")
    for pat_k, pat_j, op in ((REDUCE_KEY, REDUCE_JA, "reduce"), (INCREASE_KEY, INCREASE_JA, "increase")):
        if pat_k.search(str(iv)) or pat_j.search(note):
            # a name that says both (a rescue by overexpression of ...) is read from the key first
            other = INCREASE_KEY if op == "reduce" else REDUCE_KEY
            if op == "reduce" and INCREASE_KEY.search(str(iv)) and not REDUCE_KEY.search(str(iv)):
                continue
            return op
    return None


def claim_op(P, cid):
    """What the statement's operation does to its target, from its interventions: 'reduce', 'increase', or
    None when the interventions are unknown or point both ways."""
    scope = P.claims[cid].get("scope") or {}
    ivs = scope.get(P.schema["subject"]) or []
    ivs = ivs if isinstance(ivs, list) else [ivs]
    ops = {operation_of(P, v) for v in ivs}
    ops.discard(None)
    return ops.pop() if len(ops) == 1 else None


DISEASE = re.compile(r"cancer|tumou?r|carcinoma|leukemia|lymphoma|melanoma|mutant|mutation|fusion|aberrant|oncogen|constitutive signaling|"
                     r"SARS|COVID|virus|viral|infection|bacteri|parasit|malaria|therapeutic|disease|syndrome|resistance|"
                     r"neutrophil degranulation|T helper|T cell|B cell|antigen|interleukin|cytokine", re.I)


def is_disease(name):
    """A pathway named for a disease, a mutation, an infection or an immune cell: kept in the table, but it
    can be hidden, because the survey is about muscle cells."""
    return bool(DISEASE.search(name or ""))


DIR_COLOR = {"down": "#c0392b", "up": "#2a6fb0", "mixed": "#8a8a8a", "none": "#bbb"}


def gene_direction(P, claim_ids, gene):
    """The direction of the statements about one gene: the majority's; 'mixed' when the other direction holds a
    third or more of them."""
    ds = Counter(claim_direction(P, c) for c in claim_ids if gene in claim_genes(P, c))
    ds.pop(None, None)
    if not ds:
        return None
    top, n = ds.most_common(1)[0]
    return "mixed" if (sum(ds.values()) - n) * 3 >= sum(ds.values()) and len(ds) > 1 else top


def matrix_svg(P, rows, max_rows=24, max_genes=40, hide_disease=True):
    """Pathways (rows) by the target genes of the statements (columns): a cell is filled when the gene is in the
    pathway, coloured by the direction of the statements about that gene. Drawn from the same counts as the table."""
    from html import escape as e
    rows = [r for r in rows if not (hide_disease and is_disease(r["name"]))][:max_rows]
    if not rows:
        return ""
    count = Counter(g for r in rows for g in r["genes"])
    genes = [g for g, _ in count.most_common(max_genes)]
    claims = list(P.claims)
    colour = {g: gene_direction(P, claims, g) for g in genes}
    cw, rh, left, top = 16, 16, 300, 110
    W, H = left + cw * len(genes) + 10, top + rh * len(rows) + 10
    out = [f'<svg class="pwm" role="img" aria-label="Pathway と標的遺伝子の対応" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
           f'style="font:11px system-ui,sans-serif;max-width:none">']
    for j, g in enumerate(genes):
        x = left + j * cw + cw / 2
        out.append(f'<text transform="translate({x:.0f},{top - 6}) rotate(-60)" text-anchor="start" fill="#333">{e(g)}</text>')
    for i, r in enumerate(rows):
        y = top + i * rh
        out.append(f'<text x="{left - 6}" y="{y + 12}" text-anchor="end" fill="#222">{e((r["name"] or r["id"])[:46])}</text>')
        for j, g in enumerate(genes):
            x = left + j * cw
            if g in r["genes"]:
                c = DIR_COLOR.get(colour.get(g), "#bbb")
                out.append(f'<rect x="{x + 1}" y="{y + 1}" width="{cw - 2}" height="{rh - 2}" fill="{c}" rx="2">'
                           f'<title>{e(r["name"] or r["id"])} / {e(g)}</title></rect>')
            else:
                out.append(f'<rect x="{x + 1}" y="{y + 1}" width="{cw - 2}" height="{rh - 2}" fill="#f2f0ea" rx="2"/>')
    out.append("</svg>")
    return "".join(out)
