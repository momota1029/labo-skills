# -*- coding: utf-8 -*-
"""Where each map sits on the overview map, and the overview built as a map of the other maps.

The first map of the project (or `[maps].overview`) is the overview; every other map shows a part of it in more detail. Each other
map gets a colour; a box of the overview carries a small square of that colour when it holds a gene the other map holds, and the
boxes of the overview know which maps they belong to (`data-maps`). A legend above the overview names the colours, says how many boxes
of each map are not on the overview, and lights one map's part (the others fade); each other map has a button that does the same
from where it is.
"""
import html as H

import lit

e = H.escape
COLOURS = ["#16a34a", "#7c3aed", "#ea580c", "#0891b2", "#db2777", "#ca8a04", "#4f46e5", "#0d9488", "#be123c", "#65a30d",
           "#9333ea", "#2563eb", "#c2410c", "#0f766e"]


def overview_id(P):
    ov = (P.cfg.get("maps") or {}).get("overview")
    if ov in P.diagrams:
        return ov
    built = next((d for d, dg in P.diagrams.items() if (dg or {}).get("overview")), None)    # one built by diagram-build
    return built or next(iter(P.diagrams), None)


def colours(P):
    ov = overview_id(P)
    return {did: COLOURS[i % len(COLOURS)] for i, did in enumerate(d for d in P.diagrams if d != ov)}


def _genes(n):
    return {g.upper() for g in lit.keys_of(n)}


def node_maps(P):
    """{overview node: [other map ids holding one of its genes]} and {other map: boxes of it with genes the overview lacks}."""
    ov = overview_id(P)
    if not ov:
        return {}, {}
    ovn = P.diagrams[ov].get("nodes") or {}
    ov_genes = set().union(*[_genes(n) for n in ovn.values()]) if ovn else set()
    out, missing = {}, {}
    for did, dg in P.diagrams.items():
        if did == ov:
            continue
        gs = set()
        miss = []
        for nid, n in (dg.get("nodes") or {}).items():
            ng = _genes(n)
            gs |= ng
            if ng and not (ng & ov_genes):
                miss.append(str(n.get("label") or nid).replace("\n", " "))
        missing[did] = miss
        for nid, n in ovn.items():
            if _genes(n) & gs:
                out.setdefault(nid, []).append(did)
    return out, missing


CSS = ("<style>svg.dg .ovout{display:none}svg.dg.ovsel .ovout.ovon{display:inline}svg.dg.ovsel .ovlink:not(.ovon){opacity:.12}"
       "svg.dg.ovsel .ovreg:not(.ovon) .rg{opacity:.35}svg.dg .ovjump{cursor:pointer}svg.dg .ovjump:hover rect{fill:#eef4f9}svg.dg.ovsel .el:not(.node){opacity:.3}"
       "svg.dg.ovsel .node:not(.ovon){opacity:.25}svg.dg.ovsel .el.mk,svg.dg.ovsel .tgs{opacity:.15}"
       "svg.dg.ovsel .node.ovon .shape{stroke-width:4}.ovleg{font-size:13px;margin:4px 0}.ovleg button,.ovgo{font:inherit;font-size:12px;"
       "padding:0 .5em;margin:2px 3px;border:1px solid #d9dee4;border-radius:999px;background:#fff;cursor:pointer}"
       ".ovleg button i{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:4px;vertical-align:middle}</style>")

JS = r"""<script>
(function(){
var C=JSON.parse(document.getElementById('ovdata').textContent);
function svgs(){return [].slice.call(document.querySelectorAll('svg.dg[data-dgid="'+C.ov+'"]'));}
function clear(){svgs().forEach(function(s){s.classList.remove('ovsel');[].forEach.call(s.querySelectorAll('.ovreg.ovon,.ovlink.ovon,.ovout.ovon'),function(g){g.classList.remove('ovon');});[].forEach.call(s.querySelectorAll('.node.ovon'),function(n){n.classList.remove('ovon');n.querySelector('.shape').style.stroke='';});});
 [].forEach.call(document.querySelectorAll('.ovleg button[aria-pressed=true]'),function(b){b.setAttribute('aria-pressed','false');});}
function light(did,go){clear();svgs().forEach(function(s){s.classList.add('ovsel');
  [].forEach.call(s.querySelectorAll('.ovreg,.ovlink,.ovout'),function(g){if((' '+g.dataset.maps+' ').indexOf(' '+did+' ')>=0)g.classList.add('ovon');});
  [].forEach.call(s.querySelectorAll('.node[data-maps]'),function(n){if((' '+n.dataset.maps+' ').indexOf(' '+did+' ')>=0){n.classList.add('ovon');var sh=n.querySelector('.shape');if(sh)sh.style.stroke=C.col[did];}});});
 [].forEach.call(document.querySelectorAll('.ovleg button[data-map="'+did+'"]'),function(b){b.setAttribute('aria-pressed','true');});
 if(go){var f=document.getElementById('dg-'+C.ov);if(f){if(f.tagName==='DETAILS')f.open=true;f.scrollIntoView({behavior:'smooth'});}}}
document.addEventListener('click',function(ev){var b=ev.target.closest('.ovleg button[data-map],button.ovgo');if(!b)return;ev.preventDefault();
 if(b.dataset.map==='')return clear();if(b.getAttribute('aria-pressed')==='true')return clear();light(b.dataset.map,b.classList.contains('ovgo'));});
function open(did){var f=document.getElementById('dg-'+did);if(!f)return;if(f.tagName==='DETAILS')f.open=true;f.scrollIntoView({behavior:'smooth'});}
document.addEventListener('click',function(ev){var r=ev.target.closest&&ev.target.closest('svg.dg .ovjump[data-map]');if(!r)return;
 light(r.dataset.map,false);open(r.dataset.map);});
document.addEventListener('keydown',function(ev){if(ev.key!=='Enter')return;var r=ev.target.closest&&ev.target.closest('svg.dg .ovjump[data-map]');if(r)open(r.dataset.map);});
window.ovLight=light;
})();
</script>"""


