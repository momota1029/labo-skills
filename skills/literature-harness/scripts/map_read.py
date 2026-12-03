# -*- coding: utf-8 -*-
"""通読（地図の順）: the whole survey read from top to bottom in the order of the maps — the overview, then each region, then each
kind in the region's order, its targets, the drugs on them and what the statements say — with the map of the part being read
pinned beside the text and that part lit. Everything is generated from the project (the built overview and its region maps,
the statements, the tag of the drugs and the Reactome grounding of `map_ground`); nothing is written by hand and nothing is
fetched. Where things sit rests on the source named in each section; what acts on what is said coarsely (promotes, inhibits)
and the statements carry the detail.

    build(P, out) -> [path] or []      (reader.html, the first tab of the reader; needs an overview built by diagram-build)
"""
import html as H
import json
import re

import diagram_svg
import lit

e = H.escape
FILE = "reader.html"            # the reader opens here; without an overview reader_html writes the list of readings there

CSS = """
.mr{display:grid;grid-template-columns:minmax(0,1fr) minmax(340px,1fr);gap:22px;align-items:start}
@media (max-width:980px){.mr{grid-template-columns:1fr}.mr .figs{position:static !important;max-height:none !important}}
.mr .figs{position:sticky;top:86px;max-height:calc(100vh - 100px);overflow:auto;border:1px solid var(--line);border-radius:8px;background:#fff}
.mr .figs svg.dg{width:100%;height:auto;display:none}.mr .figs svg.dg.show{display:block}
.mr .figs .cap{font-size:12.5px;color:var(--mute);margin:4px 8px}
.mr .txt{font-family:"Noto Serif JP","Hiragino Mincho ProN",serif;font-size:16.5px;line-height:1.95}
.mr section{border-bottom:1px solid var(--line);padding:6px 0 14px;scroll-margin-top:90px}
.mr section.kind{border-bottom:1px dotted var(--line);padding-left:10px}
.mr section.rd-on{background:linear-gradient(90deg,#fff7e6,transparent 60%)}
.mr h2{font-size:21px;margin:18px 0 6px}.mr h3{font-size:17px;margin:12px 0 4px}
.mr .src{font-size:12.5px;color:var(--mute)}.mr .tg{font-weight:700}
.mr table{font-size:13px;border-collapse:collapse;margin:6px 0}.mr td,.mr th{border-bottom:1px solid var(--line);padding:2px 8px 2px 0;text-align:left;vertical-align:top}
.mr .st{margin:6px 0;padding:6px 10px;border-left:3px solid #cbd5df;background:#fff}
.mr .st .chip{font-size:11.5px;border:1px solid var(--line);border-radius:9px;padding:0 6px;margin-right:6px}
.mr details summary{cursor:pointer;color:var(--mute);font-size:13px}
.mr .toc{font-size:13.5px}.mr .toc a{margin-right:10px}
svg.dg.rdsel .node:not(.rdon){opacity:.3}svg.dg.rdsel .ovreg:not(.rdon) .rg{opacity:.35}svg.dg .ovreg.rdon .rg{stroke-width:4}
"""

JS = r"""
(function(){
var figs=[].slice.call(document.querySelectorAll('.mr .figs svg.dg')),cap=document.getElementById('mrcap');
function show(sec){var m=sec.dataset.map,r=sec.dataset.rid||'';
 figs.forEach(function(s){var on=s.dataset.dgid===m;s.classList.toggle('show',on);if(!on)return;
  s.classList.toggle('rdsel',!!r);[].forEach.call(s.querySelectorAll('.rdon'),function(x){x.classList.remove('rdon');});
  if(!s.dataset.full)s.dataset.full=s.getAttribute('viewBox');var vb=s.dataset.full;
  if(r){[].forEach.call(s.querySelectorAll('.ovreg[data-rid="'+r+'"],.node[data-reg="'+r+'"]'),function(x){x.classList.add('rdon');});
   var g=s.querySelector('.ovreg[data-rid="'+r+'"] .rg');if(g&&sec.classList.contains('kind')){var b=g.getBBox(),pad=60;     // a kind: the figure comes close to its frame
    vb=[b.x-pad,b.y-pad-40,b.width+2*pad,b.height+2*pad+40].map(function(v){return v.toFixed(0);}).join(' ');}}
  s.setAttribute('viewBox',vb);});
 [].forEach.call(document.querySelectorAll('.mr section.rd-on'),function(x){x.classList.remove('rd-on');});sec.classList.add('rd-on');
 if(cap)cap.textContent=sec.dataset.cap||'';}
var secs=[].slice.call(document.querySelectorAll('.mr section[data-map]'));
if(!secs.length)return;show(secs[0]);
var cur=secs[0],tick=false;            // the section being read: the last whose top has passed a line under the header
function pick(){tick=false;var hd=document.querySelector('header'),line=(hd?hd.getBoundingClientRect().bottom:0)+60,c=secs[0];
 for(var i=0;i<secs.length;i++){if(secs[i].getBoundingClientRect().top<=line)c=secs[i];else break;}
 if(c!==cur){cur=c;show(c);}}
window.addEventListener('scroll',function(){if(!tick){tick=true;requestAnimationFrame(pick);}},{passive:true});
window.addEventListener('resize',pick);pick();
})();
"""

