# -*- coding: utf-8 -*-
"""Diagrams over the literature: every box, arrow, intervention mark and readout marker of a diagram
cites a summary statement (drawn solid, coloured by its class) or only database records or an
inference (drawn dashed). Clicking an element shows, beside the drawing, the statement, the records
with their sources, locators, conditions and values, figures from openly licensed sources, the opposite
records, cards of other harnesses (method or writing) and the related search hits not yet read.
Built from the project; nothing is fetched."""
import html as H
import json
import shutil

import lit
from diagram_data import element_data, focus_map  # noqa: E402,F401
from diagram_svg import CLASS_COLOR, INFERRED, svg  # noqa: E402,F401

e = lambda s: H.escape("" if s is None else str(s))  # noqa: E731

CSS = """
.dgwrap{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:14px;align-items:start}
@media (max-width:900px){.dgwrap{grid-template-columns:1fr}}
svg.dg{width:100%;height:auto;background:#fff;border:1px solid var(--line);border-radius:8px}
svg.dg .el{cursor:pointer}svg.dg .el:hover .shape,svg.dg .el:hover rect,svg.dg .el:hover line,svg.dg .el:hover path{stroke-width:3}
svg.dg .el.sel .shape,svg.dg .el.sel rect{stroke:#d97706;stroke-width:3}svg.dg .el.sel line,svg.dg .el.sel path{stroke:#d97706}
svg.dg .el.hi .shape,svg.dg .el.hi rect{stroke:#d97706;stroke-width:3.2}svg.dg .el.hi line,svg.dg .el.hi path.ln{stroke:#d97706;stroke-width:3.2}
.reading{display:grid;grid-template-columns:minmax(300px,0.9fr) minmax(0,1.3fr);gap:18px;align-items:start}
.reading .story{font-family:"Noto Serif","Source Serif 4",Georgia,"Hiragino Mincho ProN","Yu Mincho","Noto Serif JP",serif;font-size:17px}
.reading .story p.st.grp{display:none}.reading .story.focusing p.st.gen{display:none}.reading .story p.st.grp.show{display:block}
.dgwrap.wide{grid-template-columns:1fr}.dgwrap.wide aside.detail{position:static;max-height:none}
.dgwrap.wide .glist.show+aside,.dgwrap.wide aside{margin-top:10px}
.tbar{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 10px}.tbar button{font-size:12.5px;border-radius:12px;border:1px solid var(--line);background:#fff;padding:2px 10px;cursor:pointer}
.tbar button.cur{outline:2px solid #d97706}.tbar button i{display:inline-block;width:10px;height:10px;border-radius:5px;margin-right:4px;vertical-align:middle}
.dgsec.focusing svg.dg .node,.dgsec.focusing svg.dg .el{opacity:.16;transition:opacity .15s}.dgsec.focusing svg.dg .on{opacity:1}
svg.dg .marks-group{display:none}.dgsec.focusing svg.dg .marks-all{display:none}.dgsec svg.dg .marks-group.show{display:inline}
.dgsec.focusing svg.dg .marks-group.show .el{opacity:1}
.glist{display:none;background:#fff;border:1px solid var(--line);border-radius:8px;padding:6px 12px;margin-top:10px;font-size:13.5px}.glist.show{display:block}
.reading .story p.st{margin:0 0 10px;padding:6px 10px;border-left:3px solid transparent;border-radius:4px;cursor:pointer;line-height:1.8}
.reading .story p.st:hover,.reading .story p.st.on{background:#fff7e6;border-left-color:#d97706}
.reading .story h3{margin:16px 0 6px}.reading .fig{position:sticky;top:80px}.reading .fig aside.detail{position:static;max-height:42vh;margin-top:10px}
.reading .story .ref{font-size:12px;color:var(--mute)}
@media (max-width:900px){.reading{grid-template-columns:1fr}.reading .fig{position:static}}
svg.dg text{font:12.5px -apple-system,"Hiragino Sans",sans-serif;pointer-events:none}
aside.detail{background:#fff;border:1px solid var(--line);border-radius:8px;padding:10px 14px;font-size:13.5px;position:sticky;top:90px;max-height:80vh;overflow:auto}
aside.detail h4{margin:6px 0 4px;font-size:14.5px}
aside.detail table th{white-space:nowrap;vertical-align:top;text-align:left;padding-right:8px}
aside.detail table th .chip{margin-left:4px;font-size:11px;padding:0 4px;vertical-align:middle}aside.detail .rec{border-top:1px solid var(--line);padding:6px 0}
aside.detail img{max-width:100%;border:1px solid var(--line);border-radius:4px}
.legend-dg span{display:inline-block;margin-right:12px;font-size:12.5px}.legend-dg i{display:inline-block;width:26px;height:0;border-top:3px solid;vertical-align:middle;margin-right:4px}
"""