PAINT_JS = r"""<script>
(function(){
var T=JSON.parse(document.getElementById('tgpaint').textContent);
function rgba(h,a){h=h.replace('#','');if(h.length===3)h=h.split('').map(function(c){return c+c;}).join('');
 return 'rgba('+parseInt(h.substr(0,2),16)+','+parseInt(h.substr(2,2),16)+','+parseInt(h.substr(4,2),16)+','+a.toFixed(2)+')';}
function paint(S,col,label){var nOv=0,nAll=0;
 [].forEach.call(document.querySelectorAll('svg.dg'),function(svg){var reg={};
  [].forEach.call(svg.querySelectorAll('.node'),function(n){if(n.closest('.marks-dyn'))return;var sh=n.querySelector('.shape');
   if(!S){n.style.opacity='';if(sh){sh.style.fill='';sh.style.stroke='';sh.style.strokeWidth='';}return;}
   var its=(n.dataset.items||'').split(' ').filter(Boolean),k=its.filter(function(i){return S[i];}).length,r=n.dataset.reg;
   if(r){reg[r]=reg[r]||[0,0];if(its.length)reg[r][1]++;if(k)reg[r][0]++;}
   if(k){var a=k/its.length;if(sh){sh.style.fill=rgba(col,.1+.65*a);sh.style.stroke=col;sh.style.strokeWidth=(1.5+2.5*a).toFixed(1);}n.style.opacity='1';
    nAll++;if(svg.dataset.dgid===T.ov)nOv++;}
   else{if(sh){sh.style.fill='';sh.style.stroke='';sh.style.strokeWidth='';}n.style.opacity=n.dataset.keys?'.28':'';}});
  [].forEach.call(svg.querySelectorAll('.ovreg[data-rid]'),function(g){var t=g.querySelector('.rgsel');if(!t)return;var c=reg[g.dataset.rid];
   t.textContent=S&&c?'　'+label.split('（')[0]+' の薬がある箱 '+c[0]+' / '+c[1]:'';t.style.fill=col||'';t.style.fontWeight='700';});});
 [].forEach.call(document.querySelectorAll('.tgnow'),function(p){p.hidden=!S;if(!S)return;
  p.innerHTML='いま：<b style="color:'+col+'">'+label+'</b> の薬が効く箱を、その色で塗った。色が濃いほど、その箱に効く薬のうち '+label+
   ' の割合が高い（薄い灰色の箱には、その薬がない）。全体図で '+nOv+' 箱。区画の題の横に、その区画で当てはまる箱の数。';});}
window.dgPaint=paint;
function byTag(){var r=document.querySelector('.dgroot');var v=r&&r.dataset.tag;if(!v||!T.values[v])return paint(null);
 var S={};T.values[v].items.forEach(function(i){S[i]=1;});paint(S,T.values[v].colour,T.values[v].glyph+' '+T.values[v].label);}
function byPicker(){var S={},n=0;[].forEach.call(document.querySelectorAll('#apk .apk-i'),function(c){if(c.checked){S[c.value]=1;n++;}});
 if(!n)return paint(null);var tg=[].filter.call(document.querySelectorAll('#apk .apk-tag'),function(c){return c.checked;});
 var v=tg.length===1&&T.values[tg[0].dataset.value]?T.values[tg[0].dataset.value]:null;
 paint(S,v?v.colour:'#d97706',v?v.glyph+' '+v.label:'チェックした薬');}
document.addEventListener('click',function(ev){if(ev.target.closest&&ev.target.closest('button.tgb'))setTimeout(byTag,0);
 if(ev.target.closest&&ev.target.closest('#apk-all'))setTimeout(byPicker,0);});
document.addEventListener('change',function(ev){if(ev.target.closest&&ev.target.closest('#apk'))setTimeout(byPicker,0);});
})();
</script>"""


