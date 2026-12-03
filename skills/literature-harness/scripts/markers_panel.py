# -*- coding: utf-8 -*-
"""A panel of marker genes read against the pool: for every marker, which way the records say it moved, and under which drugs.

`pool/marker-panel.yaml` (written by a person) lists the markers, each with `label`, `genes` (the project's species), `patterns`
(regular expressions matched against the `readout` of a record, case-insensitive), a `stage` and a `note`; the stages are in
`stages:` in the order of the table. The stage of a marker is a placement taken from the field, not a finding of this pool;
the file says so. Nothing here reads a source: the table counts records.

    stages: [ordered stage names]
    markers: [{id, label, genes: [Symbol...], patterns: [regex...], stage, note}]
"""
import html as H
import re
from collections import Counter, OrderedDict, defaultdict

import lit

e = H.escape
DIRS = ("down", "up", "none", "mixed")


def load(P):
    d = lit.load_yaml(P.root / "pool/marker-panel.yaml", {}) or {}
    return d if isinstance(d, dict) and d.get("markers") else {}


def tally(P, panel):
    """{marker id: {n, dirs: Counter, sources: set, drugs: {direction: Counter(name)}, claims: set}}."""
    pats = {m["id"]: [re.compile(x, re.I) for x in m.get("patterns") or []] for m in panel["markers"]}
    out = {m["id"]: {"n": 0, "dirs": Counter(), "sources": set(), "drugs": defaultdict(Counter), "ids": []} for m in panel["markers"]}
    for rid, r in P.records.items():
        a = r.get("about") or {}
        ro = str(a.get("readout") or "")
        if not ro or r.get("direction") not in DIRS:
            continue
        for mid, ps in pats.items():
            if any(p.search(ro) for p in ps):
                o = out[mid]
                o["n"] += 1
                o["dirs"][r["direction"]] += 1
                if r.get("src"):
                    o["sources"].add(r["src"])
                iv = a.get(P.schema["subject"])
                for x in (iv if isinstance(iv, list) else [iv]):
                    if isinstance(x, str):
                        o["drugs"][r["direction"]][(P.item(x) or {}).get("name") or x] += 1
                o["ids"].append(rid)
    return out


def _pathways(P, m, info):
    """The pathways a marker's genes belong to, by source (the memberships of `pathway_sets`)."""
    import pathway_sets as PS
    keys = [k for k in info if any(k.upper() == g.upper() for g in m.get("genes") or [])]
    if not keys:
        return ""
    bits, lists = [], []
    for src in PS.SOURCES:
        mem = PS.memberships(P, src)
        names = sorted({n for k in keys for n in (mem.get(k) or {}).values()})
        if names:
            bits.append(f"{src} {len(names)}")
            lists.append(f'<p class="note"><b>{e(src)}</b>：{e("、".join(names[:25]))}{" …" if len(names) > 25 else ""}</p>')
    if not bits:
        return ""
    return f'<details><summary class="note">入る pathway（{e("・".join(bits))}）</summary>{"".join(lists)}</details>'


def body(P, panel=None):
    panel = panel or load(P)
    if not panel:
        return ""
    import genes as G
    info = G.load(P)
    t = tally(P, panel)
    ja = {"down": "下がる", "up": "上がる", "none": "変わらない", "mixed": "条件による"}
    ja.update({k: v for k, v in (P.schema.get("direction_labels") or {}).items() if k in ja})
    rows = []
    for st in panel.get("stages") or []:
        ms = [m for m in panel["markers"] if m.get("stage") == st]
        if not ms:
            continue
        rows.append(f'<tr><th colspan="7" style="text-align:left;background:#f3f0e8">{e(st)}</th></tr>')
        for m in ms:
            o = t[m["id"]]
            def gl_one(g):
                k = next((k for k in info if k.upper() == g.upper()), None)
                return f'<a href="genes.html#g-{e(k)}">{e(g)}</a>' if k else e(g)
            gl = "、".join(gl_one(g) for g in m.get("genes") or [])
            bar = " ".join(f'<span class="d-{k}">{e(ja[k])} {o["dirs"][k]}</span>' for k in DIRS if o["dirs"][k]) or "—"
            def top(k):
                return "、".join(f"{e(n)}（{c}）" for n, c in o["drugs"][k].most_common(5)) or "—"
            rows.append(f'<tr><td><b>{e(m.get("label") or m["id"])}</b><br><span class="note">{gl}</span>{_pathways(P, m, info)}</td><td>{o["n"]}</td>'
                        f'<td>{len(o["sources"])}</td><td>{bar}</td><td>{top("down")}</td><td>{top("up")}</td>'
                        f'<td class="note">{e(m.get("note") or "")}</td></tr>')
    css = ('<style>.mk td,.mk th{vertical-align:top;font-size:13px}.mk .d-down{color:#a12a2a}.mk .d-up{color:#1f5f8b}'
           '.mk .d-none{color:#5b6673}.mk .d-mixed{color:#8a6d00}.mk .note{color:var(--mute);font-size:12px}</style>')
    return (css + '<div class="mk"><h2>マーカー遺伝子</h2>'
            f'<p class="note">{e(panel.get("intro") or "")}'
            '段階は、この分野での定番の位置づけで、この調べものの記録から出した結果ではない（要確認）。表の数は、読み出しにそのマーカーの名前がある記録を、'
            '向きごとに数えたもの。「下げた」「上げた」の欄は、その向きの記録が多かった操作（薬や遺伝子の操作）の上位。</p>'
            '<div class="scroll" style="overflow-x:auto"><table><tr><th>マーカー</th><th>記録</th><th>論文</th><th>向き</th><th>下げた操作</th><th>上げた操作</th><th>注</th></tr>'
            + "".join(rows) + "</table></div></div>")