PANEL_JS = r"""<script>
(function(){
var DATA=JSON.parse(document.getElementById('dg-data').textContent),LOADING={};window.DGD=window.DGD||{};
/* the data of a large diagram is a script beside the page (dg/<id>.js), read when something of that diagram is first asked for */
function need(dg,cb){if(DATA[dg])return cb();if(LOADING[dg])return LOADING[dg].push(cb);LOADING[dg]=[cb];
 var s=document.createElement('script');s.src='dg/'+dg+'.js';
 s.onload=function(){DATA[dg]=window.DGD[dg]||{};var q=LOADING[dg];delete LOADING[dg];q.forEach(function(f){f();});};
 s.onerror=function(){var p=document.getElementById('detail-'+dg);if(p)p.innerHTML='<p class="note">この図の中身を読み込めなかった：dg/'+dg+'.js（このページと同じ場所に置く）。</p>';};
 document.head.appendChild(s);}
var esc=function(t){return String(t==null?'':t).replace(/&/g,'&amp;').replace(/</g,'&lt;');};
var kv=function(o){return Object.keys(o||{}).map(function(k){return esc(k)+'='+esc(typeof o[k]==='object'?JSON.stringify(o[k]):o[k]);}).join('、');};
function rec(r){var s=r.source||{};var h='<div class="rec"><b>'+esc(s.first?s.first+' ':'')+esc(s.year||'')+'</b> '+
 (s.url?'<a href="'+esc(s.url)+'">'+esc(s.title||r.src)+'</a>':esc(s.title||r.src))+'<br><span class="note">'+esc(r.loc)+'・'+esc(r.extraction)+
 (s.depth?'・読み：'+esc(s.depth):'')+'</span>';
 if(r.direction)h+='<br>向き：<b>'+esc(r.direction)+'</b>';
 if(r.value!=null)h+='　値：'+esc(r.value)+' '+esc(r.unit||'');
 if(r.value_text)h+='<br>'+esc(r.value_text);
 if(Object.keys(r.about||{}).length)h+='<br><span class="note">'+kv(r.about)+'</span>';
 if(Object.keys(r.conditions||{}).length)h+='<br><span class="note">条件：'+kv(r.conditions)+'</span>';
 if(r.n)h+='<br><span class="note">n：'+kv(r.n)+'</span>';
 if(r.figure)h+='<figure><a href="'+esc(r.figure.url)+'"><img src="'+esc(r.figure.url)+'" loading="lazy" alt=""></a><figcaption>'+
   esc(r.figure.caption||'')+'（'+esc(r.figure.license)+'）</figcaption></figure>';
 return h+'<br><code class="note">'+esc(r.id)+'</code></div>';}
function show(dg,id){need(dg,function(){show2(dg,id);});}
function show2(dg,id){var d=(DATA[dg]||{})[id];var p=document.getElementById('detail-'+dg);if(!d||!p)return;
 var sec=document.getElementById('dg-'+dg);if(sec&&sec.tagName==='DETAILS'&&!sec.open)sec.open=true;
 document.querySelectorAll('svg.dg .el.sel').forEach(function(x){x.classList.remove('sel');});
 var g=document.querySelector('svg.dg [data-dg="'+dg+'"][data-el="'+id+'"]');if(g)g.classList.add('sel');
 p.dataset.commentLabel=p.dataset.title+' / '+d.title+' ['+id+']';
 var st={supported:'論文に支えられている',conflict:'論文どうしで食い違う',inferred:'推論（データベースの注釈など。まだ論文で確かめていない）',node:'経路の要素',unverified:'未確認（根拠をまだ確かめていない。図の形のために置いた）'}[d.state]||d.state;
 var h='<h4>'+esc(d.title)+'</h4><p class="note">'+esc(st)+'</p>';
 if(d.note)h+='<p class="note">'+esc(d.note)+'</p>';
 if(d.links&&d.links.length)h+='<p>'+d.links.map(function(l){return '<a class="chip" href="'+esc(l.url)+'" target="_blank" rel="noopener">'+esc(l.label)+'</a>';}).join(' ')+'</p>';
 if(d.vendor){h+='<p><b>売り手の説明</b>'+(d.vendor.target?'（'+esc(d.vendor.target)+'）':'')+'<br>'+esc(d.vendor.text||'')+'</p>';
  if(d.vendor.repaired)h+='<p class="note">元の表記（文字化けを直した）：'+esc(d.vendor.as_written||'')+'</p>';}
 if(d.assign){var A=d.assign;function vc(v){return {'一致':'ok','ずれ':'bad','広い':'inf'}[v]||'';}
  h+='<p><b>どこに効くか（言い分ごと）</b> <span class="chip '+vc(A.verdict)+'">'+esc(A.verdict)+'</span></p><table>';
  Object.keys(A.sources).forEach(function(k){var j=(A.by_source||{})[k];
   h+='<tr><th>'+esc(k)+(j?' <span class="chip '+vc(j)+'">'+esc(j)+'</span>':'')+'</th><td>'+(A.sources[k].length?esc(A.sources[k].join(', ')):'<span class="note">なし</span>')+'</td></tr>';});
  h+='</table>';if(A.offmap.length)h+='<p class="note">地図にない標的：'+esc(A.offmap.slice(0,30).join(', '))+(A.offmap.length>30?' ほか '+(A.offmap.length-30)+' 件':'')+'</p>';
  if((d.placed_by||[]).length)h+='<p class="note">この印を置いた言い分：'+esc(d.placed_by.map(function(s){return {'class':'分類','description':'説明','measured':'測定','literature':'論文'}[s]||s;}).join('・'))+'</p>';}
 if(d.mechanisms&&d.mechanisms.length)h+='<p class="note">作用（ChEMBL）：'+esc(d.mechanisms.join('、'))+'</p>';
 if(d.desc)h+='<p>'+esc(d.desc)+'</p>';
 if(d.pathway){h+='<p class="note">根拠の経路（Reactome）：'+esc(d.pathway.name||'')+' <code>'+esc(d.pathway.id)+'</code>。両端の遺伝子がこの経路に含まれることを検査で確かめた。</p>';
  if(d.pathway.summary)h+='<details><summary class="note">Reactome の要約（英語、CC0）</summary><p class="note">'+esc(d.pathway.summary)+'</p></details>';}
 if((d.proteins||[]).length)h+='<h4>蛋白の働き（UniProt、CC BY 4.0、英語）</h4>'+d.proteins.map(function(x){return '<details><summary>'+esc(x.gene)+'：'+esc(x.name||'')+
   ' <a class="chip" href="https://www.uniprot.org/uniprotkb/'+esc(x.acc)+'" target="_blank" rel="noopener">UniProt</a></summary><p class="note">'+esc(x.function||'')+'</p></details>';}).join('');
 if(d.state==='node'){if(d.sub)h+='<p>'+esc(d.sub)+'</p>';var nm=Object.keys(d.gene_info||{}).map(function(g){var i=d.gene_info[g];return i&&i.name?esc((i.mouse||g)+'：'+i.name):'';}).filter(Boolean);if(nm.length)h+='<p class="note">正式名（NCBI Gene）：'+nm.join('、')+'</p>';if((d.detail||[]).length)h+='<p>この箱の詳しい図：'+d.detail.map(function(x){return '<a href="#dg-'+esc(x.id)+'">'+esc(x.title)+'</a>';}).join('、')+'</p>';h+='<p>遺伝子：'+(d.genes||[]).map(function(g){var i=(d.gene_info||{})[g];return i?'<a href="genes.html#g-'+esc(g)+'" title="'+esc((i.mouse||g)+'：'+(i.name||''))+'">'+esc(g)+(i.mouse&&i.mouse!==g?'（マウス '+esc(i.mouse)+'）':'')+'</a>':esc(g);}).join('、')+'</p>';
  if((d.groups||[]).length)h+='<p class="note">強調の組：'+esc(d.groups.join('、'))+'</p>';
  if((d.acting||[]).length)h+='<h4>ここに効く化合物（一覧から）</h4><ul>'+d.acting.map(function(a){return '<li>'+esc(a.name||a.item)+' '+(a.tag?'<span class="chip" style="color:'+esc(a.tag.color)+'">'+esc((a.tag.glyph?a.tag.glyph+' ':'')+a.tag.label)+'</span> ':'')+
    (a.links||[]).map(function(l){return '<a class="chip" href="'+esc(l.url)+'" target="_blank" rel="noopener">'+esc(l.label)+'</a>';}).join(' ')+
    (a.auto?' <span class="note">（ChEMBL の作用機序から）</span>':'')+'</li>';}).join('')+'</ul>';
  if((d.pathways||[]).length)h+='<p class="note">含まれる経路（Reactome）：'+esc(d.pathways.join('、'))+'</p>';}
 if(d.claim){h+='<p><b>まとめの文</b> <span class="chip">'+esc(d.claim.class)+'</span><br>'+esc(d.claim.text)+'</p>';
  if(d.claim.note)h+='<p class="note">'+esc(d.claim.note)+'</p>';}
 if((d.records||[]).length)h+='<h4>支える記録</h4>'+d.records.map(rec).join('');
 if((d.against||[]).length)h+='<h4 class="bad">逆の記録</h4>'+d.against.map(rec).join('');
 if((d.null||[]).length)h+='<h4>変わらなかった記録</h4>'+d.null.map(rec).join('');
 if(d.differ&&Object.keys(d.differ).length)h+='<p class="note">記録の間で違う条件（説明の候補で、結論ではない）：'+kv(d.differ)+'</p>';
 if(d.inference)h+='<h4>推論の中身</h4><p>'+esc(d.inference.stain)+'：'+esc(d.inference.readout)+'</p><p class="note">'+esc(d.inference.note||'')+'</p>';
 if((d.basis||[]).length)h+='<h4>データベースの根拠</h4>'+d.basis.map(rec).join('');
 if((d.ext||[]).length)h+='<h4>他の harness</h4><ul>'+d.ext.map(function(x){return '<li>'+(x.url?'<a href="'+esc(x.url)+'">'+esc(x.ref)+'</a>':esc(x.ref))+'</li>';}).join('')+'</ul>';
 if(d.edge_search){var q=d.edge_search;h+='<h4>この線のために探したこと</h4><p class="note">'+esc(q.date||'')+' に PubMed を検索（検索式は台帳 <code>'+esc(q.search)+'</code>）。全部で '+esc(q.total)+' 件、上位 '+esc(q.found)+' 件を見て、題名で '+esc(q.included)+' 本を取り込んだ（'+(q.refused?'利用条件を確かめられず取り込めなかったもの '+esc(q.refused)+' 本、':'')+'残りは題名で外した）。取り込んだ論文を読んで記録にするまでは、線は点線のまま。</p>';}
 if((d.related||[]).length)h+='<h4>関連の文献（検索の台帳から）</h4><ul>'+d.related.map(function(x){return '<li>'+(x.url?'<a href="'+esc(x.url)+'">'+esc(x.title||x.id)+'</a>':esc(x.title||x.id))+
   ' <span class="note">'+esc(x.year||'')+' '+esc(x.journal||'')+(x.pmc?'・PMC':'')+(x.decision==='include'?'・採用':'・未選別')+'</span></li>';}).join('')+'</ul>';
 p.innerHTML=h;}
document.querySelectorAll('svg.dg .el').forEach(function(g){var f=function(){show(g.dataset.dg,g.dataset.el);history.replaceState(null,'','#el-'+g.dataset.dg+'--'+g.dataset.el);};
 g.addEventListener('click',f);g.addEventListener('keydown',function(ev){if(ev.key==='Enter')f();});});
function hi(dg,refs,on){refs.forEach(function(r){var g=document.querySelector('svg.dg [data-dg="'+dg+'"][data-el="'+r+'"]');if(g)g.classList.toggle('hi',on);});}
document.querySelectorAll('p.st').forEach(function(p){var refs=(p.dataset.refs||'').split(' ').filter(Boolean);
 p.addEventListener('mouseenter',function(){hi(p.dataset.dg,refs,true);});p.addEventListener('mouseleave',function(){hi(p.dataset.dg,refs,false);});
 p.addEventListener('click',function(){document.querySelectorAll('p.st.on').forEach(function(x){x.classList.remove('on');});p.classList.add('on');
  document.querySelectorAll('svg.dg .el.hi').forEach(function(x){x.classList.remove('hi');});hi(p.dataset.dg,refs,true);if(refs.length)show(p.dataset.dg,refs[0]);});});
document.querySelectorAll('svg.dg .el').forEach(function(g){g.addEventListener('click',function(){
 var ps=[].slice.call(document.querySelectorAll('p.st[data-dg="'+g.dataset.dg+'"]')).filter(function(p){return (' '+p.dataset.refs+' ').indexOf(' '+g.dataset.el+' ')>=0;});
 document.querySelectorAll('p.st.on').forEach(function(x){x.classList.remove('on');});ps.forEach(function(p){p.classList.add('on');});
 if(ps.length){var r=ps[0].getBoundingClientRect();if(r.top<70||r.bottom>innerHeight)ps[0].scrollIntoView({block:'center',behavior:'smooth'});}});});
function srcFilter(dg){var sec=document.getElementById('dg-'+dg);if(!sec)return;var on={};
 sec.querySelectorAll('.srcbar input').forEach(function(c){on[c.dataset.src]=c.checked;});
 sec.querySelectorAll('svg.dg .mk').forEach(function(m){var ss=(m.dataset.src||'').split(' ');var ok=ss.some(function(s){
   if(s==='measured')return m.dataset.main==='1'?on['measured']:on['measured-other'];return on[s];});m.style.display=ok?'':'none';});}
document.querySelectorAll('.srcbar input').forEach(function(c){c.addEventListener('change',function(){srcFilter(c.dataset.dg);});});
document.querySelectorAll('.srcbar').forEach(function(b){var c=b.querySelector('input');if(c)srcFilter(c.dataset.dg);});
var FOCUS=JSON.parse((document.getElementById('dg-focus')||{}).textContent||'{}');
function focusOn(dg,gid){var sec=document.getElementById('dg-'+dg);if(!sec)return;
 sec.querySelectorAll('.tbar button').forEach(function(b){b.classList.toggle('cur',b.dataset.g===gid);});
 sec.querySelectorAll('svg.dg .on').forEach(function(x){x.classList.remove('on');});
 sec.querySelectorAll('svg.dg .marks-group').forEach(function(x){x.classList.toggle('show',!!gid&&x.dataset.group===gid);});
 sec.querySelectorAll('.glist').forEach(function(x){x.classList.toggle('show',!!gid&&x.dataset.g===gid);});
 var st=sec.querySelector('.story');var f=gid?(FOCUS[dg]||{})[gid]:null;
 sec.classList.toggle('focusing',!!f);
 if(st){var mine=[].slice.call(st.querySelectorAll('p.st.grp')).filter(function(p){return gid&&(' '+p.dataset.groups+' ').indexOf(' '+gid+' ')>=0;});
  st.querySelectorAll('p.st.grp').forEach(function(p){p.classList.toggle('show',mine.indexOf(p)>=0);});
  st.classList.toggle('focusing',mine.length>0);}
 if(!f)return;
 [].concat(f.nodes,f.edges,f.markers).forEach(function(id){sec.querySelectorAll('svg.dg [data-el="'+id+'"]').forEach(function(x){x.classList.add('on');});});
 history.replaceState(null,'','#focus-'+dg+'--'+gid);}
document.querySelectorAll('.tbar button').forEach(function(b){b.addEventListener('click',function(){focusOn(b.dataset.dg,b.dataset.g);});});
var fm=decodeURIComponent(location.hash).match(/^#focus-(.+?)--(.+)$/);if(fm)focusOn(fm[1],fm[2]);
var m=decodeURIComponent(location.hash).match(/^#el-(.+?)--(.+)$/);if(m)show(m[1],m[2]);
})();
</script>"""


