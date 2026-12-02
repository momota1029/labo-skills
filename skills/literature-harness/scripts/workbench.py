# -*- coding: utf-8 -*-
"""作業台: the groups of the list read on one page, switched without loading another page.

Loading a page per group is slow and the pages are large. Here the map is drawn once, with a layer of marks
for each group; the table of every item is written once; the cards (the heavy part) are cut into shards of a
about 300 KB each and a shard is loaded only when an item of it is read. Switching a group then changes classes
and shows rows: nothing is drawn again and nothing is loaded that is not looked at.

  groups   all the items; each value of each tag (the items the table lacks included); each excerpt
  map      the map with most marks; the chosen group's marks lit in full, the rest faded; its nodes outlined
  table    every item with what the pool holds for it; the rows of the chosen group
  reading  the cards of the chosen group's items, filled in as they near the screen
  editing  under `serve`, an excerpt gains or loses an item at a click (`/api/excerpt`); a file opened
           without the server reads only

The shards are plain scripts (`wb/shard-N.js`), so they load from a folder as well as from the server. The
static group pages stay as the complete, shareable versions: they carry what each reading does not say outright."""
import html as H
import json
from collections import Counter

import diagram_svg
import excerpt
import extract
import lit
import paper_html
import reader_html as R
import tags
import walk_html

e = R.e
SHARD = 300_000       # about this many bytes of cards to a shard (an item is never split)


def groups(P):
    """[{id, label, kind, items, base, ex, tag, cand}] in the order of the buttons: all, the tags, the excerpts.
    `items` are the marked ones (every item of a tag value until a person takes some off, kept in the excerpt
    bound to that value); `base` what the group could hold; `cand` the machine's candidates among them."""
    every = [i["id"] for i in P.items or [] if isinstance(i, dict)]
    out = [{"id": "all", "label": "全体", "kind": "all", "items": every, "base": every}]
    bound = excerpt.bound(P)
    for f, t in tags.facets(P).items():
        for v, lab in tags.values(P, f):
            base = tags.items_with(P, f, [v])
            if not base:
                continue
            ex = bound.get((f, v))
            its = [i for i in (ex or {}).get("items") or [] if P.item(i)] if ex else list(base)
            cand = [r[1] for r in excerpt.suggest(P, {f: [v]}, n=excerpt.CAND)]
            out.append({"id": f"tag:{f}:{v}", "label": lab, "kind": "tag", "facet": str(t.get("label") or f),
                        "items": its, "base": base, "ex": ex["id"] if ex else None, "tag": [f, v], "cand": cand})
    kept = {x["id"] for x in bound.values()}
    for ex in excerpt.load(P):
        if ex["id"] in kept:
            continue
        its = [i for i in ex.get("items") or [] if P.item(i)]
        base = excerpt.base_items(P, ex.get("from"))
        out.append({"id": f"ex:{ex['id']}", "label": str(ex.get("label") or ex["id"]), "kind": "excerpt", "items": its,
                    "base": base, "ex": ex["id"], "cand": [r[1] for r in excerpt.suggest(P, ex.get("from"), n=excerpt.CAND)]})
    return out


def item_claims(P, rows):
    """{item: [claim]} as the group pages read them (the item named by the statement or by its records)."""
    out = {}
    for cid, f in rows.items():
        if P.claims[cid].kind != "claim":
            continue
        for i in f.get("item") or []:
            out.setdefault(i, []).append(cid)
    return out


def shards(P, out, steps, rows, size=SHARD):
    """Write the cards of every item with statements, a few items to a shard. Returns ({item: shard},
    {map id: svg}) — the maps the cards use, written once by the page."""
    d = out / "wb"
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("shard-*.js"):
        f.unlink()
    have = item_claims(P, rows)
    order = [i["id"] for i in P.items or [] if isinstance(i, dict) and i["id"] in have]
    where, maps, packs, cur, weight = {}, {}, [], [], 0
    for i in order:
        res = extract.assemble(P, {"item": [i]}, steps, rows)
        secs_html, _mains = paper_html.sections_html(P, res["sections"], res["steps"], None)
        html = (f'<div class="wbi-h">{e(R.item_name(P, i))}　<span class="quiet">文 {len(res["chosen"])} 件</span></div>'
                + paper_html.lighten(secs_html, sink=maps))
        if cur and weight + len(html) > size:           # a shard holds about `size` bytes, never splitting an item
            packs.append(cur); cur, weight = [], 0
        cur.append((i, html)); weight += len(html)
    if cur:
        packs.append(cur)
    for k, pack in enumerate(packs):
        js = "".join(f"F[{json.dumps(i)}]={json.dumps(h, ensure_ascii=False)};" for i, h in pack)
        (d / f"shard-{k}.js").write_text("(function(F){" + js + "})(window.WBF=window.WBF||{});", encoding="utf-8")
        where.update({i: k for i, _h in pack})
    return where, maps


