# -*- coding: utf-8 -*-
"""The intake page for a vendor's product pages (vendor.html): every item in the order worth doing, a link
that opens the item's page on the vendor's site, and a box where the copied page is pasted. Pasting saves
the text through `lit.py serve` (POST /api/vendor-page), rewrites the description records and moves on to
the next item. A bookmarklet does the same from the vendor's page in one click. Nothing is fetched by the
harness: the user's browser opens the pages."""
import html as H
import json

import lit
from adapters import vendor_pages as VP

e = H.escape
VERDICT_RANK = {"differ": 0, "insufficient": 1, "broad": 2, "agree": 3}

CSS = """
.vq{display:grid;grid-template-columns:minmax(0,1fr);gap:12px;margin:12px 0}
.vnow{border:2px solid #1f5f8b;border-radius:8px;padding:12px 14px;background:#f5f9fc}
.vnow h3{margin:0 0 6px;font-size:1.15rem}
.vnow textarea{width:100%;height:5.5em;box-sizing:border-box;font:inherit;border:1px dashed #1f5f8b;border-radius:6px;padding:8px}
.vnow .row{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:6px 0}
.vbtn{display:inline-block;padding:6px 12px;border-radius:6px;background:#1f5f8b;color:#fff !important;text-decoration:none;border:0;font:inherit;cursor:pointer}
.vbtn.light{background:#e8f1f8;color:#1f5f8b !important}
.vmsg{min-height:1.4em}.vmsg.ok{color:#2a7a2a}.vmsg.warn{color:#a05a00}.vmsg.err{color:#b02020}
table.vt{border-collapse:collapse;width:100%;font-size:.92rem}
table.vt td,table.vt th{border-bottom:1px solid #e3e6ea;padding:4px 6px;text-align:left;vertical-align:top}
table.vt td:first-child{width:2.5em;color:#777}
table.vt td:nth-child(2){min-width:9em}
table.vt td:last-child,table.vt th:last-child{width:4em;white-space:nowrap;text-align:right}
table.vt td:nth-child(4),table.vt td:nth-child(5){white-space:nowrap}
table.vt tr.cur{background:#fff6dd}table.vt tr.done td{color:#777}
table.vt tr{cursor:pointer}
.bm{display:inline-block;padding:4px 10px;border:1px solid #1f5f8b;border-radius:14px;text-decoration:none}
@media (max-width:600px){table.vt .wide{display:none}}
"""

JS = r"""
(function(){
var rows=[].slice.call(document.querySelectorAll('table.vt tr[data-item]'));
var cur=null, token=window.LIT_TOKEN||'';
var box=document.getElementById('vbox'), msg=document.getElementById('vmsg'), name=document.getElementById('vname');
var open=document.getElementById('vopen'), auto=document.getElementById('vauto'), cnt=document.getElementById('vcount');
function setCur(tr){ if(cur)cur.classList.remove('cur'); cur=tr; if(!tr){name.textContent='すべて保存しました';open.style.display='none';return;}
  tr.classList.add('cur'); name.textContent=tr.dataset.name; open.href=tr.dataset.url||'#'; open.style.display=tr.dataset.url?'':'none';
  box.value=''; }
function next(){ var i=rows.indexOf(cur); for(var k=1;k<=rows.length;k++){var r=rows[(i+k)%rows.length]; if(!r.classList.contains('done'))return r;} return null; }
rows.forEach(function(tr){ tr.addEventListener('click',function(ev){ if(ev.target.tagName==='A')return; setCur(tr); box.focus(); }); });
setCur(rows.filter(function(r){return !r.classList.contains('done');})[0]||null);
if(!token){ msg.className='vmsg warn'; msg.textContent='保存するには、lit.py serve が表示した URL（?t= つき）からこのページを開いてください。'; }
function send(text){
  if(!cur||!text.trim())return;
  var tr=cur; msg.className='vmsg'; msg.textContent='保存しています…';
  fetch('/api/vendor-page?t='+encodeURIComponent(token),{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({item:tr.dataset.item,text:text})}).then(function(r){return r.json();}).then(function(d){
    if(!d.ok){ msg.className='vmsg err'; msg.textContent='保存できませんでした：'+(d.error||''); return; }
    tr.classList.add('done'); tr.querySelector('.st').textContent='保存済み';
    tr.querySelector('.ks').textContent=(d.keys||[]).join(', ');
    cnt.textContent=rows.filter(function(r){return r.classList.contains('done');}).length;
    msg.className='vmsg '+(d.warning?'warn':'ok');
    msg.textContent=tr.dataset.name+'：保存しました（読めた標的：'+((d.keys||[]).join(', ')||'なし')+'）'+(d.warning?' — '+d.warning:'');
    var n=next(); setCur(n); if(n&&auto.checked&&n.dataset.url) window.open(n.dataset.url,'_blank');
  }).catch(function(e){ msg.className='vmsg err'; msg.textContent='保存できませんでした（serve が動いていない？）'; });
}
box.addEventListener('paste',function(ev){ var t=(ev.clipboardData||window.clipboardData).getData('text'); ev.preventDefault(); send(t); });
document.getElementById('vsend').addEventListener('click',function(){ send(box.value); });
var bm=document.getElementById('vbm');
if(bm&&token){ var src="(function(){var f=document.createElement('form');f.method='POST';f.target='_blank';f.acceptCharset='utf-8';"+
  "f.action='"+location.origin+"/api/vendor-page?t="+token+"';"+
  "[['title',document.title],['url',location.href],['text',document.body.innerText]].forEach(function(p){var i=document.createElement('textarea');i.name=p[0];i.value=p[1];f.appendChild(i);});"+
  "document.body.appendChild(f);f.submit();})()";
  bm.href='javascript:'+encodeURIComponent(src); bm.parentNode.style.display=''; }
})();
"""


