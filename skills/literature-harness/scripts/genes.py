# -*- coding: utf-8 -*-
"""The gene layer, kept apart from the targets.

What a drug acts on (its *target*) is a protein, an enzyme or a class of them; it is not a gene. The genes are a separate
layer joined to the targets by a table: target (a name the project uses) -> the genes that code for it. This module
collects which genes the project already names (the nodes of the diagrams, the mechanisms of the items, the members of a
target family in `vocab.yaml`, and `pool/target-genes.yaml` where a person states them), fetches a record for each from
NCBI Gene in the project's species, and writes `genes.html`: for every gene, what it is, where the project uses it and
what the pool says about it. A class of the list whose genes are not known is listed as such, not guessed.

pool/genes.yaml        {SYMBOL (as the project writes it): {mouse: {...record of the species...} | missing: reason, via, fetched, src}}
pool/target-genes.yaml {target or list class: [SYMBOL, ...]  |  {genes: [...], note} | {none: reason}}   (written by a person)
"""
import html as H
import re
from collections import OrderedDict, defaultdict
from pathlib import Path

import lit

e = H.escape
SRC = "src-ncbi-gene"


def path(P):
    return P.root / "pool/genes.yaml"


def load(P):
    d = lit.load_yaml(path(P), {}) or {}
    return {k: v for k, v in d.items() if isinstance(v, dict)}


def declared(P):
    """What a person stated: {target or class: {genes, note, none}}."""
    d = lit.load_yaml(P.root / "pool/target-genes.yaml", {}) or {}
    out = {}
    for k, v in d.items():
        if isinstance(v, list):
            out[str(k)] = {"genes": [str(x) for x in v]}
        elif isinstance(v, dict):
            out[str(k)] = {"genes": [str(x) for x in v.get("genes") or []], "note": v.get("note"), "none": v.get("none")}
    return out


def _vocab_keys(P, name):
    t = (getattr(P, "vocab", None) or {}).get("target") or {}
    return list((t.get(name) or {}).get("keys") or []) if isinstance(t.get(name), dict) else []


def class_genes(P):
    """{class of the list: ([genes], how)} for every class of the list: stated by a person, or the mechanisms of its items,
    or the members of a family named like it (or like one of the names its statements carry); ([], reason) when none."""
    import extract
    lc = extract.list_classes(P)
    names = extract.list_names(P)
    stated = declared(P)
    out = OrderedDict()
    for cls, its in lc.items():
        if cls in stated:
            s = stated[cls]
            out[cls] = (s["genes"], "stated" if s["genes"] else (s.get("none") or "none"))
            continue
        gs = list(_vocab_keys(P, cls))   # the class's own family when the vocabulary has one
        if not gs:                        # else the plain names its statements carry for it (not a combination such as "A + B" or "A（B 経路）")
            for n in names.get(cls, []):
                if re.search(r"\+|（|\(", n):
                    continue
                for g in _vocab_keys(P, n):
                    if g not in gs:
                        gs.append(g)
        how = "vocab" if gs else ""
        if not gs:            # only when the class names no family: what its items act on (a drug's other targets are not the class's)
            for i in its:
                for m in (P.item(i) or {}).get("mechanisms") or []:
                    for g in m.get("genes") or []:
                        if g not in gs:
                            gs.append(g); how = "mechanism"
        out[cls] = (gs, how or "unknown")
    return out


def collect(P):
    """{symbol: [where]}: every gene the project names."""
    got = OrderedDict()

    def add(g, w):
        got.setdefault(str(g), [])
        if w not in got[str(g)]:
            got[str(g)].append(w)
    for did, dg in P.diagrams.items():
        for nid, n in (dg.get("nodes") or {}).items():
            for g in n.get("genes") or []:
                add(g, f"diagram {did}")
    for cls, (gs, how) in class_genes(P).items():
        for g in gs:
            add(g, f"class {cls}")
    for k, s in declared(P).items():
        for g in s["genes"]:
            add(g, f"stated for {k}")
    for did, spec in (lit.load_yaml(P.root / "pool/map-groups.yaml", {}) or {}).items():       # maps declared by what they hold
        for n in (spec or {}).get("nodes") or []:
            for g in n.get("genes") or []:
                add(g, f"declared map {did}")
    import markers_panel
    for m in (markers_panel.load(P).get("markers") or []):
        for g in m.get("genes") or []:
            add(g, f"marker {m.get('id')}")
    return got