def table(P, gs):
    """Every item of the list, always shown; the marks of the chosen group are put on the rows by the page."""
    facs = list(tags.facets(P))
    head = "".join(f"<th>{e(str(tags.facets(P)[f].get('label') or f))}</th>" for f in facs)
    rows = []
    for it in P.items or []:
        if not isinstance(it, dict):
            continue
        i = it["id"]
        lt = excerpt.literature(P, i)
        cells = "".join(f"<td>{e(tags.label_of(P, f, tags.value_of(P, f, i)))}</td>" for f in facs)
        cls = "・".join(f"{lit.CLASS_JA.get(c, c)} {n}" for c, n in Counter(lt["classes"]).most_common())
        dirs = "・".join(P.direction_ja(d) for d in sorted(lt["dirs"], key=lambda d: walk_html.DIRECTION_ORDER.index(d) if d in walk_html.DIRECTION_ORDER else 9))
        rows.append(f'<tr data-item="{e(i)}"><td class="wbck"><input type="checkbox" aria-label="印"></td>'
                    f'<td><a href="#" class="wbpick">{e(R.item_name(P, i))}</a> <span class="wbc">候補</span></td>'
                    f'{cells}<td>{len(lt["claims"])}</td><td>{e(cls) or "—"}</td><td>{e(dirs) or "—"}</td></tr>')
    return (f'<label class="note wbonly"><input type="checkbox" id="wbonly"> 印のあるものだけ表示</label>'
            f'<div class="wbtw"><table id="wbt" style="font-size:.85em"><tr><th>印</th><th>化合物</th>{head}<th>文</th><th>分類</th><th>向き</th></tr>'
            + "".join(rows) + "</table></div>")


def overview(P, gs):
    """The map holding most of the list's marks, every mark written once and hidden; the page shows the marked."""
    best, n_best = None, 0
    for did, dg in P.diagrams.items():
        n = len({m.get("item") for m in diagram_svg.all_interventions(P, dg)})
        if n > n_best:
            best, n_best = did, n
    if not best:
        return ""
    dg = P.diagrams[best]
    return f'<figure class="wbmap"><div class="fx">{diagram_svg.svg(P, best, dg, dynamic=True)}</div></figure>'