ARROW = {"inhibits": "⊣ 抑える", "binds": "— 結合する"}


def _line_word(el):
    t = el.get("type")
    w = ARROW.get(t) or (f"→ {el.get('label')}" if t == "other" and el.get("label") else "→ 進める")
    why = "論文の文" if el.get("claim") else "経路" if (el.get("within") or el.get("pathway")) else "データベースの関係"
    return w, why


def _drugs(P, dg):
    """{node: [item ids]} of a map's drug marks."""
    out = {}
    for el in diagram_svg.all_interventions(P, dg):
        if el.get("at") and el.get("item"):
            out.setdefault(el["at"], [])
            if el["item"] not in out[el["at"]]:
                out[el["at"]].append(el["item"])
    return out


def _tagger(P):
    import tags as T
    f = T.mark_facet(P)
    exp = (T.facets(P).get(f) or {}).get("expect", {}) if f else {}
    rank = {"down": 0, "up": 1, "none": 2}

    def counts(items):
        if not f:
            return ""
        c = {}
        for i in items:
            v = T.value_of(P, f, i)
            lk = T.look(P, f, v)
            if lk:
                c.setdefault((v, lk[0], lk[1]), 0)
                c[(v, lk[0], lk[1])] += 1
        return " ".join(f'<span class="tg" style="color:{col}">{gl}{n}</span>'
                        for (v, gl, col), n in sorted(c.items(), key=lambda kv: (rank.get(exp.get(kv[0][0]), 9), kv[0][0])))

    def mark(i):
        if not f:
            return ""
        lk = T.look(P, f, T.value_of(P, f, i))
        return f'<span class="tg" style="color:{lk[1]}">{lk[0]}</span>' if lk else ""
    return counts, mark


def _claims_by_kind(P, kinds):
    """{kind id: [claim ids]}: each statement under the first kind (in reading order) whose genes it touches most."""
    import walk_html as W
    out = {k: [] for k, _g in kinds}
    for cid in P.claims:
        try:
            ts = W.claim_facets(P, cid)["target"]
        except Exception:                               # a statement the facets cannot read: left out of the reading
            continue
        keys = {str(k).upper() for t in ts for k in (P.key_members(t) or [t])}
        best, n = None, 0
        for k, gs in kinds:
            m = len(keys & gs)
            if m > n:
                best, n = k, m
        if best:
            out[best].append(cid)
    order = {"common": 0, "conditional": 1, "conflicting": 2, "single-source": 3}
    for k in out:
        out[k].sort(key=lambda c: (order.get(lit.classify(P, P.claims[c].fm), 9), c))
    return out


def _statement(P, cid):
    c = P.claims[cid]
    recs = [r for r in (P.deps(cid) or []) if r in P.records]
    srcs = []
    for r in recs:
        s = P.records[r].get("src")
        t = (P.sources.get(s) or {}).get("title") or s
        if t and t not in srcs:
            srcs.append(t)
    return (f'<div class="st" data-comment-label="通読（地図の順）：{e(cid)}"><span class="chip">{lit.CLASS_JA[lit.classify(P, c.fm)]}</span>'
            f'{e(c.secs.get("文") or c.secs.get("Statement") or "")}'
            + (f'<details><summary>出典 {len(srcs)}・記録 {len(recs)}</summary><p class="src">{"<br>".join(e(str(x)) for x in srcs)}</p>'
               f'<p class="src"><code>{e(cid)}</code></p></details>' if recs else "") + '</div>')


