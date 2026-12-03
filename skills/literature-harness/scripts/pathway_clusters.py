# -*- coding: utf-8 -*-
"""Where the targets of a screen's groups gather: for each pathway, how many of the list's targets in each group of the user's
table (up / NS / down) belong to it, scaled by the size of the group, and whether a group gathers there more than chance.

The unit is the target, not the drug: a drug only carries its group to the target the table gives it (the class of the list), and
a target hit by drugs of several groups carries all of them (that mix is shown, not resolved). A target belongs to a pathway when
one of its genes does (`pathway_sets.py`: Reactome, WikiPathways, GO biological process, SIGNOR). The background of a group is the
targets the screen tested; a target no drug of the screen hit does not count. For each group: n (targets of the group in the
pathway), the share n / N (N = the group's targets that are in some pathway of the source), and a one-sided Fisher test against
the other tested targets, with the Benjamini–Hochberg q within the source and group. With groups of tens of targets the test is
weak; the counts and the targets are the result, the q only an order to look in.

    [clusters] tag = "screen", min_targets = 2, top = 80     (harness.toml; tag defaults to the tag the marks show)
"""
import html as H
import math
from collections import defaultdict

import lit

e = H.escape


def _hyper_sf(k, M, n, N):
    """P(X >= k) for X ~ Hypergeometric(population M, successes n, draws N)."""
    tot = math.comb(M, N)
    return sum(math.comb(n, i) * math.comb(M - n, N - i) for i in range(k, min(n, N) + 1)) / tot if tot else 1.0


def _bh(ps):
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    q, prev = [0.0] * m, 1.0
    for rank, i in reversed(list(enumerate(order, 1))):
        prev = min(prev, ps[i] * m / rank)
        q[i] = prev
    return q


def targets(P, facet):
    """({class: set(groups)}, {class: [genes]}) for the classes of the list the screen tested."""
    import extract
    import genes as G
    import tags as T
    lc = extract.list_classes(P)
    cg = G.class_genes(P)
    groups, genes = {}, {}
    for c, its in lc.items():
        gs = {T.value_of(P, facet, i) for i in its} - {None, T.UNTAGGED}
        if gs and cg.get(c, ([], ""))[0]:
            groups[c], genes[c] = gs, cg[c][0]
    return groups, genes


def analyse(P, source, facet, min_targets=2):
    import pathway_sets as PS
    import tags as T
    mem = PS.memberships(P, source)
    groups, genes = targets(P, facet)
    cls_pw = {c: set().union(*[set(mem.get(g, {})) for g in gs]) if gs else set() for c, gs in genes.items()}
    names = {}
    for g, m in mem.items():
        names.update(m)
    in_any = {c for c, s in cls_pw.items() if s}
    values = [v for v, _l in T.values(P, facet) if v != T.UNTAGGED]
    by_pw = defaultdict(set)
    for c, s in cls_pw.items():
        for p in s:
            by_pw[p].add(c)
    tested = in_any
    rows = []
    for p, members in by_pw.items():
        if len(members) < min_targets:
            continue
        row = {"id": p, "name": names.get(p, p), "members": sorted(members), "n": len(members), "g": {}}
        for v in values:
            grp = {c for c in tested if v in groups[c]}
            k = len(members & grp)
            row["g"][v] = {"n": k, "N": len(grp), "share": (k / len(grp)) if grp else 0.0,
                           "p": _hyper_sf(k, len(tested), len(grp), len(members)) if k else 1.0}
        rows.append(row)
    for v in values:
        qs = _bh([r["g"][v]["p"] for r in rows]) if rows else []
        for r, q in zip(rows, qs):
            r["g"][v]["q"] = q
    return rows, groups, genes, values


SORT_JS = ("<script>document.addEventListener('click',function(ev){var th=ev.target.closest('table.clt th[data-sort]');if(!th)return;"
           "var t=th.closest('table'),i=[].indexOf.call(th.parentNode.children,th),b=t.tBodies[0];"
           "[].slice.call(b.rows).sort(function(x,y){return +x.cells[i].dataset.q-+y.cells[i].dataset.q;}).forEach(function(r){b.appendChild(r);});});</script>")