CSS = """<style>
.wb{--muted:#76736d;--link:#1f5fa8;--rule:#e2ddd3;--line:#e2ddd3;--box:#f3f0e8;--accent:#8a5a00;--fg:#1d1d1f;--bad:#a12a2a;max-width:1240px}
.wb .grp{display:flex;flex-wrap:wrap;gap:6px;margin:.6em 0}
.wb .grp button{font:inherit;font-size:.9em;padding:.35em .9em;border:1px solid var(--rule);border-radius:999px;background:#fff;cursor:pointer}
.wb .grp button[aria-pressed=true]{background:#d97706;border-color:#d97706;color:#fff}
.wb .grp .sep{width:1px;background:var(--rule);margin:0 4px}
.wb .wbmap .fx{border:1px solid var(--rule);border-radius:8px;background:#fff;padding:4px}
.wb svg.dg{width:100%;height:auto;overflow:visible}
.wb .wbmap svg.dg .marks-dyn .mk,.wb .wbmap svg.dg .marks-dyn .more{display:none}
.wb .wbmap svg.dg .marks-dyn .on{display:inline}
.wb .wbmap svg.dg .marks-dyn .mk rect{fill:#fff1d6;stroke:#d97706;stroke-width:3}
.wb .wbmap svg.dg .marks-dyn .mk text{font-weight:700;fill:#1d1d1f}
.wb .wbmap svg.dg .marks-dyn .more rect{fill:#f3f5f7;stroke:#8a96a3}.wb .wbmap svg.dg .marks-dyn .more text{fill:#5b6673}
.wb .wbmap svg.dg .el.mk{cursor:pointer}
.wb.sel .wbmap svg.dg .marks-all{opacity:.14}.wb.sel .wbmap svg.dg .el:not(.mk){opacity:.5}.wb.sel .wbmap svg.dg .node{opacity:.5}.wb.sel .wbmap svg.dg .node.in{opacity:1}
.wb .wbmap svg.dg .node.in .shape{stroke:#d97706;stroke-width:2.5}
.wb .wbtw{overflow:auto;max-height:22em;border:1px solid var(--rule);border-radius:6px;margin:.4em 0}.wb #wbt th{position:sticky;top:0;background:#fff}
.wb #wbt tr.off{display:none}.wb #wbt a{text-decoration:none}.wb #wbt tr.cur td{background:#fff1d6}
.wb #wbt tr.mk td{background:#fff7e6}.wb #wbt tr.mk.cur td{background:#fff1d6}
.wb #wbt .wbck{text-align:center;width:2.4em}.wb:not(.sel) #wbt .wbck input{visibility:hidden}.wb #wbt .wbck input{cursor:pointer}
.wb .wbc{display:none;font-size:.75em;color:#8a5a00;border:1px solid #d9b46a;border-radius:3px;padding:0 .3em}.wb #wbt tr.cand .wbc{display:inline}
.wb .wbi{margin:2.2em 0;padding-top:.6em;border-top:2px solid var(--rule);min-height:4em}
.wb .wbi-h{font-weight:700;font-size:1.1em;margin-bottom:.4em}
.wb .note,.wb .quiet{color:var(--muted);font-size:.9em}
.wb #wbsave{color:var(--bad)}
</style>"""