def _script_json(obj):
    """JSON for a <script type="application/json"> block, with "</" escaped so it cannot close the tag."""
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def highlight_css(P):
    rules = []
    for s, hs in P.highlights.items():
        for g in hs.get("groups") or []:
            if isinstance(g, dict) and g.get("color"):
                rules.append(f'.dgroot[data-hl="{s}"] .hl-{s}-{g["id"]} .shape{{fill:{g["color"]}33;stroke:{g["color"]};stroke-width:2.5}}')
    return "\n".join(rules)


def tag_bar(P):
    """Buttons that bring one value of the user's table forward on every map: the marks of the drugs with that value stay clear, the
    others fade; and the key of the glyphs."""
    import tags as T
    f = T.mark_facet(P)
    if not f:
        return ""
    t = T.facets(P)[f]
    vals = [(v, lab) for v, lab in T.values(P, f)]
    rules, btns = [], []
    for v, lab in vals:
        lk = T.look(P, f, v)
        mark = f'<span style="color:{lk[1]};font-weight:700">{lk[0]}</span> ' if lk else ""
        btns.append(f'<button type="button" class="tgb" data-v="{e(v)}">{mark}{e(lab)}</button>')
        if v == T.UNTAGGED:
            rules.append('.dgroot[data-tag="%s"] svg.dg .el.mk[class*=" tg-"]{opacity:.1}' % v)
        else:
            rules.append('.dgroot[data-tag="%s"] svg.dg .el.mk:not(.tg-%s){opacity:.1}' % (v, v))
    js = ("var r=document.querySelector('.dgroot'),b=event.target.closest('button.tgb');if(!b)return;"
          "var on=b.getAttribute('aria-pressed')==='true';document.querySelectorAll('button.tgb').forEach(function(x){x.setAttribute('aria-pressed','false');});"
          "if(on){delete r.dataset.tag;}else{b.setAttribute('aria-pressed','true');r.dataset.tag=b.dataset.v;}")
    return (f'<style>{"".join(rules)}.tgb{{font:inherit;font-size:13px;padding:.15em .7em;border:1px solid #d9dee4;border-radius:999px;background:#fff;cursor:pointer;margin-right:4px}}'
            f'.tgb[aria-pressed=true]{{background:#fff1d6;border-color:#d97706}}</style>'
            f'<p class="note" onclick="{e(js)}">{e(str(t.get("label") or f))}：薬の印に、あなたの表の値を出した（下の箱の下の数は、その箱に効く薬の内訳）。押すと、その値の薬だけが濃く残る。 {"".join(btns)}</p>')