def order(P):
    """Items in the order worth doing: not yet saved; in the default highlight set; the verdict (ずれ,
    データ不足, 広い, 一致); then name."""
    saved = VP.saved_items(P)
    _, hs = P.highlight_set(None)
    in_set = {i for g in hs.get("groups") or [] for i in g.get("items") or []}
    rows = []
    for it in P.items or []:
        if not isinstance(it, dict) or it.get("same_as"):
            continue
        rv = lit.assignment_review(P, it["id"])
        rows.append((it["id"] in saved, it["id"] not in in_set, VERDICT_RANK[rv["verdict"]], str(it.get("name")).lower(),
                     it, rv))
    rows.sort(key=lambda x: x[:4])
    return rows, saved


def body(P):
    cf = VP.config(P)
    rows, saved = order(P)
    desc = {r["about"].get(P.schema["subject"]): r for r in P.records.values() if r.get("kind") == "description"}
    trs = []
    for n, (done, _, _, _, it, rv) in enumerate(rows, 1):
        link = next((x for x in P.links_of_item(it) if x["name"] == cf["link"]), None)
        groups = "、".join(g.get("label", "") for g in P.groups_of_item(it))
        keys = ", ".join(((desc.get(it["id"]) or {}).get("value") or {}).get("keys") or [])
        trs.append(f'<tr data-item="{e(it["id"])}" data-name="{e(str(it.get("name")))}" data-url="{e(link["url"]) if link else ""}"'
                   f'{" class=done" if done else ""}><td>{n}</td><td>{e(str(it.get("name")))}</td>'
                   f'<td class="wide">{e(groups)}</td><td>{e(rv["verdict_ja"])}</td>'
                   f'<td class="st">{"保存済み" if done else "まだ"}</td><td class="ks wide">{e(keys)}</td>'
                   f'<td>{f"<a href=\"{e(link["url"])}\" target=\"_blank\" rel=\"noopener\">開く</a>" if link else ""}</td></tr>')
    label = e(cf["label"])
    return (f'<style>{CSS}</style><h2>{label} のページを保存する</h2>'
            f'<p>保存済み <b id="vcount">{len(saved)}</b> / {len(rows)}。上から、まだ保存していないもの・色の組にあるもの・'
            f'判定が「ずれ」「データ不足」のものの順。ページの文はこの Mac の <code>{e(str(cf["dir"]))}</code> にだけ置く。</p>'
            '<ol class="note"><li>「開く」で ' + label + ' のページを開く（検索結果なら、その化合物を押す）。</li>'
            '<li>そのページで ⌘A（すべて選択）→ ⌘C（コピー）。タブを閉じてここに戻る。</li>'
            '<li>下の枠に ⌘V。保存され、次の化合物に進む（「次を開く」がオンなら、次のページも開く）。</li></ol>'
            '<p style="display:none">もっと速く：<a class="bm" id="vbm" href="#">' + label + ' に保存</a> をブックマークバーへドラッグ。'
            + label + ' のページでそれを押すと、そのページが保存される（題名から化合物を当てる）。</p>'
            '<div class="vq"><div class="vnow"><h3 id="vname"></h3><div class="row">'
            '<a class="vbtn" id="vopen" target="_blank" rel="noopener" href="#">' + label + ' で開く</a>'
            '<label><input type="checkbox" id="vauto" checked> 貼ったら次を開く</label></div>'
            '<textarea id="vbox" placeholder="ここに ⌘V（ページ全体を貼ってよい）"></textarea>'
            '<div class="row"><button class="vbtn light" id="vsend" type="button">この文で保存</button>'
            '<span class="vmsg" id="vmsg"></span></div></div></div>'
            '<table class="vt"><thead><tr><th>#</th><th>化合物</th><th class="wide">色の組</th><th>判定</th><th>状態</th>'
            '<th class="wide">読めた標的</th><th></th></tr></thead><tbody>' + "".join(trs) + '</tbody></table>'
            f'<script>{JS}</script>')


def bookmarklet_reply(P, result):
    """The page shown after the bookmarklet posts a page: what was saved, or a choice of item."""
    if result.get("item"):
        w = f'<p style="color:#a05a00">{e(result["warning"])}</p>' if result.get("warning") else ""
        return (f'<p>「{e(result["name"])}」を保存しました。読めた標的：{e(", ".join(result.get("keys") or []) or "なし")}</p>{w}'
                '<p>このタブは閉じてかまいません。</p>')
    rows, _ = order(P)
    opts = "".join(f'<option value="{e(it["id"])}">{e(str(it.get("name")))}</option>' for done, *_, it, _ in rows if not done)
    return (f'<p>{e(result.get("warning") or "")}。どの化合物のページですか？</p>'
            f'<form method="POST" action="/api/vendor-page?t={e(result.get("token", ""))}" accept-charset="utf-8">'
            f'<select name="item">{opts}</select><textarea name="text" hidden>{e(result.get("text", ""))}</textarea>'
            f'<input type="hidden" name="title" value="{e(result.get("title", ""))}">'
            f'<input type="hidden" name="url" value="{e(result.get("url", ""))}"> <button>保存</button></form>')


def token_script(token):
    return f"<script>window.LIT_TOKEN={json.dumps(token)};</script>"