JS = r"""<script>
(function(){
var D=JSON.parse(document.getElementById('wbdata').textContent), root=document.getElementById('wb');
var G={};D.groups.forEach(function(g){g.set={};g.items.forEach(function(i){g.set[i]=1;});g.candset={};(g.cand||[]).forEach(function(i){g.candset[i]=1;});G[g.id]=g;});
var cur='all', loaded={}, pane=document.getElementById('wbpane'), cap=document.getElementById('wbcap'), sv=document.getElementById('wbsave');
var online=location.protocol.indexOf('http')===0&&D.edit;
var rows=[].slice.call(document.querySelectorAll('#wbt tr[data-item]')), byItem={};rows.forEach(function(r){byItem[r.dataset.item]=r;});
function shard(k,cb){var key='s'+k;if(loaded[key]===true)return cb();if(loaded[key])return loaded[key].push(cb);
 loaded[key]=[cb];var s=document.createElement('script');s.src='wb/shard-'+k+'.js';
 s.onload=function(){var q=loaded[key];loaded[key]=true;q.forEach(function(f){f();});};document.head.appendChild(s);}
var io='IntersectionObserver' in window?new IntersectionObserver(function(es){es.forEach(function(x){if(x.isIntersecting){io.unobserve(x.target);fill(x.target);}});},{rootMargin:'1200px 0px'}):null;
function fill(el){var i=el.dataset.item;shard(D.where[i],function(){el.innerHTML=window.WBF[i]||'';el.dataset.done=1;window.dgLazy(el);});}
function render(){pane.textContent='';var g=G[cur],n=0;
 D.order.forEach(function(i){if(!g.set[i]||D.where[i]===undefined)return;n++;var d=document.createElement('div');d.className='wbi';d.dataset.item=i;
  d.innerHTML='<div class="wbi-h">'+(D.names[i]||i)+'</div><p class="quiet">読み込み中…</p>';pane.appendChild(d);if(io)io.observe(d);else fill(d);});
 if(!n)pane.innerHTML='<p class="quiet">印のある化合物に、文のあるものがまだない。</p>';}
function clip(ax,ay,bx,by,hw,hh){var dx=bx-ax,dy=by-ay;if(!dx&&!dy)return [ax,ay];var t=Math.min(dx?hw/Math.abs(dx):1e9,dy?hh/Math.abs(dy):1e9);return [ax+dx*t,ay+dy*t];}
function place(set){var svg=document.querySelector('.wbmap svg.dg');if(!svg)return;var dyn=svg.querySelector('.marks-dyn');if(!dyn)return;var per=+dyn.dataset.per||3;
 [].forEach.call(svg.querySelectorAll('.node.in'),function(n){n.classList.remove('in');});
 [].forEach.call(dyn.querySelectorAll('.stk'),function(s){
  var ms=[].slice.call(s.querySelectorAll('.mk')),more=s.querySelector('.more');
  ms.forEach(function(m){m.classList.remove('on');});more.classList.remove('on');
  var on=ms.filter(function(m){return set[m.dataset.item];});if(!on.length)return;
  var els=on.slice(0,14),hid=on.length-els.length;
  if(hid>0){more.querySelector('text').textContent='他 '+hid+' 件';els.push(more);}
  var x=+s.dataset.x,y=+s.dataset.y,hw=+s.dataset.hw,hh=+s.dataset.hh,side=s.dataset.side;
  var step=Math.max.apply(null,els.map(function(m){return +m.dataset.w;}))+10, rowsN=Math.floor((els.length-1)/per);
  els.forEach(function(m,i){var row=Math.floor(i/per),col=i%per,nr=Math.min(per,els.length-row*per),cx,cy;
   if(side==='top'){cx=x+(col-(nr-1)/2)*step;cy=y-hh-30-26*row;}
   else if(side==='bottom'){cx=x+(col-(nr-1)/2)*step;cy=y+hh+30+26*row;}
   else if(side==='left'){cx=x-hw-80-step*col;cy=y+(row-rowsN/2)*26;}
   else{cx=x+hw+80+step*col;cy=y+(row-rowsN/2)*26;}
   m.querySelector('.bx').setAttribute('transform','translate('+cx.toFixed(1)+' '+cy.toFixed(1)+')');
   var ln=m.querySelector('line');if(ln){var a=clip(cx,cy,x,y,(+m.dataset.w)/2,11),b=clip(x,y,cx,cy,hw+6,hh+6);
    ln.setAttribute('x1',a[0].toFixed(1));ln.setAttribute('y1',a[1].toFixed(1));ln.setAttribute('x2',b[0].toFixed(1));ln.setAttribute('y2',b[1].toFixed(1));}
   m.classList.add('on');});
  var node=svg.querySelector('.node[data-el="'+s.dataset.at+'"]');if(node)node.classList.add('in');});}
function paint(){var g=G[cur],all=cur==='all',only=document.getElementById('wbonly').checked,n=0,withc=0,c=0;
 root.classList.toggle('sel',!all);
 rows.forEach(function(r){var i=r.dataset.item,m=!all&&!!g.set[i];r.classList.toggle('mk',m);r.classList.toggle('cand',!all&&!!g.candset[i]);
  r.classList.toggle('off',only&&!all&&!m);var ck=r.querySelector('input');ck.checked=m;ck.disabled=all;
  if(m){n++;if(D.where[i]!==undefined)withc++;}});
 cap.textContent=all?'全体：'+rows.length+' 個':g.label+'：印 '+n+' 個（文のある化合物 '+withc+' 個）／ 表の対象 '+g.base.length+' 個、機械の候補 '+(g.cand||[]).length+' 個';
 place(all?{}:g.set);}
function sel(id,keep){if(!G[id])id='all';cur=id;
 [].forEach.call(document.querySelectorAll('#wbg button'),function(b){b.setAttribute('aria-pressed',b.dataset.g===id?'true':'false');});
 if(!keep)history.replaceState(null,'','#g='+encodeURIComponent(id));
 sv.textContent='';paint();render();}
function save(g,item,on,ck){
 if(!online){sv.textContent='この画面の中だけの変更です（保存されません。lit.py serve で開くと保存されます）。';return;}
 var body={action:on?'add':'drop',item:item};if(g.ex)body.id=g.ex;else body.tag=g.tag;
 fetch('/api/excerpt',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  .then(function(r){return r.json();}).then(function(j){if(j.ok){if(j.id&&!g.ex)g.ex=j.id;sv.textContent='';}else{throw new Error(j.error||'保存できなかった');}})
  .catch(function(err){if(on)delete g.set[item];else g.set[item]=1;if(G[cur]===g){paint();render();}sv.textContent='保存できなかったので元に戻した：'+err.message;});}
document.getElementById('wbg').addEventListener('click',function(ev){var b=ev.target.closest('button');if(b)sel(b.dataset.g);});
document.getElementById('wbonly').addEventListener('change',paint);
document.getElementById('wbt').addEventListener('click',function(ev){
 var a=ev.target.closest('a.wbpick');if(a){ev.preventDefault();pick(a.closest('tr').dataset.item);return;}
 var ck=ev.target.closest('input');if(!ck||cur==='all')return;var g=G[cur],i=ck.closest('tr').dataset.item,on=ck.checked;
 if(on)g.set[i]=1;else delete g.set[i];paint();render();save(g,i,on);});
function pick(i){var d=pane.querySelector('.wbi[data-item="'+i+'"]');
 [].forEach.call(document.querySelectorAll('#wbt tr.cur'),function(r){r.classList.remove('cur');});
 if(byItem[i])byItem[i].classList.add('cur');
 if(d){d.scrollIntoView({behavior:'smooth',block:'start'});}else{cap.textContent=(D.names[i]||i)+'：印がないか、文がありません。';}}
var svg=document.querySelector('.wbmap svg.dg');
if(svg)svg.addEventListener('click',function(ev){var m=ev.target.closest('.el.mk');if(m&&m.dataset.item)pick(m.dataset.item);});
var h=(location.hash.match(/g=([^&]*)/)||[])[1];sel(h?decodeURIComponent(h):'all',true);
})();
</script>"""


