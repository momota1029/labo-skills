# -*- coding: utf-8 -*-
"""What the maps cover of the list, and how well their lines are founded.

The list's classes (the targets the table gives its items) are what the maps are for: a class that is on no map is invisible to
the reader of the maps. With the gene layer (`genes.class_genes`) a class has genes, and a node of a map that names one of them
is where the class sits. This reports, for every map, its nodes and lines by what founds them (a statement; a Reactome set that
holds both ends; nothing yet), the nodes that stand alone, and the classes of the list that no map shows, with the number of items
each holds — so a map grows by the classes with most items first, and a detail map is built for a group of them.

    lit.py diagram-audit
"""
import html as H
from collections import Counter, OrderedDict

import lit

e = H.escape


def basis_of(el):
    if el.get("claim"):
        return "claim"
    if el.get("pathway") or el.get("within"):
        return "pathway"
    if el.get("basis"):
        return "records"
    return "none"


def maps(P):
    """{map id: {nodes, edges, basis: Counter, alone: [node], genes: {gene: [node]}}}."""
    out = OrderedDict()
    for did, dg in P.diagrams.items():
        nodes, edges = dg.get("nodes") or {}, dg.get("edges") or []
        deg = Counter()
        for ed in edges:
            deg[ed.get("from")] += 1; deg[ed.get("to")] += 1
        genes = {}
        for nid, n in nodes.items():
            for g in n.get("genes") or []:
                genes.setdefault(g, []).append(nid)
        out[did] = {"title": dg.get("title") or did, "nodes": len(nodes), "edges": len(edges),
                    "basis": Counter(basis_of(ed) for ed in edges), "genes": genes,
                    "alone": [] if dg.get("overview") else [n for n in nodes if not deg[n]]}     # an overview joins regions, not boxes
    return out


def coverage(P):
    """{class: {genes, items, on: [(map id, node)]}} for every class of the list that has genes, and the list of classes
    with none decided."""
    import extract
    import genes as G
    lc = extract.list_classes(P)
    ms = maps(P)
    out, nogenes = OrderedDict(), []
    for cls, (gs, how) in G.class_genes(P).items():
        if not gs:
            nogenes.append(cls)
            continue
        on = [(did, nid) for did, m in ms.items() for g in gs for nid in m["genes"].get(g, [])]
        on = list(dict.fromkeys(on))
        out[cls] = {"genes": gs, "items": len(lc.get(cls, [])), "on": on}
    return out, nogenes


def summary(P):
    ms = maps(P)
    cov, nogenes = coverage(P)
    off = sorted(((c, v) for c, v in cov.items() if not v["on"]), key=lambda kv: (-kv[1]["items"], kv[0]))
    return {"maps": ms, "classes": len(cov) + len(nogenes), "with_genes": len(cov), "on_a_map": sum(1 for v in cov.values() if v["on"]),
            "off": off, "no_genes": nogenes}


def report(P):
    s = summary(P)
    lines = [f"classes of the list: {s['classes']}; with genes: {s['with_genes']}; on some map: {s['on_a_map']}; on no map: {len(s['off'])}"]
    for did, m in s["maps"].items():
        b = m["basis"]
        lines.append(f"{did}: {m['nodes']} nodes, {m['edges']} lines (statement {b['claim']}, pathway {b['pathway']}, records {b['records']}, "
                     f"nothing yet {b['none']}); alone: {', '.join(m['alone']) or '-'}")
    miss = overview_missing(P)
    lines.append(f"classes of the list not on the overview: {len(miss)}" + (f" ({', '.join(miss[:12])})" if miss else ""))
    lines.append("classes on no map (items):")
    for c, v in s["off"]:
        lines.append(f"  {v['items']:2}  {c}  {', '.join(v['genes'][:6])}")
    return "\n".join(lines)


def body(P):
    """A folded section for the head of the diagrams page."""
    s = summary(P)
    if not s["classes"]:
        return ""
    rows = "".join(f'<tr><td><a href="#dg-{e(did)}">{e(m["title"])}</a></td><td>{m["nodes"]}</td><td>{m["edges"]}</td><td>{m["basis"]["claim"]}</td>'
                   f'<td>{m["basis"]["pathway"]}</td><td>{m["basis"]["none"]}</td><td class="note">{e("、".join(m["alone"])) or "—"}</td></tr>'
                   for did, m in s["maps"].items())
    off = "".join(f'<li>{e(c)} <span class="note">（薬 {v["items"]}・{e("、".join(v["genes"][:4]))}）</span></li>' for c, v in s["off"])
    return ('<details class="sec" id="dg-audit"><summary>地図が覆っているもの（一覧の標的の分類 '
            f'{s["with_genes"]} 個のうち、どれかの地図にあるもの {s["on_a_map"]} 個）</summary>'
            '<p class="note">一覧の標的の分類は、遺伝子の層で遺伝子に結びつけてある。その遺伝子を持つ箱が、どれかの地図にあれば「載っている」。'
            '線の根拠は、まとめの文（論文）、Reactome の同じ経路、まだない、の 3 つに分けて数えた。</p>'
            '<div class="scroll"><table><tr><th>地図</th><th>箱</th><th>線</th><th>文に支えられた線</th><th>同じ経路の線</th><th>根拠がまだない線</th><th>線のない箱</th></tr>'
            f'{rows}</table></div>'
            + (f'<h4>どの地図にも載っていない分類（{len(s["off"])} 個、薬の多い順）</h4><ul>{off}</ul>' if off else "")
            + "</details>")


def overview_missing(P):
    """The classes of the list (with genes) that have no box on a built overview (`overview: true`); [] without one."""
    import overview_map as OV
    ov = OV.overview_id(P)
    dg = P.diagrams.get(ov) or {}
    if not dg.get("overview"):
        return []
    on = {g.upper() for n in (dg.get("nodes") or {}).values() for g in lit.keys_of(n)}
    cov, _nogenes = coverage(P)
    return [c for c, v in cov.items() if not ({g.upper() for g in v["genes"]} & on)]
