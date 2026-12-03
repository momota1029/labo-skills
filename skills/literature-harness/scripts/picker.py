# -*- coding: utf-8 -*-
"""付録 A の先頭に置く「見る○○を選ぶ」（○○は調べものの主語）: the items are ticked, a value of a tag (the screen's up, down, …) ticks the
items it marks, and what is ticked narrows everything below it — the marks on the maps, the table of items, the
statements — and is shown as a table of the drug and the targets. Nothing is saved here (the marks the 作業台 keeps
are read, not changed)."""
import html as H
import json

import excerpt
import extract
import reader_html as R
import tags

e = R.e

CSS = """<style>
.apk{background:#fff;border:1px solid var(--line,#d9dee4);border-radius:8px;padding:6px 14px 10px;margin:10px 0}
.apk>summary{cursor:pointer;padding:6px 0}.apk .apk-tags{display:flex;flex-wrap:wrap;gap:4px 16px;margin:.4em 0}
.apk .xbox{display:flex;flex-wrap:wrap;gap:4px 14px;padding:4px 0 8px;max-height:13em;overflow:auto}.apk .xbox label{font-size:13px;white-space:nowrap}
.apk .xfilter{margin:4px 0;padding:3px 8px;font-size:13px;width:14em}.apkoff{display:none !important}
.apk table{font-size:.85em}
</style>"""

JS = r"""<script>
(function(){
var D=JSON.parse(document.getElementById('apkdata').textContent),S={},box={};
document.querySelectorAll('#apk .apk-i').forEach(function(c){box[c.value]=c;});
function on(){return Object.keys(S).length>0;}
function rel(){var rows=[],n=0,un=0,nod=0;D.order.forEach(function(i){if(!S[i])return;n++;var r=D.items[i];
 rows.push('<tr><td>'+r.name+'</td><td>'+r.tag+'</td><td>'+(r.list||'—')+'</td><td>'+(r.lit||'—')+'</td><td>'+r.n+'</td><td>'+r.state+'</td><td>'+r.search+'</td></tr>');if(!r.s)un++;else if(!r.n)nod++;});
 document.getElementById('apk-count').textContent=n?'チェックの付いた'+D.L.item+' '+n+' 個。下の地図の印・'+D.L.item+'の表・まとめの文を、この'+D.L.item+'だけに絞った。次にやること：まだ検索していない '+un+' 個、検索したが文のない '+nod+' 個。':'チェックがないときは、全部を出している。';
 document.getElementById('apk-reld').hidden=!n;document.getElementById('apk-relsum').textContent='チェックした'+D.L.item+'と'+D.L.key+'の関係（'+n+' 個）';
 document.getElementById('apk-sum').textContent=n?'（チェック '+n+' 個）':'';
 document.getElementById('apk-rel').innerHTML=n?'<div style="overflow-x:auto"><table><tr><th>'+D.L.item+'</th><th>'+D.taglabel+'</th><th>'+D.L.list_key+'</th><th>'+D.L.paper_key+'</th><th>文</th><th>'+D.L.pair+'</th><th>検索</th></tr>'+rows.join('')+'</table></div>':'';}
function apply(root){var sel=on(),r=root||document;
 if(!root){[].forEach.call(document.querySelectorAll('.fx[data-dg]'),function(f){f.classList.toggle('apksel',sel);var s=f.querySelector('svg.dg');if(s&&window.dgPlace)window.dgPlace(s,sel?S:{});});rel();}
 [].forEach.call(r.querySelectorAll('tr[data-item]'),function(t){t.classList.toggle('apkoff',sel&&!S[t.dataset.item]);});
 [].forEach.call(r.querySelectorAll('.ent[data-items]'),function(t){t.classList.toggle('apkoff',sel&&!(t.dataset.items||'').split(' ').some(function(i){return S[i];}));});}
window.apkApply=apply;
document.addEventListener('toggle',function(ev){var d=ev.target;if(!d.matches||!d.matches('details.dgf')||!d.open)return;
 var s=d.querySelector('svg.dg');if(s&&window.dgPlace){s._nb=null;window.dgPlace(s,on()?S:{});}},true);
window.apkSelect=function(items){var on={};(items||[]).forEach(function(i){on[i]=1;});Object.keys(box).forEach(function(i){box[i].checked=!!on[i];});
 [].forEach.call(document.querySelectorAll('#apk .apk-tag'),function(c){c.checked=false;});read();};
function read(){S={};Object.keys(box).forEach(function(i){if(box[i].checked)S[i]=1;});apply();}
[].forEach.call(document.querySelectorAll('#apk .apk-tag'),function(c){c.addEventListener('change',function(){
 ((D.tags[c.dataset.facet]||{})[c.dataset.value]||[]).forEach(function(i){if(box[i])box[i].checked=c.checked;});read();});});
document.getElementById('apk').addEventListener('change',function(ev){if(ev.target.classList.contains('apk-i'))read();});
document.getElementById('apk-all').addEventListener('click',function(ev){var m=ev.target.dataset.act;if(!m)return;ev.preventDefault();
 Object.keys(box).forEach(function(i){box[i].checked=(m==='all');});[].forEach.call(document.querySelectorAll('#apk .apk-tag'),function(c){c.checked=false;});read();});
var f=document.querySelector('#apk .xfilter');if(f)f.addEventListener('input',function(){var s=f.value.toLowerCase();
 f.parentNode.querySelectorAll('.xbox label').forEach(function(l){l.style.display=l.textContent.toLowerCase().indexOf(s)<0?'none':'';});});
read();
})();
</script>"""