def paint_data(P):
    """{ov, values: {value: {label, glyph, colour, items}}} of the tag the marks show, for PAINT_JS; None without one."""
    import tags as T
    f = T.mark_facet(P)
    if not f:
        return None
    ids = [i["id"] for i in P.items or [] if isinstance(i, dict)]
    vals = {}
    for v, lab in T.values(P, f):
        lk = T.look(P, f, v)
        if v == T.UNTAGGED or not lk:
            continue
        vals[v] = {"label": lab, "glyph": lk[0], "colour": lk[1] or "#d97706", "items": [i for i in ids if T.value_of(P, f, i) == v]}
    return {"ov": overview_id(P), "values": vals}


def legend(P):
    """The legend above the overview, the page data and the script; '' when there is no other map."""
    ov = overview_id(P)
    col = colours(P)
    if not ov or not col:
        return ""
    _nm, missing = node_maps(P)
    import json
    btns = "".join(f'<button type="button" data-map="{e(did)}" aria-pressed="false" title="全体図にない箱：{e("、".join(missing.get(did, [])[:20]))}">'
                   f'<i style="background:{c}"></i>{e(P.diagrams[did].get("title") or did)}'
                   + (f'<span class="note">（全体図にない箱 {len(missing[did])}）</span>' if missing.get(did) else "") + '</button>'
                   for did, c in col.items())
    built = (P.diagrams.get(ov) or {}).get("regions")
    head = ("全体図は、働きのまとまりで区画に分けてある。箱の左上の小さな色は、その箱が載っている、区画の外の地図。"
            "下のボタンで、その地図に載る箱が光る。区画の題の下の「▸ 地図の名前」を押すと、その詳しい地図が開く。" if built else
            "全体図の中で、ほかの地図に当たる箱：箱の左上の小さな色が、その地図。押すと、その部分だけが光る。")
    pd = paint_data(P)
    paint = ('<p class="tgnow note" hidden></p>'
             f'<script type="application/json" id="tgpaint">{json.dumps(pd, ensure_ascii=False)}</script>' + PAINT_JS) if pd else ""
    return (CSS + f'<div class="ovleg">{head}{btns}'
            '<button type="button" data-map="">解除</button></div>' + paint +
            f'<script type="application/json" id="ovdata">{json.dumps({"ov": ov, "col": col}, ensure_ascii=False)}</script>' + JS)


def button(P, did):
    """The button on another map: its place on the overview."""
    ov = overview_id(P)
    if not ov or did == ov:
        return ""
    return f' <button type="button" class="ovgo" data-map="{e(did)}" style="border-color:{colours(P).get(did)}">全体図での場所を見る</button>'


# ---- the overview built from the maps it holds (a map of maps) ----------------------------------------------------------------

def _label(n, nid, limit=18):
    s = str(n.get("label") or nid).split("\n")[0].strip()
    return s if len(s) <= limit else s[:limit - 1] + "…"


def _region_title(dg, did, limit=22):
    t = str(dg.get("title") or did)
    for cut in ("（", "(", "：", ":"):
        if cut in t and t.index(cut) > 3:
            t = t[:t.index(cut)]
    return t.strip()[:limit]


def source_maps(P):
    """The maps an overview is made of: those on the pages and those kept only as its sources (`source_only`), not the maps of
    the regions an overview makes (`region_of`)."""
    out = dict(getattr(P, "source_diagrams", {}) or {})
    out.update({k: v for k, v in P.diagrams.items() if not (v or {}).get("region_of")})
    return out


THEME_COLOURS = ["#2563eb", "#7c3aed", "#0d9488", "#db2777", "#ca8a04", "#65a30d", "#ea580c", "#4f46e5"]