# Lights a pathway on every map of the page: the boxes holding a gene of its targets, the marks of the drugs on its targets; the
# others fade. On the appendix the picker also ticks those drugs (window.apkSelect). `#pw=<source>:<id>` lights one on arrival.
HL_JS = r"""<script>
(function(){
var D=JSON.parse(document.getElementById('pwdata').textContent);
function clear(){document.body.classList.remove('pwsel');[].forEach.call(document.querySelectorAll('svg.dg .pwon'),function(x){x.classList.remove('pwon');});
 var c=document.getElementById('pwcap');if(c)c.textContent='';}
function light(key){var d=D[key];if(!d)return;clear();var gs={},its={};d.genes.forEach(function(g){gs[g]=1;});d.items.forEach(function(i){its[i]=1;});
 [].forEach.call(document.querySelectorAll('svg.dg .node[data-keys]'),function(n){if(n.dataset.keys.split(',').some(function(k){return gs[k];}))n.classList.add('pwon');});
 [].forEach.call(document.querySelectorAll('svg.dg .el.mk[data-item]'),function(m){if(its[m.dataset.item])m.classList.add('pwon');});
 document.body.classList.add('pwsel');
 [].forEach.call(document.querySelectorAll('details.dgf'),function(f){f.open=!!f.querySelector('svg.dg .node.pwon');});
 if(window.apkSelect)window.apkSelect(d.items);
 var c=document.getElementById('pwcap');if(c)c.innerHTML='光らせている pathway：<b>'+d.name+'</b>（標的 '+d.targets+' 個）　<a href="#" id="pwoff">解除</a>';
 var o=document.getElementById('pwoff');if(o)o.addEventListener('click',function(ev){ev.preventDefault();clear();if(window.apkSelect)window.apkSelect([]);history.replaceState(null,'',location.pathname+location.search);});}
window.pwLight=light;
document.addEventListener('click',function(ev){var b=ev.target.closest('button.pwgo');if(!b)return;light(b.dataset.pw);
 history.replaceState(null,'','#pw='+encodeURIComponent(b.dataset.pw));var f=document.getElementById('a-maps');if(f){f.open=true;f.scrollIntoView({behavior:'smooth'});}});
var m=decodeURIComponent(location.hash).match(/^#pw=(.+)$/);if(m)setTimeout(function(){light(m[1]);var f=document.getElementById('a-maps');if(f){f.open=true;f.scrollIntoView();}},300);
})();
</script>"""
HL_CSS = ("<style>body.pwsel svg.dg .node:not(.pwon){opacity:.3}body.pwsel svg.dg .node.pwon .shape{stroke:#7c3aed;stroke-width:3.5;fill:#ede9fe}"
          "body.pwsel svg.dg .el.mk:not(.pwon){opacity:.08}#pwcap{position:sticky;top:0;background:#f5f3ff;z-index:4;padding:2px 8px}"
          "button.pwgo{font:inherit;font-size:12px;padding:0 .5em;border:1px solid #c4b5fd;border-radius:4px;background:#fff;cursor:pointer}</style>")


def _watch(mem, tfs, marker_of, top=15):
    """What to look at in an RNA-Seq for one pathway: its marker genes, the genes the pathway's transcription regulators move
    (SIGNOR's transcriptional regulations from a member of the pathway), and every gene of it."""
    if not mem:
        return ""
    up = {g.upper() for g in mem}
    marks = sorted({marker_of[g] for g in up if g in marker_of})
    tgt = {}
    for reg in up:
        for t, eff in tfs.get(reg, []):
            d = tgt.setdefault(t.upper(), {"regs": set(), "up": 0, "down": 0})
            d["regs"].add(reg)
            d[eff] = d.get(eff, 0) + 1
    ranked = sorted(tgt.items(), key=lambda kv: (-len(kv[1]["regs"]), kv[0]))[:top]
    down = "、".join((f'<b title="マーカー">{e(t)}</b>' if t in marker_of else e(t))
                     + f'<span class="note">（{"↑" * min(d.get("up", 0), 1)}{"↓" * min(d.get("down", 0), 1)}{e("・".join(sorted(d["regs"]))[:40])}）</span>'
                     for t, d in ranked)
    return ('<details class="watch"><summary class="note">RNA-Seq で見る候補</summary>'
            + (f'<p class="note">マーカー遺伝子：{e("、".join(marks))}</p>' if marks else '<p class="note">マーカー遺伝子：この pathway にはない</p>')
            + (f'<p class="note">この pathway の転写因子が発現を動かす遺伝子（SIGNOR の転写の調節。多い順、太字はマーカー、括弧は向きと動かす因子）：{down}</p>' if down else "")
            + f'<p class="note">この pathway の遺伝子（{len(mem)}）：{e("、".join(sorted(mem)[:80]))}{" …" if len(mem) > 80 else ""}</p></details>')