def fetch(P, symbols=None, again=False, offline=False):
    """Fetch the NCBI Gene record of every gene the project names that has none yet (or `symbols`)."""
    import yaml
    from adapters import genes as AG
    from adapters.http import Fetcher
    F = Fetcher(P.path("cache", "cache"), offline=offline, delay=0.4)
    have = load(P)
    want = list(symbols) if symbols else list(collect(P))
    done = 0
    for g in want:
        if g in have and not again and have[g].get("mouse") is not None:
            continue
        rec = AG.lookup(F, g, (P.cfg.get("genes") or {}).get("organism") or AG.ORGANISM)
        have[g] = {"mouse": {k: v for k, v in rec.items()} if "missing" not in rec else None,
                   **({"missing": rec["missing"]} if "missing" in rec else {}),
                   "src": SRC, "fetched": F.today}
        done += 1
        print(f"{g}: " + (f"{rec['symbol']} (Entrez {rec['entrez']}, {rec['match']})" if "missing" not in rec else rec["missing"]), flush=True)
    path(P).write_text(yaml.safe_dump(dict(sorted(have.items())), allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")
    return done


def uses(P):
    """For every gene: the diagrams and nodes, the classes of the list, the items, how many statements and records."""
    import extract
    rows = extract._memo(P, "_x_rows", lambda: {c: extract.claim_row(P, c) for c in P.claims})
    cg = class_genes(P)
    use = defaultdict(lambda: {"nodes": [], "classes": [], "items": [], "claims": 0, "records": 0})
    for did, dg in P.diagrams.items():
        for nid, n in (dg.get("nodes") or {}).items():
            for g in n.get("genes") or []:
                use[g]["nodes"].append((did, nid, str(n.get("label") or nid).replace("\n", " ")))
    lc = extract.list_classes(P)
    stated = declared(P)
    for cls, (gs, how) in cg.items():
        label = cls + ("（要確認）" if how == "stated" and "要確認" in str((stated.get(cls) or {}).get("note") or "") else "")
        for g in gs:
            use[g]["classes"].append(label)
            for i in lc.get(cls, []):
                if i not in use[g]["items"]:
                    use[g]["items"].append(i)
    keymap = defaultdict(set)
    for cid, f in rows.items():
        if P.claims[cid].kind != "claim":
            continue
        for t in f.get("target") or []:
            for g in extract.keys_of_value(P, "target", t):
                keymap[g].add(cid)
    for g in list(use):
        use[g]["claims"] = len(keymap.get(g, ()))
    for r in P.records.values():
        t = (r.get("about") or {}).get("target")
        for x in (t if isinstance(t, list) else [t]):
            if isinstance(x, str):
                for g in extract.keys_of_value(P, "target", x):
                    if g in use:
                        use[g]["records"] += 1
    return use


CSS = """<style>
.gn td,.gn th{vertical-align:top;font-size:13px}.gn .sym{font-weight:700;white-space:nowrap}.gn details summary{cursor:pointer;color:var(--acc)}
.gn .miss{color:var(--bad)}.gn .note{color:var(--mute);font-size:12px}.gn input.gf{margin:6px 0;padding:3px 8px;width:16em}
</style>"""


def body(P):
    info, use, cg = load(P), uses(P), class_genes(P)
    organism = "マウス"
    rows = []
    for g in sorted(info, key=lambda g: (-(use[g]["claims"] if g in use else 0), g.lower())):
        rec = info[g].get("mouse") or {}
        u = use.get(g) or {"nodes": [], "classes": [], "items": [], "claims": 0, "records": 0}
        sym = rec.get("symbol") or g
        link = (f'<a href="https://www.ncbi.nlm.nih.gov/gene/{e(rec["entrez"])}">NCBI Gene {e(rec["entrez"])}</a>' if rec.get("entrez") else "")
        warn = (' <span class="miss">（別名で見つかった）</span>' if rec.get("match") == "alias" else "") if rec else ' <span class="miss">（見つからなかった）</span>'
        nodes = "、".join(f'<a href="diagrams.html#el-{e(d)}--{e(n)}">{e(lab)}</a>' for d, n, lab in u["nodes"][:6])
        summ = (f'<details><summary>働き</summary><span class="note">{e(rec["summary"])}</span></details>' if rec.get("summary") else "")
        rows.append(f'<tr id="g-{e(g)}"><td class="sym">{e(sym)}<br><span class="note">{e(g)}</span>{warn}</td>'
                    f'<td>{e(rec.get("name") or info[g].get("missing") or "—")}{summ}</td>'
                    f'<td class="note">{e("、".join((rec.get("aliases") or [])[:8]))}</td>'
                    f'<td class="note">{e(("chr" + str(rec["chromosome"])) + ((" " + str(rec["band"])) if rec.get("band") and not str(rec["band"]).startswith(str(rec["chromosome"])) else (" " + str(rec["band"])[len(str(rec["chromosome"])):].strip() if rec.get("band") else ""))) if rec.get("chromosome") else ""}</td>'
                    f'<td>{nodes or "—"}</td><td class="note">{e("、".join(u["classes"][:4])) or "—"}</td>'
                    f'<td>{len(u["items"])}</td><td>{u["claims"]}</td><td>{u["records"]}</td><td>{link}</td></tr>')
    unknown = [(c, how) for c, (gs, how) in cg.items() if not gs]
    unk = ""
    if unknown:
        unk = ('<h3>遺伝子がまだ決まっていない、一覧の標的の分類</h3><p class="note">分類が広すぎるか、対応する遺伝子をまだ決めていない。'
               '決めるには <code>pool/target-genes.yaml</code> に <code>分類名: [遺伝子, …]</code> を書く（広すぎて決められないものは '
               '<code>none: 理由</code>）。推測では決めない。</p><ul>'
               + "".join(f'<li>{e(c)} <span class="note">（{e(how)}）</span></li>' for c, how in unknown) + "</ul>")
    return (CSS + '<div class="gn"><h2>遺伝子</h2>'
            f'<p class="note">標的は、薬が止めるタンパク質や酵素（またはその分類）で、遺伝子ではない。ここは別の層で、標的のタンパク質をコードする{organism}の遺伝子を、'
            '図の箱・一覧の標的の分類・語彙の族から集めて並べた。記号・名前・別名・位置・働きは NCBI Gene（公開情報）から取った。'
            f'「文」「記録」は、その遺伝子を標的に持つ、この調べものの文と記録の数。遺伝子 {len(rows)} 個。</p>'
            '<input class="gf" placeholder="絞り込み（記号・名前・別名）" oninput="var s=this.value.toLowerCase();document.querySelectorAll(\'.gn tbody tr\').forEach(function(r){r.style.display=r.textContent.toLowerCase().indexOf(s)<0?\'none\':\'\';})">'
            '<div class="scroll" style="overflow-x:auto"><table><thead><tr><th>遺伝子</th><th>名前・働き</th><th>別名</th><th>位置</th><th>図の箱</th>'
            '<th>一覧の標的の分類</th><th>薬</th><th>文</th><th>記録</th><th>外部</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></div>" + unk + "</div>")