def build(P, did, spec):
    """An overview made of the other maps. Regions are the `themes` of the declaration (a theme takes the boxes of its `maps`, and
    single boxes of other maps by `take: [map/node]`); without themes each map in `parts` is a region. Every box of a map that holds
    genes is put once; within a region the boxes of one kind are one box (a box whose genes lie inside another's joins it — PRMT1
    into PRMT — or the boxes a `families` entry names), labelled by the widest one and its short note, the members listed in its
    description. The classes of the list that no map shows go in a region of their own. The lines are box to box with their
    type (promotes, inhibits): the lines of the maps first (a statement, then a pathway, then records), then the relation records
    between boxes, at most `max_lines`; the outcomes at the foot take the map lines that end in an outcome whose label, names or
    phenotypes hold one of their words. No drug marks (`marks: counts`): under a box the counts of the drugs acting on it by the
    user's tag. Returns (map, regions, boxes, lines)."""
    import math
    import re
    import diagram_fill as DF
    import diagram_layout as DL
    M = source_maps(P)
    parts = [p for p in (spec.get("parts") or [d for d in M if d != did and not (M[d] or {}).get("overview")]) if p in M and p != did]
    themes = [dict(t) for t in spec.get("themes") or []] or [{"id": p, "label": _region_title(M[p], p), "maps": [p]} for p in parts]
    for i, t in enumerate(themes):
        t.setdefault("colour", THEME_COLOURS[i % len(THEME_COLOURS)])
        t["maps"] = [m for m in t.get("maps") or [] if m in M]
    taken = {}
    for t in themes:
        for x in t.get("take") or []:
            taken[str(x)] = t["id"]
    theme_of_map = {}
    for t in themes:
        for m in t["maps"]:
            theme_of_map.setdefault(m, t["id"])
    order = [m for t in themes for m in t["maps"]] + [p for p in parts if not any(p in t["maps"] for t in themes)]
    # 1. the boxes: one for each set of genes, in the theme of the first map that has it (or the theme that takes it)
    raw, where = {}, {}                                          # key -> {theme, nodes: [(map, node, n)]}; (map, node) -> key
    for pid in order:
        for nid, n in ((M[pid] or {}).get("nodes") or {}).items():
            gs = frozenset(g.upper() for g in lit.keys_of(n))
            if not gs or n.get("kind") == "readout":
                continue
            th = taken.get(f"{pid}/{nid}") or theme_of_map.get(pid) or "rest"
            if gs not in raw:
                raw[gs] = {"theme": th, "nodes": []}
            elif taken.get(f"{pid}/{nid}"):
                raw[gs]["theme"] = th
            raw[gs]["nodes"].append((pid, nid, n))
            where[(pid, nid)] = gs
    try:                                                         # the classes of the list no map shows
        import genes as G
        import extract
        lc = extract.list_classes(P)
        on = set().union(*raw) if raw else set()
        for cls, (gs, _how) in G.class_genes(P).items():
            gs = frozenset(g.upper() for g in gs)
            if gs and cls in lc and not (gs & on) and gs not in raw:
                raw[gs] = {"theme": "rest", "nodes": [("", cls, {"label": cls})]}
    except Exception:                                            # a project without the gene layer: the maps alone
        pass
    # 2. one box of a kind. First the declared `families` ({label, note, theme, members: [map/node or box label]}): their boxes are
    #    one box in their theme; then, within a theme, a set inside another (not one so wide it would swallow a family) joins it.
    keys = sorted(raw, key=lambda k: (-len(k), sorted(k)))
    parent = {}
    def refs(k):
        return {f"{p_}/{i_}".lower() for p_, i_, _n in raw[k]["nodes"]} | {
            str(n_.get("label") or i_).split("\n")[0].strip().lower() for _p, i_, n_ in raw[k]["nodes"]}
    for fam in spec.get("families") or []:
        ks = []
        for m in fam.get("members") or []:
            ks += [k for k in raw if str(m).strip().lower() in refs(k) and k not in ks]
        if not ks:
            continue
        head = ks[0]
        for k in ks:
            if fam.get("theme"):
                raw[k]["theme"] = fam["theme"]
            if k != head:
                parent[k] = head
        raw[head]["family"] = fam
        raw[head]["family_order"] = ks
    wide = int(spec.get("family_max_genes") or 12)
    for k in keys:
        if k in parent or raw[k].get("family"):
            continue
        for h in keys:
            if h == k or raw[h]["theme"] != raw[k]["theme"] or len(h) > wide:
                continue
            if k < h:                                            # the widest set that holds it
                parent[k] = h
                break
    def root(k):
        seen = set()
        while k in parent and k not in seen:
            seen.add(k); k = parent[k]
        return k
    boxes = {}
    for k in keys:
        r = root(k)
        boxes.setdefault(r, []).append(k)
    nodes, box_of, members, kinds = {}, {}, {}, {}
    for r, ks in boxes.items():
        head = raw[r]["nodes"][0]
        pid, nid, n = head
        fam = raw[r].get("family") or {}
        fo = raw[r].get("family_order") or []
        ks = sorted(ks, key=lambda k: fo.index(k) if k in fo else len(fo))     # a declared kind: its members in the order declared
        names = []
        for k in ks:
            for _p, nid2, n2 in raw[k]["nodes"]:
                lb = str(n2.get("label") or nid2).replace("\n", " ")
                if lb not in names:
                    names.append(lb)
        gs = sorted(set().union(*ks))
        bid = slug_id(f"{raw[r]['theme']}-{nid}")
        while bid in nodes:
            bid += "x"
        label = fam.get("label") or _label(n, nid)
        if len(names) > 1 and not fam.get("label"):
            label = _label({"label": label + f"（{len(names)}）"}, nid, 20)
        if fam:                                                  # a declared kind: its name on the box, its members under it
            short_names = [re.sub(r"[（(].*", "", x).strip() for x in names]
            sub = "・".join(dict.fromkeys(short_names))
            nodes_sub_note = fam.get("note") or ""
        else:
            nodes_sub_note = ""
        sub = sub if fam else fam.get("note") or next((str(n2.get("sub")) for k in ks for _p, _i, n2 in raw[k]["nodes"] if n2.get("sub")), "")
        if not sub:
            sub = DL.official_name(P, gs)
        lim = 24 if fam else 18
        nodes[bid] = {"label": label, "genes": gs, "region": raw[r]["theme"], "sub": sub if len(sub) <= lim else sub[:lim - 1] + "…",
                      "desc": "　".join(x for x in [nodes_sub_note, "まとめた箱：" + "、".join(names) if len(names) > 1 else names[0],
                                                   "" if fam else sub] if x)}
        for k in ks:
            box_of[k] = bid
        members[bid] = ks
        kinds[bid] = fam
    # 3. the lines, box to box with their type: those of the maps, then the relation records
    rank = {"supported": 0, "conflict": 0, "inferred": 1, "unverified": 3}
    cand = {}
    out_words = [(o["id"], [str(w).lower() for w in (o.get("match") or [o["label"]])]) for o in spec.get("outcomes") or []]
    def outcome_of(n):
        txt = " ".join([str(n.get("label") or "")] + [str(x) for x in (n.get("names") or []) + (n.get("phenotypes") or [])]).lower()
        return next((oid for oid, ws in out_words if any(w in txt for w in ws)), None)
    for pid in order:
        dg = M[pid] or {}
        pn = dg.get("nodes") or {}
        for ed in dg.get("edges") or []:
            a = box_of.get(where.get((pid, ed.get("from"))))
            tn = pn.get(ed.get("to")) or {}
            b = box_of.get(where.get((pid, ed.get("to")))) or (outcome_of(tn) if tn.get("kind") == "readout" else None)
            if not a or not b or a == b:
                continue
            st = lit.element_state(P, ed)
            score = (rank.get(st, 2), 0 if ed.get("claim") else 1 if (ed.get("within") or ed.get("pathway")) else 2)
            el = {k: ed[k] for k in ("type", "claim", "within", "pathway", "basis", "status", "desc") if ed.get(k)}
            key = (a, b)
            if key not in cand or score < cand[key][0]:
                cand[key] = (score, dict(el, id=f"o-{pid}-{ed.get('id')}", **{"from": a, "to": b}, via_map=pid))
    draft = {"nodes": {k: dict(v, xy=[0, 0]) for k, v in nodes.items()}, "edges": []}
    add, _ext, _total = DF.plan(P, did, 10 ** 6, 0.0, 6, dg=draft)
    inner_db, cap_inner = 0, int(spec.get("max_inner_relation_lines") or max(4, int(spec.get("max_lines") or 60) // 5))
    for i in add:                                                # most relations first (diagram_fill.plan's order)
        key = (i["from"], i["to"])
        if key in cand or (i["to"], i["from"]) in cand:          # one line a pair: the other direction is in the panel
            continue
        if nodes[i["from"]]["region"] == nodes[i["to"]]["region"]:
            if inner_db >= cap_inner:                            # inside a region a few: the region's own map has them all
                continue
            inner_db += 1
        el = {"id": i["id"], "from": i["from"], "to": i["to"], "type": i["type"], "basis": i["basis"]}
        if i["mixed"]:
            el["label"] = "向きは条件による"
        elif i.get("label"):
            el["label"] = i["label"]
        cross = nodes[i["from"]]["region"] != nodes[i["to"]]["region"]
        cand[key] = ((2, 3 if cross else 4, -i["n"], -i["score"]), el)
    chosen = sorted(cand.values(), key=lambda x: x[0])[:int(spec.get("max_lines") or 60)]
    edges = [el for _s, el in chosen]
    # 4. layout: regions packed in shelves; in a region the boxes in rows by the depth of the lines inside it (a flow reads
    #    downwards), each row ordered by the boxes that point at it, a long row wrapped
    regions = []
    for t in themes + [{"id": "rest", "label": "そのほか（どの区画にもない標的）", "maps": [], "colour": "#8a96a3"}]:
        mine = [b for b, n in nodes.items() if n["region"] == t["id"]]
        if mine:
            regions.append({"id": t["id"], "label": t["label"], "maps": t["maps"], "colour": t["colour"], "boxes": mine,
                            "map": t["maps"][0] if len(t["maps"]) == 1 else "", "note": t.get("note") or ""})
    # where each kind and region sits, from Reactome (map_ground): onto the boxes, the regions and their frames
    import map_ground as MG
    off = MG.ground(P, nodes, regions, members)
    for b, fam in kinds.items():                         # a kind placed on purpose where the source does not put it: the reason shows
        if fam.get("placed"):
            nodes[b]["desc"] = "　".join(x for x in [nodes[b].get("desc"), "置き場所：" + str(fam["placed"])] if x)
    if off:
        off = [o for o in off if not (kinds.get(o[0]) or {}).get("placed")]
    if off is not None:
        for b, n in nodes.items():
            if n.get("region") and (n.get("reactome") or n.get("unplaced")):
                n["desc"] = "　".join(x for x in [n.get("desc"), MG.basis_text(n.get("reactome"), n.get("unplaced", []))] if x)
        for r in regions:
            if r.get("reactome"):
                r["note"] = (r.get("note") or "") + f"〔Reactome：{'・'.join(x['name'] for x in r['reactome'])}〕"
    bottom = pack(nodes, regions, edges, int(spec.get("width") or 1700),
                  foot={b for b, fam in kinds.items() if fam.get("foot")}) + 30
    # 5. a map for each region (`region_maps`, on by default with themes): the boxes of the region opened into their targets, a
    #    frame for each kind, the drugs on them; the maps the overview was made of then stay as sources (`source_only`) when
    #    they were built from the declaration, or sit under the region as its topic maps when written by a person
    P._region_maps = {}
    if spec.get("region_maps", bool(spec.get("themes"))):
        for i, r in enumerate(regions, 1):
            rid = next((t.get("map_id") for t in themes if t["id"] == r["id"] and t.get("map_id")), None) or f"{did}-{i}-{r['id']}"
            topics = [m for m in r["maps"] if m in P.diagrams and not (M.get(m) or {}).get("generated")]
            r_ = dict(r, boxes=[b for row in r["rows"] for b in row])        # the frames in the order of the region on the overview
            P._region_maps[rid] = region_map(P, did, spec, r_, rid, topics, nodes, members, raw, order, M, outcome_of, kinds)
            r["maps"], r["map"], r["jump"] = [rid] + topics, rid, [rid]
            for b in r["boxes"]:
                nodes[b]["detail"] = rid
    outs = spec.get("outcomes") or []
    for i, o in enumerate(outs):
        nodes[o["id"]] = {"label": o["label"], "kind": "readout", "shape": "outcome", "xy": [140 + i * 230, bottom]}
    width = max([r["xy"][0] + r["size"][0] for r in regions] + [600]) + 20
    height = bottom + 60 if outs else bottom
    nbox = sum(len(r["boxes"]) for r in regions)
    intro = (spec.get("intro") or "") + (
        f" 区画は働きのまとまり（{len(regions)} 区画）、箱は同じ種類の標的をまとめたもの（{nbox} 個。まとめた中身は箱を押すと出る）。"
        f"線は促進（→）と抑制（⊣）で、骨になるものだけ {len(edges)} 本（論文、経路、データベースの関係の順）。細かい線と薬は、区画の題の下の「▸」から、その区画の詳しい地図で見る。"
        "箱の下の数は、その箱に効く薬のスクリーンの結果。")
    dg = {"title": spec.get("title") or did, "intro": intro, "overview": True, "generated": True, "marks": "counts",
          "size": [width, height], "auto_interventions": True, "edge_labels": False,
          "regions": [{k: r[k] for k in ("id", "map", "maps", "jump", "label", "note", "note_lines", "reactome", "colour", "xy", "size") if r.get(k) or k in ("maps", "map")} for r in regions],
          **({"placement_off": [{"box": b, "region": rg, "top": t} for b, rg, t in off]} if off else {}),
          "nodes": nodes, "edges": edges}
    return dg, len(regions), nbox, len(edges)


def wrap(text, width, size=11.5):
    """Lines of `text` no wider than `width` at the font size (a wide character breaks anywhere, a word of Latin letters is kept)."""
    import re
    import diagram_svg as S
    out, cur = [], ""
    for tok in re.findall(r"[A-Za-z0-9.\-–/+]+|\s|.", str(text)):
        if cur and S.tw(cur + tok) * size / 12.5 > width:
            out.append(cur.rstrip()); cur = tok.lstrip()
        else:
            cur += tok
    return out + ([cur.rstrip()] if cur.strip() else [])


def pack(nodes, regions, edges, TW, HEAD=54, PAD=14, GAP=60, CH=78, first=28, min_cw=0, max_cols=0, foot=()):
    """Place the boxes of each region (`boxes`) in rows and the regions in shelves of width TW; sets nodes[..]["xy"] and each
    region's xy, size. In a region the rows follow the depth of the lines of a statement or a pathway inside it (relation records
    often run both ways), a source of many lines first, a long row wrapped, a short one centred. Returns the bottom."""
    import diagram_layout as DL
    import diagram_svg as S
    shelves = []
    for r in regions:
        bx = set(r["boxes"])
        sure = [e for e in edges if e["from"] in bx and e["to"] in bx and (e.get("claim") or e.get("within") or e.get("pathway"))]
        deep = DL.layers(r["boxes"], sure)
        cw = max([S.node_box(nodes[b], b)[1] for b in r["boxes"]] + [min_cw]) + 22
        cols = max(1, min(len(r["boxes"]), int(r.get("cols") or max(2, int((TW - GAP) / 2 - 2 * PAD) // int(cw)))))
        if max_cols:
            cols = min(cols, max_cols)
        preds = {}
        for e in sure:
            preds.setdefault(e["to"], []).append(e["from"])
        outdeg = {b: sum(1 for e in sure if e["from"] == b) for b in r["boxes"]}
        order_ = sorted(r["boxes"], key=lambda b: (deep[b], -outdeg[b], -len(preds.get(b, [])), nodes[b]["label"]))
        low = [b for b in order_ if b in foot]                 # a kind declared `foot: true`: a row of its own at the foot of the region
        order_ = [b for b in order_ if b not in foot]
        rows = [order_[i:i + cols] for i in range(0, len(order_), cols)] + [low[i:i + cols] for i in range(0, len(low), cols)]
        r["rows"], r["cw"] = rows, cw
        wid = max(len(x) for x in rows) * cw + 2 * PAD
        r["note_lines"] = wrap(r.get("note") or "", wid - 26)
        r["head"] = HEAD + 15 * len(r["note_lines"])
        r["size"] = [wid, r["head"] + first - 28 + len(rows) * CH + PAD]
        sh = None if r.get("foot") else next((s_ for s_ in shelves if s_["x"] + r["size"][0] <= TW and not s_.get("foot")), None)
        if sh is None:
            sh = {"x": 20, "h": 0, "rs": [], "foot": bool(r.get("foot"))}     # a frame at the foot: a shelf of its own, below the rest
            shelves.append(sh)
        r["xy"] = [sh["x"], 0]
        sh["x"] += r["size"][0] + GAP
        sh["h"] = max(sh["h"], r["size"][1])
        sh["rs"].append(r)
    y = 20
    for sh in shelves:
        for r in sh["rs"]:
            r["xy"][1] = y
            wmax = max(len(x) for x in r["rows"])
            for i, row in enumerate(r["rows"]):
                off = (wmax - len(row)) * r["cw"] / 2
                for j, b in enumerate(row):
                    nodes[b]["xy"] = [round(r["xy"][0] + PAD + off + r["cw"] * j + r["cw"] / 2, 1), y + r["head"] + CH * i + first]
        y += sh["h"] + GAP
    return y


def region_map(P, did, spec, r, rid, topics, ov_nodes, members, raw, order, M, outcome_of, kinds=None):
    """The map of one region of the overview: each box of the region opened into its targets (one box for each set of genes the
    maps hold), in a frame named by the kind; the lines between them from the maps (a statement, a pathway, then records) and then
    the relation records, at most `region_max_lines`; the outcomes the map lines end in at the foot; the drugs marked. A frame
    names the topic maps (maps written by a person) that hold one of its targets; they open from there."""
    import diagram_fill as DF
    import diagram_layout as DL
    nodes, node_of, frames = {}, {}, []
    for b in r["boxes"]:
        fam = (kinds or {}).get(b) or {}
        bas = ov_nodes[b].get("reactome") or []
        fr = {"id": "f-" + b, "label": ov_nodes[b]["label"], "colour": r["colour"], "boxes": [], "kind_of": b,
              **({"foot": True} if fam.get("foot") else {}),
              "note": (fam.get("desc") or fam.get("note") or "")                  # what the kind is, under the frame's name,
              + (f"〔Reactome：{'・'.join(x['name'] for x in bas[:2])}〕" if bas else "")   # and where the source puts it,
              + (f"〔置き場所：{fam['placed']}〕" if fam.get("placed") else "")}       # and why it sits elsewhere when it does
        for k in members[b]:
            pid, nid, n = raw[k]["nodes"][0]
            nk = slug_id(_label(n, nid, 40))
            while nk in nodes:
                nk += "x"
            sub = next((str(n2.get("sub")) for _p, _i, n2 in raw[k]["nodes"] if n2.get("sub")), "") or DL.official_name(P, sorted(k))
            names = list(dict.fromkeys(str(n2.get("label") or i2).replace("\n", " ") for _p, i2, n2 in raw[k]["nodes"]))
            nodes[nk] = {"label": _label(n, nid, 20), "genes": sorted(k), "region": fr["id"], "sub": sub if len(sub) <= 22 else sub[:21] + "…",
                         "desc": "　".join(x for x in ["種類：" + ov_nodes[b]["label"], "地図での名前：" + "、".join(names) if len(names) > 1 else "",
                                                       sub] if x)}
            node_of[k] = nk
            fr["boxes"].append(nk)
        gs = set().union(*members[b])
        fr["maps"] = fr["jump"] = [m for m in topics if gs & {g.upper() for n in ((M.get(m) or {}).get("nodes") or {}).values() for g in lit.keys_of(n)}]
        frames.append(fr)
    where = {(p_, i_): node_of[k] for k in node_of for p_, i_, _n in raw[k]["nodes"]}
    rank = {"supported": 0, "conflict": 0, "inferred": 1, "unverified": 3}
    cand, outs = {}, set()
    for pid in order:
        dg = M[pid] or {}
        pn = dg.get("nodes") or {}
        for ed in dg.get("edges") or []:
            a = where.get((pid, ed.get("from")))
            tn = pn.get(ed.get("to")) or {}
            b = where.get((pid, ed.get("to"))) or (outcome_of(tn) if tn.get("kind") == "readout" else None)
            if not a or not b or a == b:
                continue
            st = lit.element_state(P, ed)
            score = (rank.get(st, 2), 0 if ed.get("claim") else 1 if (ed.get("within") or ed.get("pathway")) else 2)
            el = {k: ed[k] for k in ("type", "claim", "within", "pathway", "basis", "status", "desc", "label") if ed.get(k)}
            if (a, b) not in cand or score < cand[(a, b)][0]:
                cand[(a, b)] = (score, dict(el, id=f"m-{pid}-{ed.get('id')}", **{"from": a, "to": b}, via_map=pid))
    draft = {"nodes": {k: dict(v, xy=[0, 0]) for k, v in nodes.items()}, "edges": []}
    add, _ext, _total = DF.plan(P, rid, 10 ** 6, 0.0, 6, dg=draft)
    for i in add:
        if (i["from"], i["to"]) in cand or (i["to"], i["from"]) in cand:
            continue
        el = {"id": i["id"], "from": i["from"], "to": i["to"], "type": i["type"], "basis": i["basis"]}
        if i["mixed"]:
            el["label"] = "向きは条件による"
        elif i.get("label"):
            el["label"] = i["label"]
        cand[(i["from"], i["to"])] = ((2, 3, -i["n"], -i["score"]), el)
    edges = [el for _s, el in sorted(cand.values(), key=lambda x: x[0])[:int(spec.get("region_max_lines") or 70)]]
    bottom = pack(nodes, frames, edges, int(spec.get("region_width") or 1800), HEAD=40, PAD=12, GAP=46, CH=150, first=104,
                  min_cw=250, max_cols=int(spec.get("frame_columns") or 3)) + 40
    used = {e["to"] for e in edges}
    oc = [o for o in spec.get("outcomes") or [] if o["id"] in used]
    for i, o in enumerate(oc):
        nodes[o["id"]] = {"label": o["label"], "kind": "readout", "shape": "outcome", "xy": [140 + i * 230, bottom]}
    width = max([f["xy"][0] + f["size"][0] for f in frames] + [600]) + 20
    tops = "、".join(str((P.diagrams.get(m) or {}).get("title") or m).split("（")[0] for m in topics)
    intro = (f"全体図の区画「{r['label']}」を、中の標的まで開いた図。枠は全体図の 1 つの箱（同じ種類の標的のまとまり）で、枠の中の箱が標的。"
             f"線は促進（→）と抑制（⊣）で {len(edges)} 本（論文、経路、データベースの関係の順）。薬の印は箱の上に 2 件まで（残りは「他 n 件」。箱を押すと全部）。"
             + (f"話題ごとに論文から作った詳しい図（{tops}）は、枠の題の下の「▸」から開く。" if topics else ""))
    return {"title": f"区画の図：{r['label']}", "intro": intro, "region_of": did, "generated": True, "size": [width, bottom + (60 if oc else 0)],
            "auto_interventions": True, "marks_max": 2, "marks_per_row": 2, "edge_labels": False,
            "regions": [{k: f[k] for k in ("id", "kind_of", "maps", "jump", "label", "note_lines", "colour", "xy", "size") if f.get(k) or k in ("maps", "jump")} for f in frames],
            "nodes": nodes, "edges": edges}


def slug_id(s):
    import re
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")[:24] or "x"