def sections(P, mode="page"):
    """(html of the tables, {source:id: {name, genes, items, targets}}) — the pathways shown, with what lights them."""
    import tags as T
    import pathway_sets as PS
    import extract
    cfg = P.cfg.get("clusters") or {}
    facet = cfg.get("tag") or T.mark_facet(P)
    if not facet:
        return "", {}
    have = {r.get("source") for r in P.records.values() if r.get("kind") == "pathway-sets"}
    srcs = [s for s in PS.SOURCES if s in have]
    top = int(cfg.get("top") or 80)
    look = {v: (T.look(P, facet, v) or ("", "#5b6673")) for v, _l in T.values(P, facet)}
    label = dict(T.values(P, facet))
    lc = extract.list_classes(P)
    parts, data = [], {}
    allmem = lit.load_yaml(P.root / "pool/pathway-members.yaml", {}) or {}
    try:
        tfs = PS.transcription_targets(P, offline=True) if allmem else {}
    except LookupError:                       # the relation release is not in the cache: no downstream list
        tfs = {}
    import markers_panel as MP
    marker_of = {}
    for m in (MP.load(P).get("markers") or []):
        for g in m.get("genes") or []:
            marker_of[g.upper()] = m.get("label") or m["id"]
    for src in srcs:
        rows, groups, genes, values = analyse(P, src, facet, int(cfg.get("min_targets") or 2))
        rows.sort(key=lambda r: min(r["g"][v]["q"] for v in values))
        head = "".join(f'<th data-sort="{e(v)}" style="cursor:pointer">{e(look[v][0])} {e(label[v])}<br><span class="note">標的（割合）・q</span></th>' for v in values)
        trs = []
        for r in rows[:top]:
            key = f"{src}:{r['id']}"
            data[key] = {"name": r["name"], "targets": r["n"], "genes": sorted({g for c in r["members"] for g in genes[c]}),
                         "items": sorted({i for c in r["members"] for i in lc.get(c, []) if T.value_of(P, facet, i) in values})}   # the drugs the screen tested
            go = (f'<button type="button" class="pwgo" data-pw="{e(key)}">地図で光らせる</button>' if mode == "appendix"
                  else f'<a class="note" href="appendix-a.html#pw={e(key)}">地図で見る</a>')
            cells = "".join(f'<td data-q="{r["g"][v]["q"]:.6f}" data-share="{r["g"][v]["share"]:.6f}">{r["g"][v]["n"]}'
                            f' <span class="note">（{100 * r["g"][v]["share"]:.0f}%）q={r["g"][v]["q"]:.2g}</span></td>' for v in values)
            chips = "".join(f'<span class="tc">{e(c)}' + "".join(f'<b style="color:{look[v][1]}">{e(look[v][0]) or e(v)}</b>' for v in values if v in groups[c])
                            + '</span>' for c in r["members"])
            watch = _watch(allmem.get(key), tfs, marker_of)
            trs.append(f'<tr><td>{e(r["name"])}<br><span class="note">{e(r["id"])}</span> {go}{watch}</td><td>{r["n"]}</td>{cells}<td class="tcs">{chips}</td></tr>')
        n_t = {v: sum(1 for c in groups if v in groups[c]) for v in values}
        parts.append(f'<details class="sec" open id="cl-{e(src)}"><summary>{e(src)}（pathway {len(rows)} 個のうち上位 {min(top, len(rows))}）</summary>'
                     f'<p class="note">試した標的：' + "、".join(f"{e(label[v])} {n_t[v]}" for v in values) + '（1 つの標的が複数の群に入ることがある）。'
                     '列の見出しを押すと、その群の q の小さい順に並ぶ。</p>'
                     f'<div class="scroll" style="overflow-x:auto"><table class="clt"><thead><tr><th>pathway</th><th>標的</th>{head}<th>標的（群の印）</th></tr></thead>'
                     f'<tbody>{"".join(trs)}</tbody></table></div></details>')
    css = ("<style>.clt td,.clt th{font-size:13px;vertical-align:top}.tcs .tc{display:inline-block;border:1px solid #d9dee4;border-radius:4px;"
           "padding:0 4px;margin:1px 2px;font-size:12px}.tc b{margin-left:2px}</style>")
    intro = ('<p class="note">あなたの表の群（' + e(str((T.facets(P).get(facet) or {}).get("label") or facet))
             + '）ごとに、薬の標的（表の Target）が、どの pathway に集まるか。数える単位は標的で、薬ではない。1 つの標的に違う群の薬が当たれば、'
             '両方の印が付く。割合は、その群の標的の数で割ったもの。q は、群ごと・元ごとの多重比較の補正（Benjamini–Hochberg）をした、'
             '偶然より多く集まっているかの片側の検定。標的の数が少ないので、q は見る順番の目安で、数と標的の顔ぶれが本体。'
             'pathway の所属は Reactome（CC0）、WikiPathways（CC0）、Gene Ontology の生物学的過程（CC BY 4.0）、SIGNOR（CC BY-SA 4.0）による。</p>')
    return (css + intro + "".join(parts)) if parts else "", data


def body(P):
    html, _data = sections(P, "page")
    return ('<h2>経路の塊</h2>' + html + SORT_JS) if html else ""