def highlight_bar(P):
    if not P.highlights:
        return ""
    default, _ = P.highlight_set()
    opts = "".join(f'<option value="{e(s)}"{" selected" if s == default else ""}>{e(hs.get("title"))}</option>'
                   for s, hs in P.highlights.items())
    keys = []
    for s, hs in P.highlights.items():
        chips = "".join(f'<span class="chip" style="border-color:{e(g.get("color"))};background:{e(g.get("color"))}22">'
                        f'{e(g.get("label"))}</span>' for g in hs.get("groups") or [] if isinstance(g, dict) and lit.keys_of(g))
        keys.append(f'<p class="hlkey note" data-set="{e(s)}"{"" if s == default else " hidden"}>{chips}</p>')
    return ('<p class="note">色の組：<select onchange="var r=document.querySelector(\'.dgroot\');r.dataset.hl=this.value;'
            'document.querySelectorAll(\'.hlkey\').forEach(function(k){k.hidden=k.dataset.set!==this.value;},this);">'
            f'{opts}<option value="">色なし</option></select> 組は <code>pool/highlights/</code> で変えられる。</p>' + "".join(keys))


SRC_LABEL = [("class", "分類", True), ("description", "説明", True), ("measured", "測定（主）", True),
             ("measured-other", "測定（他）", False), ("literature", "論文", True)]