def page(P, steps=None, rows=None, where=None, maps=None):
    """The workbench page. `where` ({item: shard}) and `maps` come from `shards`; without them (a live page of
    the server) the shards already on disk are taken as they are."""
    steps = steps if steps is not None else walk_html.walk_data(P)
    rows = rows if rows is not None else {c: extract.claim_row(P, c, steps) for c in P.claims}
    gs = groups(P)
    if where is None:                 # a live page: the shards and maps written by the last build
        meta = P.path("out", "out") / "wb" / "meta.json"
        d = json.loads(meta.read_text(encoding="utf-8")) if meta.is_file() else {}
        where, maps = d.get("where") or {}, d.get("maps") or {}
    buttons, last = [], None
    for g in gs:
        if last is not None and g["kind"] != last:
            buttons.append('<span class="sep"></span>')
        last = g["kind"]
        buttons.append(f'<button type="button" data-g="{e(g["id"])}" aria-pressed="false">{e(g["label"])}'
                       f' <span class="note">{len(g["items"])}</span></button>')
    data = {"groups": [{k: g[k] for k in ("id", "label", "kind", "items", "base", "ex", "tag", "cand") if k in g} for g in gs],
            "order": [i["id"] for i in P.items or [] if isinstance(i, dict)],
            "where": where, "names": {i["id"]: H.escape(R.item_name(P, i["id"])) for i in P.items or [] if isinstance(i, dict)},
            "edit": True}
    tpl = "".join(f'<template id="dgt-{n}">{b}</template>' for n, b in (maps or {}).items())
    body = (CSS + f"<style>{R.CSS}{paper_html.CSS}</style>"
            f'<div class="rdr wb" id="wb">{R.tabs("extract")}<h2>作業台</h2>'
            '<p class="note">グループを選ぶと、そのグループの化合物に印が付く。表の先頭のチェックで、印を外したり足したりでき、'
            '図の印・数・文のカードがその場で変わる。変更を記録するには <code>lit.py serve</code> で開く。'
            '図の印か表の化合物の名前を押すと、その化合物の文へ移る。</p>'
            f'<div class="grp" id="wbg">{"".join(buttons)}</div><p id="wbcap" class="note"></p><p id="wbsave" class="note"></p>'
            f'{overview(P, gs)}{table(P, gs)}<div id="secs"><div id="wbpane"></div></div></div>'
            f'{tpl}<script type="application/json" id="wbdata">{json.dumps(data, ensure_ascii=False)}</script>'
            f'<script>{paper_html.LAZY_LIB}</script>{JS}')
    import atlas_html
    title = (P.cfg.get("project") or {}).get("title") or "literature-harness"
    return atlas_html.page("作業台", body, title)


def build(P, out, steps=None, rows=None):
    steps = steps if steps is not None else walk_html.walk_data(P)
    rows = rows if rows is not None else {c: extract.claim_row(P, c, steps) for c in P.claims}
    where, maps = shards(P, out, steps, rows)
    (out / "wb" / "meta.json").write_text(json.dumps({"where": where, "maps": maps}, ensure_ascii=False), encoding="utf-8")
    f = out / "workbench.html"
    f.write_text(page(P, steps, rows, where, maps), encoding="utf-8")
    return f