def body(P):
    import overview_map as OV
    import map_ground as MG
    ov = OV.overview_id(P)
    ovd = P.diagrams.get(ov) or {}
    if not ovd.get("overview"):
        return ""
    try:
        import reader_html as R
        name = lambda i: R.item_name(P, i)                                    # noqa: E731
    except Exception:
        name = lambda i: i                                                    # noqa: E731
    counts, mark = _tagger(P)
    ovn = ovd.get("nodes") or {}
    regions = ovd.get("regions") or []
    ov_items = _drugs(P, ovd)
    # the kinds in reading order: the frames of each region map in their order, else the boxes of the region
    plan = []
    for r in regions:
        rm = P.diagrams.get(r.get("map") or "") or {}
        frames = [f for f in rm.get("regions") or [] if f.get("kind_of") in ovn] if rm.get("region_of") == ov else []
        ks = [(f["kind_of"], f["id"]) for f in frames] or [(b, b) for b, n in ovn.items() if n.get("region") == r["id"]]
        plan.append((r, rm if frames else {}, ks))
    kinds = [(k, {str(g).upper() for g in ovn[k].get("genes") or []}) for _r, _m, ks in plan for k, _f in ks]
    said = _claims_by_kind(P, kinds)
    n_targets = len({g for _k, gs in kinds for g in gs})
    all_items = sorted({i for its in ov_items.values() for i in its})
    toc = " ".join(f'<a href="#mr-{e(r["id"])}">{i}. {e(r["label"])}</a>' for i, (r, _m, _k) in enumerate(plan, 1))
    secs = [f'<section data-map="{e(ov)}" data-cap="全体図：区画は働きのまとまり、箱は標的の種類。" id="mr-top">'
            f'<h2>この通読について</h2><div class="txt"><p>{e(ovd.get("intro") or "")}</p>'
            f'<p>一覧の標的 {n_targets} 個（遺伝子）を、{len(plan)} つの区画と {len(kinds)} の種類に分けて、地図の順に読む。'
            f'区画と種類がどこに置かれるかは公開の経路データベース（Reactome）に基づき、各節にその出典を書く。'
            f'何が何に効くかは、促進と抑制だけのざっくりした線で示し、細かいことは論文の文（まとめの文）に任せる。'
            f'薬は {len(all_items)} 個が地図に載り、その内訳は {counts(all_items) or "—"}。'
            '右の図は、読んでいる節の地図で、その部分が光る。</p></div><p class="toc">' + toc + '</p></section>']
    oedges = ovd.get("edges") or []
    for i, (r, rm, ks) in enumerate(plan, 1):
        boxes = [k for k, _f in ks]
        r_items = sorted({x for b in boxes for x in ov_items.get(b, [])})
        rb = "、".join(f"「{b['name']}」（{b['n']}）" for b in r.get("reactome") or [])
        inner = [x for x in oedges if x.get("from") in boxes and x.get("to") in boxes]
        outer = [x for x in oedges if x.get("from") in boxes and x.get("to") not in boxes]
        lab = lambda b: (ovn.get(b) or {}).get("label") or b                 # noqa: E731

        def lines(xs):
            return "".join(f'<li>{e(lab(x["from"]))} {_line_word(x)[0]} {e(lab(x["to"]))}'
                           f' <span class="src">（{_line_word(x)[1]}）</span></li>' for x in xs)
        m_id = rm and r.get("map") or ov
        secs.append(
            f'<section class="region" id="mr-{e(r["id"])}" data-map="{e(m_id)}" data-cap="{i}. {e(r["label"])}：枠が種類、枠の中の箱が標的。">'
            f'<h2>{i}. {e(r["label"])}</h2><div class="txt"><p>{e(str(r.get("note") or "").split("〔")[0])}</p>'
            f'<p>この区画の種類は {len(boxes)}：' + "、".join(e(lab(b)) for b in boxes) + '。'
            f'効く薬は {len(r_items)} 個で、{counts(r_items) or "—"}。</p></div>'
            + (f'<p class="src">資料での位置（Reactome の最上位の経路と、そこに入る標的の数）：{e(rb)}</p>' if rb else "")
            + (f'<p>区画の中のつながり（骨になる線）：</p><ul>{lines(inner)}</ul>' if inner else "")
            + (f'<p>区画の外へ：</p><ul>{lines(outer)}</ul>' if outer else "") + '</section>')
        drugs = _drugs(P, rm) if rm else {}
        for k, fid in ks:
            n = ovn[k]
            targets = [(nid, t) for nid, t in (rm.get("nodes") or {}).items() if t.get("region") == fid] if rm else [(k, n)]
            rows = []
            for nid, t in targets:
                its = drugs.get(nid, []) if rm else ov_items.get(k, [])
                rows.append(f'<tr><td>{e(t.get("label"))}</td><td class="src">{e(t.get("sub") or "")}</td><td>{counts(its) or "—"}</td>'
                            f'<td class="src">{"、".join(mark(x) + e(name(x)) for x in its[:6])}{" ほか " + str(len(its) - 6) if len(its) > 6 else ""}</td></tr>')
            cs = said.get(k, [])
            gs = {str(g).upper() for g in n.get("genes") or []}
            spoken = set()
            for c in cs:
                import walk_html as W
                spoken |= {str(x).upper() for t in W.claim_facets(P, c)["target"] for x in (P.key_members(t) or [t])}
            silent = [t.get("label") for _nid, t in targets if not ({str(g).upper() for g in t.get("genes") or []} & spoken)]
            outs = [x for x in oedges if x.get("from") == k]
            topics = [m for m in (next((f for f in rm.get("regions") or [] if f["id"] == fid), {}) or {}).get("jump") or []] if rm else []
            note = str(n.get("desc") or "").split("　")[0]
            fam_desc = next((f.get("note_lines") for f in (rm.get("regions") or []) if f["id"] == fid), None) if rm else None
            secs.append(
                f'<section class="kind" id="mr-{e(fid)}" data-map="{e(m_id)}" data-rid="{e(fid if rm else "")}" data-cap="{i}. {e(r["label"])} ／ {e(n.get("label"))}">'
                f'<h3>{e(n.get("label"))}</h3><div class="txt"><p>{e("".join(fam_desc).split("〔")[0] if fam_desc else note)}</p></div>'
                + (f'<p class="src">{e(MG.basis_text(n.get("reactome"), n.get("unplaced") or []))}</p>' if n.get("reactome") or n.get("unplaced") else "")
                + "".join(f'<p class="src">置き場所：{e(x)}</p>' for x in re.findall(r"〔置き場所：(.*?)〕", "".join(fam_desc or [])))
                + '<table><tr><th>標的</th><th>正式名など</th><th>薬の内訳</th><th>薬</th></tr>' + "".join(rows) + '</table>'
                + (('<p>この種類から出る線：' + "、".join(f'{_line_word(x)[0]} {e(lab(x["to"]) if x["to"] in ovn else str((ovn.get(x["to"]) or {}).get("label") or x["to"]))}'
                                                         f'（{_line_word(x)[1]}）' for x in outs) + '</p>') if outs else "")
                + (f'<p>論文から言えること（まとめの文 {len(cs)}）：</p>' + "".join(_statement(P, c) for c in cs[:4])
                   + (f'<details><summary>ほかの文 {len(cs) - 4} 件</summary>' + "".join(_statement(P, c) for c in cs[4:]) + '</details>' if len(cs) > 4 else "")
                   if cs else '<p class="src">この種類について、まとめの文はまだない。</p>')
                + (f'<p class="src">まとめの文がまだない標的：{e("、".join(map(str, silent)))}</p>' if cs and silent else "")
                + ("".join(f'<p class="src">話題の図：<a href="diagrams.html#dg-{e(m)}">{e(str((P.diagrams.get(m) or {}).get("title") or m))}</a></p>' for m in topics))
                + '</section>')
    figs = [diagram_svg.svg(P, ov, ovd)] + [diagram_svg.svg(P, r.get("map"), rm) for r, rm, _k in plan if rm]
    import overview_map as OV2
    return (f"<style>{CSS}</style>" + OV2.legend(P)
            + '<div class="mr"><div class="secs">' + "".join(secs) + '</div>'
            + f'<div class="figs">{"".join(figs)}<p class="cap" id="mrcap"></p></div></div><script>{JS}</script>')


def build(P, out):
    import atlas_html
    import reader_html
    out.mkdir(parents=True, exist_ok=True)
    reader_html.SHOWN[:] = reader_html.tabs_of(P)
    (out / "maps-read.html").unlink(missing_ok=True)   # its earlier name
    b = body(P)
    f = out / FILE
    if not b:
        f.unlink(missing_ok=True)
        return []
    title = (P.cfg.get("project") or {}).get("title") or "literature-harness"
    b = f'<style>{reader_html.CSS}</style><div class="rdr" style="max-width:none">{reader_html.tabs("map")}</div>' + b
    f.write_text(atlas_html.page("通読（地図の順）", b, title, reader=True), encoding="utf-8")
    return [f]