def bar(P):
    """(html, script) of the picker, or ('', '') when the project has no items."""
    ids = [i["id"] for i in P.items or [] if isinstance(i, dict)]
    if not ids:
        return "", ""
    rows = extract._memo(P, "_x_rows", lambda: {c: extract.claim_row(P, c) for c in P.claims})
    tagf = list(tags.facets(P))
    rel = {r["item"]: r for r in extract.relations(P, ids, rows)}
    tf0 = tagf[0] if tagf else None
    tagbox = ""
    for f in tagf:
        for v, lab in tags.values(P, f):
            tagbox += (f'<label><input type="checkbox" class="apk-tag" data-facet="{e(f)}" data-value="{e(v)}"> {e(lab)} '
                       f'<span class="note">{len(excerpt.marked(P, f, v))}</span></label>')
    order = sorted(ids, key=lambda i: R.item_name(P, i).lower())
    boxes = "".join(f'<label><input type="checkbox" class="apk-i" value="{e(i)}"> {e(R.item_name(P, i))}</label>' for i in order)
    W = extract.words(P)
    data = {"L": W, "order": order, "tags": {f: {v: excerpt.marked(P, f, v) for v, _l in tags.values(P, f)} for f in tagf},
            "taglabel": str(tags.facets(P)[tf0].get("label") or tf0) if tf0 else "",
            "items": {i: {"name": H.escape(R.item_name(P, i)),
                          "tag": H.escape(tags.label_of(P, tf0, tags.value_of(P, tf0, i))) if tf0 else "",
                          "list": H.escape("・".join(rel[i]["list"])), "lit": H.escape("・".join(rel[i]["lit"])),
                          "n": len(rel[i]["claims"]), "state": rel[i]["state"],
                          "search": extract.search_text(rel[i]["search"]), "s": rel[i]["search"]["searches"]} for i in ids}}
    html = (CSS + f'<details class="apk" id="apk" open><summary><b>見る{e(W["item"])}を選ぶ</b> <span id="apk-sum" class="note"></span></summary>'
            f'<p class="note">表の列の値（スクリーンの up、down など）を押すと、その値の{e(W["item"])}にチェックが付く。1 つずつ外したり足したりできる。'
            f'チェックを付けると、下の経路図の印、{e(W["item"])}の表、まとめの文が、その{e(W["item"])}だけになる。</p>'
            + (f'<div class="apk-tags">{tagbox}</div>' if tagbox else "")
            + f'<details open><summary>{e(W["item"])}（{len(ids)}）</summary><input class="xfilter" placeholder="絞り込み">'
            '<p class="note" id="apk-all"><a href="#" data-act="all">すべてチェック</a>　<a href="#" data-act="none">すべて外す</a></p>'
            f'<div class="xbox">{boxes}</div></details><p id="apk-count" class="note"></p><details id="apk-reld" hidden><summary class="note" id="apk-relsum"></summary><div id="apk-rel"></div></details></details>'
            f'<script type="application/json" id="apkdata">{json.dumps(data, ensure_ascii=False)}</script>')
    return html, JS