def source_bar(did):
    boxes = "".join(f'<label><input type="checkbox" data-dg="{e(did)}" data-src="{k}"{" checked" if on else ""}> {lab}</label> '
                    for k, lab, on in SRC_LABEL)
    return (f'<p class="note srcbar">印を置く言い分：{boxes}<span class="note">（点線の枠＝分類だけ、破線＝測定、'
            '青い塗り＝説明、実線＝論文）</span></p>')


def target_bar(P, did, fm):
    _, hs = P.highlight_set()
    btn = [f'<button class="cur" data-dg="{e(did)}" data-g="">すべて</button>']
    for g in hs.get("groups") or []:
        if isinstance(g, dict) and g.get("id") in fm:
            btn.append(f'<button data-dg="{e(did)}" data-g="{e(g["id"])}"><i style="background:{e(g.get("color"))}"></i>'
                       f'{e(g.get("label"))} <span class="note">{len(g.get("items") or [])}</span></button>')
    return f'<div class="tbar" role="group" aria-label="標的を選ぶ">{"".join(btn)}</div>'


def group_lists(P, did, fm):
    _, review = lit.group_review(P)
    out = []
    for r in review:
        g = r["group"]
        if g.get("id") not in fm:
            continue
        lis = []
        for x in r["rows"]:
            it = P.item(x["item"]) or {}
            links = " ".join(f'<a class="chip" href="{e(l["url"])}" target="_blank" rel="noopener">{e(l["label"])}</a>'
                             for l in P.links_of_item(it))
            rv = lit.assignment_review(P, x["item"])
            cls = {"agree": "ok", "differ": "bad", "broad": "inf", "insufficient": ""}[rv["verdict"]]
            lis.append(f'<li>{e(x["name"])} <span class="chip {cls}">{rv["verdict_ja"]}</span> '
                       f'<span class="note">{e(", ".join(x["keys"][:6]))}</span> {links}</li>')
        out.append(f'<div class="glist" data-dg="{e(did)}" data-g="{e(g["id"])}"><b>{e(g.get("label"))} の{e(lit.subject_label(P))} '
                   f'{len(r["rows"])} 件</b><span class="note">（一致：主な標的が分類の中、広い：分類の中と外の両方、'
                   'ずれ：主な標的が分類の外、データ不足：分類のほかに言い分がない。主な標的は、説明があれば説明、なければ測定の主、なければ論文）</span>'
                   f'<ul>{"".join(lis) or f"<li class=note>表に{e(lit.subject_label(P))}がない</li>"}</ul></div>')
    return "".join(out)


LAZY_DATA = 200_000    # the data of a diagram larger than this many characters is a script beside the page, read when asked for


def inline_data(out, data):
    """The data the page carries itself; the larger diagrams' data go to out/dg/<id>.js (and the old files are removed)."""
    d = out / "dg"
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.js"):
        f.unlink()
    keep = {}
    for did, v in data.items():
        j = json.dumps(v, ensure_ascii=False)
        if len(j) > LAZY_DATA:
            (d / f"{did}.js").write_text("window.DGD=window.DGD||{};window.DGD[" + json.dumps(did) + "]=" + j.replace("</", "<\\/") + ";", encoding="utf-8")
        else:
            keep[did] = v
    if not any(d.iterdir()):
        d.rmdir()
    return keep


def body(P, out):
    assets = out / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    parts, data = [], {}
    legend = ('<p class="legend-dg">' + "".join(f'<span><i style="border-color:{c}"></i>{lit.CLASS_JA[k]}</span>'
                                               for k, c in CLASS_COLOR.items())
              + f'<span><i style="border-color:{INFERRED};border-top-style:dashed"></i>推論（データベースなど）</span>'
              '<span>⊣ 止める化合物（橙の枠は印のある項目）</span><span>染色：目印</span></p>')
    focus = {}
    import overview_map as OV
    index = []
    for k, (did, dg) in enumerate(P.diagrams.items()):
        data[did] = element_data(P, did, dg, assets)
        index.append(f'<a href="#dg-{e(did)}">{e(dg.get("title") or did)}</a>')
        focus[did] = fm = focus_map(P, dg)
        n = len(data[did])
        solid = sum(1 for d in data[did].values() if d["state"] in ("supported", "conflict"))
        unver = sum(1 for d in data[did].values() if d["state"] == "unverified")
        head = (f'<details class="dgsec" id="dg-{e(did)}"{" open" if k == 0 else ""}><summary><h2 style="display:inline">{e(dg.get("title"))}</h2>'
                f' <span class="note">（箱 {len(dg.get("nodes") or {})}・線 {len(dg.get("edges") or [])}）</span>{OV.button(P, did)}</summary>'
                f'<p class="note">{e(dg.get("intro"))} 要素 {n} のうち、論文に支えられたもの {solid}、未確認（灰色）{unver}。'
                '線・箱・印を押すと根拠が出る。標的を選ぶと、その標的と上流・下流が光る。</p>' + (target_bar(P, did, fm) if fm else "")
                + (source_bar(did) if dg.get("marks") != "counts" and any(x.get("auto") for x in lit.auto_interventions(P, dg)) else ""))
        aside = (f'<aside class="detail" id="detail-{e(did)}" data-title="図：{e(dg.get("title"))}" '
                 f'data-comment-label="図：{e(dg.get("title"))}"><p class="note">図の要素を押すと、ここに中身が出る。'
                 '文章を選ぶと、要素の ID つきでコメントできる。</p></aside>')
        if dg.get("story"):
            paras = []
            for i, para in enumerate(dg["story"], 1):
                pid = para.get("id") or f"p{i}"
                if para.get("title"):
                    paras.append(f'<h3>{e(para["title"])}</h3>')
                refs = " ".join(para.get("refs") or [])
                grs = " ".join(para.get("groups") or [])
                cls = "st grp" if grs else "st gen"
                paras.append(f'<p class="{cls}" id="st-{e(did)}--{e(pid)}" data-dg="{e(did)}" data-refs="{e(refs)}" data-groups="{e(grs)}" '
                             f'data-comment-label="通読：{e(dg.get("title"))} ¶{e(pid)}">{e(para.get("text"))}</p>')
            parts.append(head + f'<div class="reading"><div class="story" data-dg="{e(did)}">{"".join(paras)}</div>'
                         f'<div class="fig">{svg(P, did, dg)}{group_lists(P, did, fm)}{aside}</div></div></details>')
        else:
            wide = " wide" if dg.get("lanes") or float((dg.get("size") or [900])[0]) > 1100 else ""
            parts.append(head + f'<div class="dgwrap{wide}"><div>{svg(P, did, dg)}{group_lists(P, did, fm)}</div>{aside}</div></details>')
    if not parts:
        return ""
    default, _ = P.highlight_set()
    import diagram_audit
    nav = ('<p class="note">地図：' + "・".join(index) + '（名前を押すと、その地図が開く）</p>' + OV.legend(P)
           + '<style>details.dgsec>summary{cursor:pointer;padding:6px 0}details.dgsec{border-bottom:1px solid #d9dee4;margin-bottom:6px}</style>')
    return (f"<style>{CSS}\n{highlight_css(P)}</style>" + highlight_bar(P) + tag_bar(P) + legend + diagram_audit.body(P) + nav
            + f'<div class="dgroot" data-hl="{e(default or "")}">' + "".join(parts) + "</div>"
            + f'<script type="application/json" id="dg-data">{_script_json(inline_data(out, data))}</script>'
            + f'<script type="application/json" id="dg-focus">{_script_json(focus)}</script>'
            + PANEL_JS)
