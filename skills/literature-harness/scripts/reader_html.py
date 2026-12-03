# -*- coding: utf-8 -*-
"""The reader. One 通読 per 言いたいこと — the only page that changes with the point — and three
appendices that belong to the whole project, so each is written once:

  通読        the point, the sections it places (in an order the reader can change) and, where it helps, a
              figure. A section is a card that reads on its own, so any order reads.
  付録 A      全体マップ: every pathway figure, every compound, every statement with its records and what it
              says against what was done, and what is not yet said.
  付録 B      前提知識: every word the readings explain, rung by rung, each after the words it leans on, with
              a small drawing where the shape matters.
  付録 C      資料どうしの関係: every source with what it is, what it covers and what rests on it, and how the
              sources relate (the same data, citation, contradiction, the same compound or system).

The appendices mark what a reading used when opened from it (`?p=<point>`): the point's pages carry that
in their links. Built from the project; nothing is fetched."""
import html as H
import json
import math
import re

import diagram_svg
import lit
import prose
import sketch
import walk_html

def e(s):
    return H.escape("" if s is None else str(s))

CSS = """
.rdr{max-width:860px;margin:0 auto}
.rdr .say{font-family:"Noto Serif JP","Hiragino Mincho ProN",serif;font-size:20px;line-height:1.9}
.rdr .why{font-size:14.5px;line-height:1.95;margin-top:8px}
.pointcard{background:#fff;border:1px solid #d7a04a;border-left:5px solid #d7a04a;border-radius:8px;padding:14px 18px;margin:12px 0}
.view-nav{display:flex;gap:.4rem;margin:0 0 14px;flex-wrap:wrap;border-bottom:1px solid var(--line);padding-bottom:8px}
.view-nav a{color:var(--acc);padding:.25rem .8rem;border-radius:6px;text-decoration:none;font-size:14.5px}
.view-nav a[aria-current=page]{color:var(--ink);font-weight:700;background:#e9eef3}
details.against{background:#fff6f6;border:1px solid #e3c6c6;border-radius:8px;margin:10px 0;font-size:13px}
details.against>summary{cursor:pointer;padding:8px 14px;color:var(--bad);font-weight:600}
details.against>div{padding:0 14px 8px}
.against b{color:var(--bad)}
#secs{counter-reset:sec}
.rsec{counter-reset:st;margin:0 0 10px}
.rsec>h3.sec{font-size:17px;margin:28px 0 8px;border-bottom:1px solid var(--line);padding-bottom:5px;display:flex;gap:8px;align-items:baseline}
.rsec>h3.sec:before{counter-increment:sec;content:counter(sec) ". ";color:var(--mute)}
.rsec>h3.sec .mv{margin-left:auto;display:none;font-weight:400}
body.moving .rsec>h3.sec .mv{display:inline}
.mv button{font-size:12px;padding:0 6px;margin-left:2px;cursor:pointer}
.ordbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;font-size:13px;color:var(--mute);margin:10px 0 0}
.ordbar select,.ordbar button{font-size:13px}
.key{margin:14px 0 20px;counter-increment:st}
.key .lbl:before{content:"文 " counter(sec) "-" counter(st)}
.key .fx{border:1px solid var(--line);border-radius:8px;background:#fff;padding:4px}
.key .fx svg.dg{width:100%;height:auto}
.key .fx svg.dg .el,.key .fx svg.dg .node{opacity:.12}
.key .fx svg.dg .on{opacity:1}
.key .fx svg.dg .mk{display:none}.key .fx svg.dg .mk.on{display:inline}
.key .no{font-size:12.5px;color:var(--mute)}
.key .txt{font-family:"Noto Serif JP","Hiragino Mincho ProN",serif;font-size:16px;line-height:1.95;margin:4px 0}
.key .pt{font-size:13.5px;color:#444;background:#f7f9fb;border-left:3px solid var(--acc);padding:6px 10px;margin:6px 0}
.key .go{font-size:12px;color:var(--mute)}
table.corr{border-collapse:collapse;width:100%;font-size:12.5px;margin:4px 0 12px}
table.corr th,table.corr td{border-bottom:1px solid var(--line);padding:4px 6px;vertical-align:top;text-align:left}
table.corr td.k{white-space:nowrap;width:4em}
.k-proxy{color:#8a6d00}.k-choice{color:#1f5f8b}.k-outside{color:var(--bad);font-weight:600}.k-match{color:#2e7d32}
.srcmap svg{width:100%;height:auto;background:#fff;border:1px solid var(--line);border-radius:8px}
.srcmap .lg span{font-size:12px;margin-right:12px}
.rec{border-top:1px dotted var(--line);padding:5px 0;font-size:12.5px}
figure.dgb{margin:14px 0}
figure.dgb .fx{border:1px solid var(--line);border-radius:8px;background:#fff;padding:4px}
figure.dgb svg.dg{width:100%;height:auto}
figure.dgb figcaption{margin-top:4px}
.terms dt{font-weight:600;margin-top:12px}
.terms dd{margin:2px 0 0 0;font-size:13.5px;line-height:1.85;color:#333}
.terms dd.more{color:#444;background:#f7f9fb;border-left:3px solid var(--acc);padding:6px 10px;margin-top:4px}
.terms dd .skwrap{margin:4px 0}
.ap{max-width:1000px;margin:0 auto}
.ap .ent{border-top:1px solid var(--line);padding:10px 0}
.ap .ent .txt{font-family:"Noto Serif JP","Hiragino Mincho ProN",serif;font-size:15.5px;line-height:1.9}
.ap .ent .pt{font-size:13px;color:#444;background:#f7f9fb;border-left:3px solid var(--acc);padding:5px 10px;margin:5px 0}
.ap .uselink{font-size:12px;color:var(--mute)}
.ap .fx{border:1px solid var(--line);border-radius:8px;background:#fff;padding:4px;margin:6px 0}
.ap .fx svg.dg{width:100%;height:auto}
.ap .fx.hl svg.dg .el,.ap .fx.hl svg.dg .node{opacity:.22}
.ap .fx.hl svg.dg .on{opacity:1}
.ap .fx svg.dg .mk{display:none}.ap .fx svg.dg .mk.on{display:inline}
.used{box-shadow:inset 4px 0 0 #d7a04a;background:#fffdf6}
#usedbar{position:sticky;top:64px;z-index:4;background:#fff7e6;border:1px solid #e7c57a;border-radius:8px;padding:6px 12px;margin:0 0 12px;font-size:13px}
body.onlyused .ap [data-points]:not(.used){display:none}
.ap details.sec table{font-size:12.5px}
.chips span{display:inline-block;font-size:11.5px;border:1px solid var(--line);border-radius:9px;padding:0 7px;margin:1px 3px 1px 0;color:var(--mute)}
@media (max-width:600px){.rdr .say{font-size:17.5px}.view-nav a{padding:.25rem .55rem}}
""" + prose.CSS

KIND_ORDER = ["outside", "proxy", "choice", "match"]
TAB_LABELS = [("map", "通読（地図の順）"), ("reading", "通読"), ("extract", "通読（一部抜粋）"), ("a", "付録 A　全体マップ"),
              ("b", "付録 B　前提知識"), ("c", "付録 C　資料どうしの関係")]
SHOWN = ["reading", "extract", "a", "b", "c"]      # the tabs this project has (atlas_html.build sets it; "map" with an overview)
FILES = {"map": "reader.html", "extract": "extract.html", "a": "appendix-a.html", "b": "appendix-b.html", "c": "appendix-c.html"}


def tabs_of(P):
    """The reader's tabs this project has: 通読（地図の順） with a built overview, the readings and appendices with maps and
    statements."""
    return ((["map"] if any((d or {}).get("overview") for d in P.diagrams.values()) else [])
            + (["reading", "extract", "a", "b", "c"] if P.diagrams and P.claims else []))


def pq(pid):
    """`?p=<point>` when a reading is the source of the visit; nothing for an extract (it has no id)."""
    return f"?p={pid}" if pid else ""


def tabs(current, pid=None):
    """The row of views. On a reading it carries the point to the appendices (`?p=`); on an appendix the
    通読 link is set from `?p=` (and falls back to the list)."""
    q = f"?p={pid}" if pid else ""
    out = []
    for k, label in TAB_LABELS:
        if k not in SHOWN:
            continue
        if k == "reading" and "map" in SHOWN:
            label = "通読（言いたいことの順）"
        href = (f"point-{pid}.html" if pid else "reading.html") if k == "reading" else \
            FILES[k] + (q if k != "extract" else "")
        cur = ' aria-current="page"' if k == current else ""
        out.append(f'<a class="tab" id="tab-{k}" href="{href}"{cur}>{label}</a>')
    return f'<div class="view-nav" role="navigation" aria-label="読み方">{"".join(out)}</div>'



def focused_svg(P, did, refs):
    """The diagram drawn once, with only this statement's elements bright and the view cropped to them."""
    dg = P.diagrams.get(did) or {}
    svg = diagram_svg.svg(P, did, dg)
    for rid in refs:
        svg = re.sub(r'(<g class="[^"]*)("[^>]*data-el="' + re.escape(str(rid)) + r'")',
                     r"\1 on\2", svg)
    nodes = dg.get("nodes") or {}
    pts = [nodes[r]["xy"] for r in refs if r in nodes and isinstance(nodes[r].get("xy"), list)]
    if pts:
        pad = 130
        x1 = min(p[0] for p in pts) - pad; x2 = max(p[0] for p in pts) + pad
        y1 = min(p[1] for p in pts) - pad * 0.7; y2 = max(p[1] for p in pts) + pad * 0.7
        w, h = x2 - x1, y2 - y1
        if w / h < 1.7:                     # a tall crop would fill the page; widen it instead
            grow = (1.7 * h - w) / 2
            x1, w = x1 - grow, 1.7 * h
        svg = re.sub(r'viewBox="[^"]*"', f'viewBox="{x1:.0f} {y1:.0f} {w:.0f} {h:.0f}"', svg, count=1)
    return f'<div class="fx">{svg}</div>'




def figure_block(P, did, refs, title=None):
    dg = P.diagrams.get(did) or {}
    fig = focused_svg(P, did, refs) if refs else (
        f'<div class="fx">{diagram_svg.svg(P, did, dg)}</div>')
    cap = title or dg.get("title") or did
    return (f'<figure class="dgb" id="dg-{e(did)}">{fig}'
            f'<figcaption class="no">図　{e(cap)}　<code>{e(did)}</code></figcaption></figure>')




def role_label(P, key):
    return ((P.schema.get("role_labels") or {}).get(key) or key)




REL_COLOR = {"同じデータ": "#b02020", "食い違い": "#d97706", "関係": "#1f5f8b", "同じものを見ている": "#c9ced4", "引用": "#2e7d32", "同じ文献を引いている": "#7b5ea7"}


def source_edges(P, srcs):
    """How the sources relate: the same data reported twice, a stated relation between works, records
    that contradict each other, and sources that simply look at the same thing."""
    out = []
    for rid, r in P.records.items():
        o = P.records.get(r.get("same_data_as") or "")
        if o is not None and r.get("src") != o.get("src"):
            out.append((r["src"], o["src"], "同じデータ", rid))
    for rel in P.relations or []:
        if isinstance(rel, dict) and rel.get("from") in srcs and rel.get("to") in srcs:
            kind = ("引用" if rel.get("type") == "cites" else
                    "同じ文献を引いている" if "共通の参考文献" in str(rel.get("note")) else "関係")
            out.append((rel["from"], rel["to"], kind, rel.get("note") or lit.WORK_RELATIONS_JA.get(rel.get("type"), "")))
    for c in lit.conflicts(P):
        if c["kind"] != "direction":
            continue
        ss = sorted({P.records[i].get("src") for i in c["records"]} - {None})
        for a in range(len(ss)):
            for b in range(a + 1, len(ss)):
                out.append((ss[a], ss[b], "食い違い", str(c["key"])))
    sub = P.schema["subject"]
    by_item = {}
    for r in P.records.values():
        it = (r.get("about") or {}).get(sub)
        if it and r.get("src") in srcs:
            by_item.setdefault(it, set()).add(r["src"])
    pairs = {}
    for it, ss in by_item.items():
        ss = sorted(ss)
        for a in range(len(ss)):
            for b in range(a + 1, len(ss)):
                pairs.setdefault((ss[a], ss[b]), []).append(it)
    for (a, b), items in pairs.items():
        out.append((a, b, "同じものを見ている", "、".join(items[:3])))
    return [o for o in out if o[0] in srcs and o[1] in srcs and o[0] != o[1]]





def term_closure(P, ids):
    """Terms and, under each, the terms its short form leans on."""
    out, todo = [], [i for i in ids if i in P.terms]
    while todo:
        i = todo.pop(0)
        if i in out:
            continue
        out.append(i)
        todo += [u for u in (P.terms[i].get("uses") or []) if u in P.terms]
    return out


def section_raw(s):
    return "\n\n".join(str(i.get("text") or "") for i in s["read"]) + "\n" + str(s.get("note") or "")


def usage(P):
    """What each point uses, so that an appendix can mark it: its sections, statements (and where it
    places them), terms, sources and the parts of each diagram it lights."""
    steps = walk_html.walk_data(P)
    out = {}
    for pid, pt in P.points.items():
        secs = lit.point_sections(P, pt)
        place, terms, srcs, refs = {}, set(), set(), {}
        head = "\n".join(str(v) for v in pt.secs.values())
        terms |= {m.group(1).strip() for m in lit.LINK_RE.finditer(head)}
        for s in secs:
            terms |= {m.group(1).strip() for m in lit.LINK_RE.finditer(section_raw(s))}
            for c in s["main"] + s["also"]:
                place.setdefault(c, (s["id"], c in s["main"]))
        for c in place:
            for rid in P.deps(c) or []:
                r = P.records.get(rid)
                if r and r.get("src"):
                    srcs.add(r["src"])
            st = steps.get(c) or {}
            if st.get("diagram"):
                refs.setdefault(st["diagram"], set()).update(st.get("refs") or [])
        out[pid] = {"sections": [s["id"] for s in secs], "place": place,
                    "terms": set(term_closure(P, [t for t in terms if t in P.terms])),
                    "sources": srcs, "refs": {d: sorted(v) for d, v in refs.items()}}
    return out


def plain_html(P, text):
    """Our own note as text with its [[links]] made plain: a statement links to its place in 付録 A, a
    word to its place in 付録 B, anything else shows what it was called."""
    def sub(m):
        i, shown_ = m.group(1).strip(), (m.group(2) or "").strip()
        if i in P.claims:
            return f'<a href="#a-{i}">{shown_ or i}</a>'
        if i in P.terms:
            return f'<a href="appendix-b.html#d-{i}">{shown_ or P.terms[i].get("title") or i}</a>'
        return shown_ or i
    return lit.LINK_RE.sub(lambda m: sub(re.match(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", m.group(0))),
                           e(str(text or "")))


def points_attr(U, key, ident):
    return " ".join(pid for pid, u in U.items() if ident in u[key])


def use_links(P, U, cid):
    """Where a statement is read: each reading that places it, at the statement if it is a key one and
    at its section otherwise."""
    out = []
    for pid, u in U.items():
        if cid in u["place"]:
            sid, main = u["place"][cid]
            anchor = f"key-{cid}" if main else f"sec-{sid}"
            title = shown((P.points[pid].secs.get("言いたいこと") or pid).strip().splitlines()[0]).split("。")[0]
            out.append(f'<a href="paper-{e(pid)}.html#{e(anchor)}">{e(title[:30])}</a>')
    return out


# ------------------------------------------------------------------ the reading

def key_block(P, cid, steps, pid):
    c = P.claims[cid]
    d = steps.get(cid) or {}
    fig = focused_svg(P, d["diagram"], d["refs"]) if d.get("diagram") and d.get("refs") else ""
    point = c.secs.get("要点") or c.secs.get("Point") or ""
    return (f'<div class="key" id="key-{e(cid)}">{fig}'
            f'<div class="no"><span class="lbl"></span>　<span class="chip">{lit.CLASS_JA[lit.classify(P, c.fm)]}</span>{lit.review_chip(P, cid)}'
            f' <code>{e(cid)}</code></div>'
            f'<div class="txt">{e(c.secs.get("文") or c.secs.get("Statement"))}</div>'
            + (f'<div class="pt">要点：{e(point)}</div>' if point else "")
            + f'<div class="go"><a href="appendix-a.html{pq(pid)}#a-{e(cid)}">付録 A で記録と対応を見る</a></div></div>')


def read_block(P, s, steps, pid, mains, block=None):
    """A section read in the order it was written: our text, the statements where they are needed, and
    the figures we have just put into words."""
    def href(i):
        return f"#key-{i}" if i in mains else f"appendix-a.html{pq(pid)}#a-{i}"
    block = block or key_block
    out = []
    if not s["read"]:                    # a section that only lists its statements shows the key ones
        out += [block(P, c, steps, pid) for c in s["main"] if c in P.claims]
    for it in s["read"]:
        if it.get("text"):
            out.append(prose.html(P, it["text"], set(P.claims), href=href))
        if it.get("diagram"):
            out.append(figure_block(P, it["diagram"], list(it.get("refs") or []), it.get("title")))
        if it.get("term") and it["term"] in P.terms:
            out.append(f'<p class="pr">{prose.term_html(P, it["term"])}</p>')
        if it.get("claim") and it["claim"] in P.claims:
            out.append(block(P, it["claim"], steps, pid))
    if s.get("note"):
        out.append(f'<div class="why note">{prose.html(P, s["note"], set(P.claims), href=href)}</div>')
    return "".join(out)


def against_items(P, pid, says):
    """What shows the opposite of this reading's statements under the same conditions: records the
    statements list as against, and statements whose records point the other way for the same subject,
    system and readout. Returns (count, list items)."""
    pt = P.points.get(pid) if pid else None
    recs, others = [], []
    for cid in says:
        r, o = lit.against_of(P, cid)
        recs += r
        others += [x for x in o if x not in says]
    for cid in (pt.get("against", []) if pt is not None else []) or []:
        if cid in P.claims and cid not in others:
            others.append(cid)
    dl = P.schema.get("direction_labels") or {}
    bits = "".join(
        f'<li>{e(src_label(P, P.records[r].get("src")))}（{e(P.records[r].get("loc"))}）：'
        f'{e(dl.get(P.records[r].get("direction"), P.records[r].get("direction")))}'
        f'（{e(str(P.records[r].get("value_text") or "")[:90])}） <code class="note">{e(r)}</code></li>'
        for r in dict.fromkeys(recs))
    rest = list(dict.fromkeys(others))
    bits += "".join(f'<li>{e(P.claims[o].secs.get("文") or o)} '
                    f'<a class="note" href="appendix-a.html{pq(pid)}#a-{e(o)}">{e(o)}</a></li>' for o in rest[:8])
    if len(rest) > 8:
        bits += f'<li class="note">ほか {len(rest) - 8} 件</li>'
    return len(set(recs)) + len(set(others)), bits


NO_AGAINST = "同じ条件（同じ対象・系・読み出し）で、逆の向きを示した記録は、この調べものにはない。"


def against_block(P, pid, says, href):
    """For the working page: a folded line above the sections, only when there is something in it."""
    n, bits = against_items(P, pid, says)
    if not n:
        return ""
    return (f'<details class="against"><summary>この言い分と食い違う結果　{n} 件</summary><div><ul>{bits}</ul>'
            '同じ条件で逆の向きを示した記録と文。</div></details>')


def outside_block(P, pid, says):
    """What this reading does not say outright: every row that is not 一致, by type, with a few of them
    and a link to each statement's own table."""
    rows = lit.outside_rows(P, says)
    if not rows:
        return ""
    groups = {}
    for row in rows:
        groups.setdefault(row["kind"], []).append(row)
    parts = ['<h3 class="sec" style="margin-top:34px">この通読で言い切れていないこと</h3>'
             f'<p class="note">文と実験のあいだで一致しない行が {len(rows)} 行ある。型ごとに数えて、'
             '文ごとの全部は付録 A にある。</p>']
    for kind in KIND_ORDER:
        rs = groups.get(kind) or []
        if not rs:
            continue
        seen = {}
        for row in rs:
            seen.setdefault((row["says"], row["did"]), []).append(row)
        lis = []
        for (says_, did), v in list(seen.items())[:6]:
            claims = sorted({x["claim"] for x in v})
            lis.append(f'<li>{e(role_label(P, says_))} → {e(did)}'
                       + (f' <span class="note">×{len(v)}</span>' if len(v) > 1 else "")
                       + ' <span class="note">'
                       + "・".join(f'<a href="appendix-a.html{pq(pid)}#a-{e(c)}">{e(c)}</a>' for c in claims[:3])
                       + "</span></li>")
        more = f'<li class="note">ほか {len(seen) - 6} 種</li>' if len(seen) > 6 else ""
        parts.append(f'<p><b class="k-{kind}">{lit.ROW_JA[kind]}</b>（{len(seen)} 種）</p><ul>{"".join(lis)}{more}</ul>')
    return "".join(parts)


READ_JS = """<script>
(function(){
var box=document.getElementById('secs');if(!box)return;
var ORD=JSON.parse(document.getElementById('orders').textContent);
function nodes(){var o={};box.querySelectorAll(':scope>.rsec').forEach(function(n){o[n.dataset.sec]=n;});return o;}
function apply(ids){var n=nodes(),all=Object.keys(n);
  ids.forEach(function(i){if(n[i])box.appendChild(n[i]);});
  all.forEach(function(i){n[i].style.display=ids.indexOf(i)<0?'none':'';});}
function current(){var ids=[];box.querySelectorAll(':scope>.rsec').forEach(function(n){if(n.style.display!=='none')ids.push(n.dataset.sec);});return ids;}
var sel=document.getElementById('ord');
var q=new URLSearchParams(location.search);
if(q.get('sections')){apply(q.get('sections').split(','));}
else if(q.get('order')&&ORD[q.get('order')]){apply(ORD[q.get('order')]);if(sel)sel.value=q.get('order');}
if(sel)sel.addEventListener('change',function(){apply(ORD[sel.value]);});
var mv=document.getElementById('mvbtn');
if(mv)mv.addEventListener('click',function(){document.body.classList.toggle('moving');
  mv.textContent=document.body.classList.contains('moving')?'並べ替えを終える':'節を並べ替える';});
box.addEventListener('click',function(ev){var b=ev.target.closest('button[data-mv]');if(!b)return;
  var s=b.closest('.rsec'),d=b.dataset.mv==='up'?s.previousElementSibling:s.nextElementSibling;
  while(d&&d.style.display==='none')d=b.dataset.mv==='up'?d.previousElementSibling:d.nextElementSibling;
  if(!d)return;if(b.dataset.mv==='up')box.insertBefore(s,d);else box.insertBefore(d,s);});
var cp=document.getElementById('cpbtn');
if(cp)cp.addEventListener('click',function(){var t='sections: ['+current().join(', ')+']';
  if(navigator.clipboard)navigator.clipboard.writeText(t);cp.textContent='コピーした：'+t;});
})();
</script>"""


def reading_page(P, pid):
    pt = P.points[pid]
    secs = lit.point_sections(P, pt)
    steps = walk_html.walk_data(P)
    says = [c for c in lit.point_claims(P, pid) if c in P.claims]
    mains = {c for s in secs for c in s["main"]}
    head_href = (lambda i: f"#key-{i}" if i in mains else f"appendix-a.html{pq(pid)}#a-{i}")
    say = prose.html(P, pt.secs.get("言いたいこと") or pt.secs.get("Point"), set(P.claims), href=head_href)
    why = pt.secs.get("なぜそう言えるか")
    fig = pt.get("figure")
    fig_html = (figure_block(P, fig["diagram"], list(fig.get("refs") or []), fig.get("title"))
                if isinstance(fig, dict) and fig.get("diagram") in P.diagrams else "")
    orders = {"全部": [s["id"] for s in secs]}
    orders.update(lit.point_orders(pt))
    opts = "".join(f'<option value="{e(k)}">{e(k)}（{len(v)} 節）</option>' for k, v in orders.items())
    bar = (f'<div class="ordbar">並び：<select id="ord">{opts}</select>'
           '<button id="mvbtn" type="button">節を並べ替える</button>'
           '<button id="cpbtn" type="button">いまの並びをコピー</button>'
           '<span>節は単独で読めるので、どの順でも通じる。</span></div>') if len(secs) > 1 else ""
    blocks = []
    for s in secs:
        mv = ('<span class="mv"><button type="button" data-mv="up">↑</button>'
              '<button type="button" data-mv="down">↓</button></span>')
        blocks.append(f'<section class="rsec" data-sec="{e(s["id"])}" id="sec-{e(s["id"])}">'
                      f'<h3 class="sec">{e(s["title"] or s["id"])}{mv}</h3>'
                      + read_block(P, s, steps, pid, mains) + "</section>")
    note = pt.secs.get("注")
    foot = (f'<div class="why note" style="margin-top:20px"><b>この言い分の範囲</b><br>'
            f'{prose.html(P, note, set(P.claims), href=head_href)}</div>') if note else ""
    body = (f'<div class="rdr">{tabs("reading", pid)}'
            f'<div class="point"><div class="say">{say}</div>'
            + (f'<div class="why">{prose.html(P, why, set(P.claims), href=head_href)}</div>' if why else "")
            + f'<p class="note"><code>{e(pid)}</code>　引いた文 {len(says)} 件・節 {len(secs)} 個　'
              f'<a href="paper-{e(pid)}.html">通読だけで読む</a></p></div>'
            + against_block(P, pid, says, head_href) + fig_html + bar
            + f'<div id="secs">{"".join(blocks)}</div>' + foot + outside_block(P, pid, says) + "</div>"
            + f'<script type="application/json" id="orders">{json.dumps(orders, ensure_ascii=False)}</script>'
            + READ_JS)
    # the long forms of the words live in the appendix: the links carry this reading with them
    return body.replace('href="appendix-b.html#', f'href="appendix-b.html{pq(pid)}#')


def body(P, pid):
    """The reading of one point as a fragment (the page adds the header)."""
    return f"<style>{CSS}</style>" + reading_page(P, pid)


def reading_index(P):
    rows = []
    for pid, pt in P.points.items():
        secs = lit.point_sections(P, pt)
        says = lit.point_claims(P, pid)
        first = (pt.secs.get("言いたいこと") or pid).strip().splitlines()[0]
        orders = ["全部"] + list(lit.point_orders(pt))
        ways = "　".join(
            f'<a href="paper-{e(pid)}.html' + ("" if k == "全部" else f"?order={e(k)}") + f'">{e(k)}</a>' for k in orders)
        rows.append(f'<li><b>{e(shown(first))}</b>'
                    f'<br>通読だけ読む：{ways}　<span class="note">／</span>　'
                    f'<a href="point-{e(pid)}.html">付録つきで読む</a>'
                    f'<br><span class="note">節 {len(secs)}・引いた文 {len(says)}・<code>{e(pid)}</code></span></li>')
    cards = []
    U = usage(P)
    for sid, c in P.sections.items():
        used = [pid for pid, u in U.items() if sid in u["sections"]]
        cards.append(f'<li><b>{e(c.get("title") or sid)}</b> <code class="note">{e(sid)}</code>'
                     f'<br><span class="note">使う通読：'
                     + ("、".join(f'<a href="paper-{e(p)}.html#sec-{e(sid)}">{e(p)}</a>' for p in used) or "まだどれにも置かれていない")
                     + "</span></li>")
    return (f"<style>{CSS}</style><div class=\"rdr\">{tabs('reading')}"
            '<h2>通読</h2><p class="note">言いたいことごとに、それを成り立たせる節を並べて読む。「通読だけ読む」は論文の形で、'
            '「付録つきで読む」は付録のタブと節の並べ替えが付く。同じ節が別の通読にも置かれ、順は名前をつけて選べる。</p>'
            f'<ul>{"".join(rows)}</ul><h3 class="sec">節の一覧</h3><ul>{"".join(cards)}</ul></div>')


def shown(text):
    return lit.shown_text(text)



# ------------------------------------------------------------------ the appendices

APPX_JS = """<script>
(function(){
var q=new URLSearchParams(location.search),p=q.get('p');
var P=JSON.parse(document.getElementById('pdata').textContent);
if(!p||!P.points[p])return;
document.querySelectorAll('a.tab').forEach(function(a){
  var h=a.getAttribute('href');
  if(h==='reading.html')a.setAttribute('href','point-'+p+'.html');
  else if(h.indexOf('?')<0&&h.indexOf('extract')!==0)a.setAttribute('href',h+'?p='+p);});
function mark(root){root.querySelectorAll('[data-points]').forEach(function(el){
  if((' '+el.dataset.points+' ').indexOf(' '+p+' ')>=0)el.classList.add('used');});}
mark(document);window.apxMark=mark;var n=(P.counts||{})[p];if(n===undefined)n=document.querySelectorAll('.used').length;
var bar=document.getElementById('usedbar');
if(bar){bar.hidden=false;bar.innerHTML='<b>'+P.points[p]+'</b> が使ったものに色を付けた（'+n+' 件）　<a href="paper-'+p+'.html">通読だけで読む</a>　<label><input type="checkbox" id="onlyused"> 使ったものだけ見る</label>';
  document.getElementById('onlyused').addEventListener('change',function(){document.body.classList.toggle('onlyused',this.checked);});}
var R=P.refs[p]||{};Object.keys(R).forEach(function(d){
  var box=document.querySelector('.fx[data-dg="'+d+'"]');if(!box)return;box.classList.add('hl');
  R[d].forEach(function(r){box.querySelectorAll('[data-el="'+r+'"]').forEach(function(g){g.classList.add('on');});});});
})();
</script>"""


LAZY_APX_JS = """<script>
(function(){
var M=JSON.parse(document.getElementById('lzmap').textContent);window.APL=window.APL||{};
function load(d,cb){var b=d.querySelector('.lzbody');if(!b||b.dataset.done)return cb&&cb();
 if(b.dataset.busy){b._q.push(cb);return;}b.dataset.busy=1;b._q=[cb];
 var s=document.createElement('script');s.src='@SUB@/'+d.id+'.js';
 s.onload=function(){b.innerHTML=window.APL[d.id]||'';delete window.APL[d.id];b.dataset.done=1;if(window.apxMark)window.apxMark(b);if(window.apkApply)window.apkApply(b);b._q.forEach(function(f){if(f)f();});};
 s.onerror=function(){b.innerHTML='<p class="note">読み込めなかった：@SUB@/'+d.id+'.js（このページと同じ場所に置く）。</p>';b.dataset.busy='';};
 document.head.appendChild(s);}
[].forEach.call(document.querySelectorAll('details.lz'),function(d){d.addEventListener('toggle',function(){if(d.open)load(d);});});
function go(){var id=decodeURIComponent(location.hash.slice(1));if(!id||document.getElementById(id)||!M[id])return;
 var d=document.getElementById(M[id]);d.open=true;load(d,function(){var t=document.getElementById(id);if(t)t.scrollIntoView();});}
window.addEventListener('hashchange',go);go();
})();
</script>"""


def lazy_section(html, sink, ident=None):
    """A section that starts with its own <h2> (the survey's): when it is larger than LAZY_MIN it becomes a closed fold
    whose body is kept in `sink` (read when opened); otherwise it is returned as it is."""
    m = re.match(r'<h2(?: id="([^"]+)")?>(.*?)</h2>', html, re.S)
    if sink is None or not m or len(html) <= LAZY_MIN:
        return html
    ident = ident or m.group(1)
    if not ident:
        return html
    sink[ident] = html[m.end():]
    return (f'<details class="sec lz" id="{e(ident)}"><summary>{m.group(2)}</summary>'
            f'<div class="lzbody"><p class="note">開くと読み込む。</p></div></details>')


def lazy_page_scripts(sink, out, sub):
    """The map of anchors and the script that reads the bodies, for a page whose sections are in `sink`."""
    if not sink:
        return ""
    where = lazy_files(sink, out, sub)
    return (f'<script type="application/json" id="lzmap">{json.dumps(where, ensure_ascii=False)}</script>'
            + LAZY_APX_JS.replace("@SUB@", sub))


def lazy_files(sink, out, sub="ap"):
    """Write the bodies kept in `sink` as scripts under out/<sub>/; return {anchor id: section id}."""
    d = out / sub
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.js"):
        f.unlink()
    where = {}
    for ident, html in sink.items():
        (d / f"{ident}.js").write_text("window.APL=window.APL||{};window.APL[" + json.dumps(ident) + "]=" + json.dumps(html, ensure_ascii=False) + ";", encoding="utf-8")
        for m in re.finditer(r'\bid="([^"]+)"', html):
            where.setdefault(m.group(1), ident)
    return where


def appendix_page(P, current, inner, U, sink=None, out=None):
    data = {"points": {pid: shown((P.points[pid].secs.get("言いたいこと") or pid).strip().splitlines()[0]).split("。")[0][:30]
                       for pid in P.points},
            "refs": {pid: u["refs"] for pid, u in U.items()}}
    lazy = ""
    if sink:
        every = inner + "".join(sink.values())     # the count of what a reading used covers what is not read yet
        data["counts"] = {pid: sum(1 for m in re.finditer(r'data-points="([^"]*)"', every) if f" {pid} " in f" {m.group(1)} ")
                          for pid in P.points}
        where = lazy_files(sink, out)
        lazy = (f'<script type="application/json" id="lzmap">{json.dumps(where, ensure_ascii=False)}</script>' + LAZY_APX_JS.replace("@SUB@", "ap"))
    return (f"<style>{CSS}</style><div class=\"ap\">{tabs(current)}"
            '<div id="usedbar" hidden></div>' + inner
            + f'</div><script type="application/json" id="pdata">{json.dumps(data, ensure_ascii=False)}</script>'
            + APPX_JS + lazy)


LAZY_MIN = 200_000     # a closed section larger than this many characters is read when opened, not with the page


def fold(title, inner, open_=False, ident="", sink=None):
    """A section that folds. With `sink` (a dict) and an id, a closed section keeps its body in the sink and the
    page holds a placeholder: the body is a script written beside the page (`ap/<id>.js`), read when it is opened
    or when a link points into it."""
    if sink is not None and ident and not open_ and len(inner) > LAZY_MIN:
        sink[ident] = inner
        return (f'<details class="sec lz" id="{e(ident)}"><summary>{title}</summary>'
                f'<div class="lzbody"><p class="note">開くと読み込む。</p></div></details>')
    return (f'<details class="sec"{" open" if open_ else ""}{f" id={chr(34)}{e(ident)}{chr(34)}" if ident else ""}>'
            f'<summary>{title}</summary>{inner}</details>')


def corr_table(P, cid):
    rows = lit.correspondence(P, cid)
    grouped = {}
    for r in rows:
        grouped.setdefault((r["says"], r["did"], r["kind"], r["note"]), []).append(r)
    if not grouped:
        return ""
    trs = "".join(
        f'<tr><td>{e(role_label(P, k[0]))}</td><td>{e(k[1])}</td>'
        f'<td class="k k-{k[2]}">{lit.ROW_JA.get(k[2], k[2])}</td><td class="note">{e(k[3])}'
        + (f' ×{len(v)}' if len(v) > 1 else "") + "</td></tr>" for k, v in grouped.items())
    return ('<table class="corr"><tr><th>言っていること</th><th>実際にやったこと</th><th>型</th><th></th></tr>'
            + trs + "</table>")


def record_rows(P, cid):
    dl = P.schema.get("direction_labels") or {}
    out = []
    for rid in P.deps(cid) or []:
        r = P.records.get(rid)
        if not r:
            continue
        s = P.sources.get(r.get("src")) or {}
        cond = "、".join(f"{k}={v}" for k, v in (r.get("conditions") or {}).items())
        val = r.get("value_text") or (f'{r.get("value")} {r.get("unit") or ""}' if r.get("value") is not None
                                      and not isinstance(r.get("value"), (dict, list)) else "")
        out.append(f'<div class="rec"><b>{e(s.get("title") or r.get("src"))}</b> '
                   f'<span class="note">{e(r.get("loc"))}</span>'
                   + (f'　向き：<b>{e(dl.get(r.get("direction"), r.get("direction")))}</b>' if r.get("direction") else "")
                   + (f'　{e(val)}' if val else "")
                   + (f'<br><span class="note">条件：{e(cond)}</span>' if cond else "")
                   + f' <code class="note">{e(rid)}</code></div>')
    return "".join(out)


def claim_entry(P, cid, U):
    c = P.claims[cid]
    note = c.secs.get("注") or c.secs.get("Note")
    point = c.secs.get("要点") or c.secs.get("Point")
    scope = "、".join(f"{k}={v if not isinstance(v, list) else '・'.join(map(str, v))}"
                     for k, v in (c.get("scope") or {}).items())
    recs, others = lit.against_of(P, cid)
    nulls = lit.null_of(P, cid)
    against = ""
    if recs or others:
        against = ('<p class="note"><b class="bad">食い違う結果</b>：'
                   + "、".join(f"<code>{e(r)}</code>" for r in recs)
                   + ("、" if recs and others else "")
                   + "、".join(f'<a href="#a-{e(o)}">{e(o)}</a>' for o in others) + "</p>")
    if nulls:
        against += ('<p class="note"><b>変わらなかった結果</b>（この文が言い切れる範囲の端）：'
                    + "、".join(f"<code>{e(r)}</code>" for r in nulls) + "</p>")
    uses = use_links(P, U, cid)
    its = " ".join(str(x) for x in ((c.get("scope") or {}).get(P.schema["subject"]) or []))
    return (f'<div class="ent" id="a-{e(cid)}" data-points="{e(points_attr(U, "place", cid))}" data-items="{e(its)}">'
            f'<div class="txt">{e(c.secs.get("文") or c.secs.get("Statement") or cid)}</div>'
            + (f'<div class="pt">要点：{e(point)}</div>' if point else "")
            + f'<p class="note"><span class="chip">{lit.CLASS_JA[lit.classify(P, c.fm)]}</span>{lit.review_chip(P, cid)} '
              f'<code>{e(cid)}</code>　{e(scope)}</p>'
            + (f'<p class="note">{plain_html(P, note)}</p>' if note else "") + against
            + f'<p class="uselink">使う通読：{"、".join(uses) if uses else "どの通読にも使われていない"}</p>'
            + record_rows(P, cid) + corr_table(P, cid) + "</div>")


def appendix_a(P, U, sink=None):
    import survey_html
    steps = walk_html.walk_data(P)
    parts = ['<h2>付録 A　全体マップ</h2><p class="note">この調べものが持っているものを全部。通読から開くと、その通読が使ったものに色が付く。'
             '折りたたみは節の単位まで。</p>']
    import diagram_svg, picker
    bar_html, bar_js = picker.bar(P)
    if bar_html:
        parts.append(f"<style>{diagram_svg.DYN_CSS}</style>" + bar_html + diagram_svg.PLACE_JS)
    import pathway_clusters as PC
    cl_html, cl_data = PC.sections(P, "appendix")
    if cl_html:
        parts.append('<p id="pwcap" class="note"></p>')
    # A.1 every pathway figure
    import overview_map as OV
    figs, index = [], []
    for k, (did, dg) in enumerate(P.diagrams.items()):       # one fold a map (the first open), its list of statements folded inside it
        using = [cid for cid, st in steps.items() if st.get("diagram") == did]
        title = dg.get("title") or did
        index.append(f'<a href="#dg-{e(did)}">{e(title)}</a>')
        figs.append(f'<details class="dgf" id="dg-{e(did)}"{" open" if k == 0 else ""}><summary>{e(title)} '
                    f'<span class="note">（箱 {len(dg.get("nodes") or {})}・線 {len(dg.get("edges") or [])}）</span> <code class="note">{e(did)}</code>{OV.button(P, did)}</summary>'
                    f'<div class="fx" data-dg="{e(did)}">{diagram_svg.svg(P, did, dg, dynamic=bool(bar_html))}</div>'
                    f'<details class="uses"><summary class="note">この図に載る文（{len(using)}）</summary><p class="uselink">'
                    + ("、".join(f'<a href="#a-{e(c)}">{e(c)}</a>' for c in using) or "なし") + '</p></details>'
                    f'<p class="note"><a href="diagrams.html#dg-{e(did)}">要素を押して記録を見る</a></p></details>')
    css = ('<style>details.dgf{border:1px solid var(--line,#d9dee4);border-radius:8px;margin:8px 0;padding:0 10px;background:#fff}'
           'details.dgf>summary{cursor:pointer;padding:8px 0;font-weight:600}</style>')
    parts.append(fold(f"A.1　経路図（{len(P.diagrams)} 枚）", css + '<p class="note">地図：' + "・".join(index)
                      + '（名前を押すと、その地図が開く）</p>' + OV.legend(P) + "".join(figs), True, "a-maps"))
    # A.2 every item
    items = survey_html.items_section(P).replace("<h2 ", "<h4 ").replace("</h2>", "</h4>")
    matrix = survey_html.matrix_section(P).replace("<h2 ", "<h4 ").replace("</h2>", "</h4>")
    parts.append(survey_html.FILTER_JS)
    parts.append(fold(f"A.2　{e(role_label(P, P.schema['subject']))}を全部（{len(P.items or [])} 件）と、記録の表",
                      items + matrix, False, "a-items", sink))
    # A.3 every statement, by target
    groups = {}
    for cid, c in P.claims.items():
        t = (c.get("scope") or {}).get("target")
        t = (t[0] if isinstance(t, list) and t else t) or "（標的を言っていない）"
        groups.setdefault(str(t), []).append(cid)
    body = "".join(f'<h4>{e(t)} <span class="note">（{len(ids)} 件）</span></h4>'
                   + "".join(claim_entry(P, cid, U) for cid in ids) for t, ids in sorted(groups.items()))
    parts.append(fold(f"A.3　まとめの文を全部（{len(P.claims)} 件）：記録・向き・条件と、言っていることとやったことの対応",
                      body, False, "a-claims", sink))
    # A.4 what is not yet said
    gaps = [cid for cid, c in P.claims.items() if c.kind == "gap"]
    loose = [cid for cid, st in steps.items() if not st.get("diagram") or not st.get("refs")]
    unused = [cid for cid in P.claims if not any(cid in u["place"] for u in U.values())]
    li = lambda ids: "、".join(f'<a href="#a-{e(c)}">{e(c)}</a>' for c in ids) or "なし"
    notyet = (f'<p>空白の文（探して見つからなかったもの）：{li(gaps)}</p>'
              f'<p>どの図にも載っていない文：{li(loose)}</p>'
              f'<p>どの通読にも使われていない文：{li(unused)}</p>'
              + survey_html.queue_section(P).replace("<h2 ", "<h4 ").replace("</h2>", "</h4>")
              + survey_html.searches_section(P).replace("<h2 ", "<h4 ").replace("</h2>", "</h4>"))
    parts.append(fold("A.4　まだ言えていないこと・読む順・探し方の台帳", notyet, False, "a-gaps", sink))
    pw = pathway_section(P)
    if pw:
        parts.append(pw)
    if cl_html:
        parts.append(fold("A.6　経路の塊：あなたの表の群ごとに、標的が集まる pathway（「地図で光らせる」で A.1 の地図が光る）", cl_html, False, "a-clusters", sink))
        parts.append(PC.HL_CSS + f'<script type="application/json" id="pwdata">{json.dumps(cl_data, ensure_ascii=False)}</script>' + PC.SORT_JS + PC.HL_JS)
    parts.append(bar_js)
    return "".join(parts)


def pathway_section(P, top=60):
    """A.5: the pathways the statements' targets are in, with how many statements and which way their records go,
    split by whether the operation reduces or raises the target; a matrix of pathways by target genes; and a switch
    that hides the pathways named for a disease, a mutation or an immune cell."""
    import pathway_table as PT
    rows = PT.table(P, 2)
    if not rows:
        return ""
    ja = {"down": "下がる", "up": "上がる", "none": "変わらない", "mixed": "条件による"}
    lab = P.schema.get("direction_labels") or {}
    ja.update({k: v for k, v in lab.items() if k in ja})
    n_dis = sum(1 for r in rows if PT.is_disease(r["name"]))
    shown = rows[:top]
    head2 = "".join(f'<th colspan="3">{e(PT.OP_JA[op])}</th>' for op in PT.OPS) + '<th rowspan="2">操作が分からない</th>'
    head3 = "".join(f"<th>{e(ja[k])}</th>" for _ in PT.OPS for k in ("down", "up", "mixed"))
    trs = []
    for r in shown:
        det = ('<details><summary>' + f'{len(r["genes"])} 遺伝子・{len(r["claims"])} 件の文' + '</summary>'
               + '<p class="note">遺伝子：' + "、".join(e(g) for g in r["genes"]) + '</p><p>文：'
               + "、".join(f'<a href="#a-{e(c)}">{e(c)}</a>' for c in r["claims"]) + '</p></details>')
        dis = PT.is_disease(r["name"])
        cells = "".join(f'<td>{r["by_op"][op].get(k, 0)}</td>' for op in PT.OPS for k in ("down", "up", "mixed"))
        trs.append(f'<tr class="pwr{" pwd" if dis else ""}"><td><a href="https://reactome.org/content/detail/{e(r["id"])}" target="_blank" rel="noopener">{e(r["name"])}</a>'
                   + (' <span class="chip">疾患・変異・免疫</span>' if dis else "")
                   + f'<br><span class="note"><code>{e(r["id"])}</code></span></td><td>{len(r["genes"])}</td><td>{len(r["claims"])}</td>'
                   + cells + f'<td>{r["op_unknown"]}</td><td>{det}</td></tr>')
    note = ('<p class="note">まとめの文が名指す標的を遺伝子にして、Reactome（データは CC0）の Pathway に当てた数え上げ。'
            '遺伝子は多くの Pathway に入るので、Pathway の主張ではなく、この調べものが持っているものの集計。'
            '向きは、その文の記録が測った読み出し（分化）が下がったか上がったか。操作が止める側か増やす側かは、'
            '介入の名前と、売り手と ChEMBL の説明から機械的に分けた（分からないものは右端）。'
            '同じ文が、遺伝子の入る複数の Pathway に数えられる。</p>')
    sw = (f'<p><label><input type="checkbox" id="pwhide" checked> 疾患・変異・免疫の名前の Pathway（{n_dis} 本）を隠す</label></p>')
    sw_js = ('<script>(function(){var c=document.getElementById("pwhide");if(!c)return;function f(){document.querySelectorAll("tr.pwd").forEach'
             '(function(r){r.hidden=c.checked})}c.addEventListener("change",f);f()})();</script>')
    mat = PT.matrix_svg(P, rows)
    matrix = ('<h4>Pathway と標的遺伝子</h4><p class="note">縦が Pathway（疾患・変異・免疫の名前のものを除く上位）、横が文の標的の遺伝子。'
              '色は、その遺伝子についての文の向き（赤：下がる、青：上がる、灰：条件による、薄い灰：変わらない）。</p>'
              f'<div style="overflow-x:auto">{mat}</div>') if mat else ""
    table = (f'<div class="tw" style="overflow-x:auto"><table class="t"><tr><th rowspan="2">Pathway</th><th rowspan="2">遺伝子</th>'
             f'<th rowspan="2">文</th>{head2}<th rowspan="2">中身</th></tr><tr>{head3}</tr>' + "".join(trs) + "</table></div>")
    return fold(f"A.5　Pathway ごとの文の集計（{len(rows)} 本のうち上位 {min(top, len(rows))}）", note + matrix + sw + table + sw_js, False, "a-pathways")


def term_entry(P, tid, U):
    t = P.terms[tid]
    srcs = [x for x in list(t.get("sources") or []) + ([t.get("src")] if t.get("src") else [])]
    where = "、".join((P.sources.get(x) or {}).get("title") or
                     ((P.sources.get((P.records.get(x) or {}).get("src")) or {}).get("title") or x) for x in srcs)
    uses = [u for u in (t.get("uses") or []) if u in P.terms]
    fig = sketch.figure(t.get("sketch"), P.stencils, t.get("caption"), aria=str(t.get("title") or tid)) \
        if t.get("sketch") else ""
    return (f'<div id="d-{e(tid)}" class="ent" data-points="{e(points_attr(U, "terms", tid))}">'
            f'<dt>{e(t.get("title") or tid)}'
            + (' <span class="chip">共有</span>' if tid in P.shared_terms else "") + '</dt>'
            + (f"<dd>{fig}</dd>" if fig else "")
            + f'<dd>{e(t.secs.get("説明") or "")}</dd>'
            + (f'<dd class="more"><b>くわしく</b>　{e(t.secs.get("もっと言うと"))}</dd>' if t.secs.get("もっと言うと") else "")
            + (f'<dd class="note">この説明で使っている語：'
               + "、".join(f'<a href="#d-{e(u)}">{e(P.terms[u].get("title") or u)}</a>' for u in uses) + "</dd>" if uses else "")
            + (f'<dd class="note">読んだ先：{e(where)}</dd>' if where else "")
            + '</div>')


def appendix_b(P, U):
    ids = lit.term_order(P, list(P.terms))
    known = lit.assumed(P)
    parts = ['<h2>付録 B　前提知識</h2><p class="note">どの通読でも要る語を全部。段ごとに、説明が使う語を先に並べてある。'
             '上から読めば、まだ説明していない語は出てこない。通読から開くと、その通読が使った語に色が付く。</p>']
    for level in lit.levels(P):
        lv = [t for t in ids if lit.term_level(P, P.terms[t]) == level]
        if not lv:
            continue
        parts.append(fold(f'{e(level)}<span class="note">（{len(lv)} 語）</span>',
                          f'<dl class="terms">{"".join(term_entry(P, t, U) for t in lv)}</dl>',
                          level not in known, f"b-{level}"))
    return "".join(parts)


def src_label(P, sid):
    c = P.sources.get(sid)
    if c is None:
        return sid
    a = c.get("authors") or []
    first = str(a[0]).split(",")[0] if a else (str(c.get("title") or sid))[:14]
    return first + (f" {c.get('year')}" if c.get("year") else "")


def item_name(P, v):
    it = P.item(v) if isinstance(v, str) else None
    return (it or {}).get("name") or v


def source_entry(P, sid, stats, claims_of, U):
    s = P.sources[sid]
    st = stats.get(sid) or {"n": 0}
    ids = " ".join(f'<a href="https://doi.org/{e(s.get("doi"))}">doi:{e(s.get("doi"))}</a>' if k == "doi" and s.get("doi")
                   else f'pmid:{e(s.get("pmid"))}' if k == "pmid" and s.get("pmid") else "" for k in ("doi", "pmid"))
    cover = "".join(
        f'<p class="note">{e(role_label(P, role))}：'
        + "、".join(f"{e(item_name(P, k))}（{n}）" for k, n in st.get(role, [])[:8]) + "</p>"
        for role in P.schema["key"] if st.get(role))
    cl = claims_of.get(sid) or []
    rel = [x for x in st.get("rel", [])]
    return (f'<div class="ent" id="c-{e(sid)}" data-points="{e(points_attr(U, "sources", sid))}">'
            f'<h4>{e(s.get("title") or sid)}</h4>'
            f'<p class="note">{e("、".join(map(str, (s.get("authors") or [])[:4])))}'
            + (f' ほか' if len(s.get("authors") or []) > 4 else "")
            + f'　{e(s.get("journal") or "")} {e(s.get("year") or "")}　{ids}　<code>{e(sid)}</code></p>'
            + f'<p>{e(s.secs.get("この資料は") or "（この資料が何かの説明がまだない）")}</p>'
            + f'<p class="note">記録 {st.get("n", 0)} 件・'
              f'読みの深さ：{e(lit.DEPTH_JA.get(P.depth(sid), P.depth(sid)))}・'
              f'利用条件：{e(s.get("license") or "—")}（<a href="{e(s.get("terms_url") or "#")}">条件の出どころ</a>、'
              f'確認 {e(s.get("checked") or "—")}）</p>'
            + cover
            + (f'<p class="uselink">この資料に支えられている文：'
               + "、".join(f'<a href="appendix-a.html#a-{e(c)}">{e(c)}</a>' for c in cl) + "</p>" if cl else "")
            + (f'<p class="uselink">関係：' + "；".join(rel) + "</p>" if rel else "")
            + "</div>")


def appendix_c(P, U):
    from collections import Counter
    papers = [s for s, c in P.sources.items() if c.get("type") == "paper"]
    others = [s for s in P.sources if s not in papers]
    stats = {}
    for r in P.live_records().values():
        sid = r.get("src")
        d = stats.setdefault(sid, {"n": 0})
        d["n"] += 1
        for role in P.schema["key"]:
            v = (r.get("about") or {}).get(role)
            if v:
                d.setdefault("_" + role, Counter())[str(v)] += 1
    for sid, d in stats.items():
        for role in P.schema["key"]:
            c = d.pop("_" + role, None)
            if c:
                d[role] = c.most_common()
    claims_of = {}
    for cid in P.claims:
        for rid in P.deps(cid) or []:
            r = P.records.get(rid)
            if r and r.get("src"):
                claims_of.setdefault(r["src"], [])
                if cid not in claims_of[r["src"]]:
                    claims_of[r["src"]].append(cid)
    edges = source_edges(P, set(papers))
    merged = {}
    for a, b, kind, why in edges:
        for x, y in ((a, b), (b, a)):
            merged.setdefault((x, y, kind), []).append(str(why))
    for (x, y, kind), whys in merged.items():
        uniq = list(dict.fromkeys(whys))
        shown_why = "、".join(item_name(P, w) for w in uniq[:3]) + (f" ほか {len(uniq) - 3} 件" if len(uniq) > 3 else "")
        stats.setdefault(x, {"n": 0}).setdefault("rel", []).append(
            f'{e(kind)}：<a href="#c-{e(y)}">{e(src_label(P, y))}</a>（{e(shown_why[:90])}）')
    parts = ['<h2>付録 C　資料どうしの関係</h2><p class="note">この調べものが使った資料を全部。何の資料か、何を載せたか、'
             'どの文が支えられているか、資料どうしがどうつながるか。通読から開くと、その通読が使った資料に色が付く。</p>']
    parts.append(fold(f"C.1　論文（{len(papers)} 本）", "".join(source_entry(P, s, stats, claims_of, U) for s in papers),
                      True, "c-papers"))
    parts.append(fold(f"C.2　データベースと利用者の資料（{len(others)} 件）",
                      "".join(source_entry(P, s, stats, claims_of, U) for s in others), False, "c-others"))
    parts.append(fold("C.3　関係の図", relation_figure(P, papers, edges), True, "c-graph"))
    parts.append(fold(f"C.4　{lit.subject_label(P)}ごとに、どの論文が扱ったか", compound_table(P, papers), False, "c-compounds"))
    parts.append(fold("C.5　利用条件の一覧", license_table(P), False, "c-licences"))
    return "".join(parts)


def relation_figure(P, srcs, edges):
    n = len(srcs)
    if n < 2:
        return '<p class="note">資料が一つなので、関係の図はない。</p>'
    edges = [x for x in edges if x[0] in srcs and x[1] in srcs]
    rx, ry = max(250, 22 * n), max(140, 12 * n)
    cx, cy = rx + 170, ry + 70
    pos = {s: (cx + rx * math.cos(2 * math.pi * i / n - math.pi / 2),
               cy + ry * math.sin(2 * math.pi * i / n - math.pi / 2)) for i, s in enumerate(srcs)}
    out = [f'<svg viewBox="0 0 {2 * (rx + 170):.0f} {2 * (ry + 70):.0f}" role="img" aria-label="資料どうしの関係">']
    for a, b, kind, why in edges:
        (x1, y1), (x2, y2) = pos[a], pos[b]
        faint = kind == "同じものを見ている"
        out.append(f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" stroke="{REL_COLOR[kind]}" '
                   f'stroke-width="{1 if faint else 2.4}"' + (' stroke-dasharray="4 4"' if faint else "")
                   + f'><title>{e(kind)}：{e(why)}</title></line>')
    for s in srcs:
        x, y = pos[s]
        out.append(f'<a href="#c-{e(s)}"><circle cx="{x:.0f}" cy="{y:.0f}" r="7" fill="#fff" stroke="#1f5f8b" stroke-width="2">'
                   f'<title>{e((P.sources.get(s) or {}).get("title") or s)}</title></circle>'
                   f'<text x="{x:.0f}" y="{y - 12:.0f}" text-anchor="middle" style="font:11px sans-serif">{e(src_label(P, s))}</text></a>')
    out.append("</svg>")
    lg = "".join(f'<span style="color:{v}">— {e(k)}</span>' for k, v in REL_COLOR.items())
    counts = Counter_(edges)
    return (f'<div class="srcmap">{"".join(out)}<p class="lg note">{lg}</p>'
            f'<p class="note">線に触れると理由が出る。{counts}「同じデータ」が多ければ、独立した裏づけは見かけより少ない。</p></div>')


def Counter_(edges):
    from collections import Counter
    c = Counter(k for _a, _b, k, _w in edges)
    return "、".join(f"{k} {n} 本" for k, n in c.items()) + "。" if c else ""


def compound_table(P, papers):
    sub = P.schema["subject"]
    by = {}
    for r in P.live_records().values():
        v = (r.get("about") or {}).get(sub)
        if v and r.get("src") in papers:
            by.setdefault(str(v), {}).setdefault(r["src"], 0)
            by[str(v)][r["src"]] += 1
    rows = "".join(
        f'<tr><td>{e(P.item(v)["name"] if P.item(v) else v)}</td><td class="chips">'
        + "".join(f'<span><a href="#c-{e(s)}">{e(src_label(P, s))}</a>（{n}）</span>' for s, n in sorted(d.items()))
        + "</td></tr>" for v, d in sorted(by.items()))
    return (f'<p class="note">論文の記録に出てきた{e(role_label(P, sub))}（{len(by)} 件）。括弧は記録の数。</p>'
            f'<div class="scroll"><table><tr><th>{e(role_label(P, sub))}</th><th>扱った論文</th></tr>{rows}</table></div>')


def license_table(P):
    rows = "".join(
        f'<tr><td><b>{e(c.get("title") or s)}</b><br><code class="note">{e(s)}</code></td><td>{e(c.get("license"))}</td>'
        f'<td>{e(lit.DEPTH_JA.get(P.depth(s), P.depth(s)))}</td>'
        f'<td class="note"><a href="{e(c.get("terms_url") or "#")}">{e(c.get("terms_url"))}</a></td>'
        f'<td>{e(c.get("checked"))}</td></tr>' for s, c in P.sources.items())
    return ('<div class="scroll"><table class="corr"><tr><th>資料</th><th>利用条件</th><th>読みの深さ</th>'
            f'<th>条件の出どころ</th><th>確認日</th></tr>{rows}</table></div>')


# ------------------------------------------------------------------ the whole

def build(P, out, only=None):
    import atlas_html
    out.mkdir(parents=True, exist_ok=True)
    SHOWN[:] = tabs_of(P)
    title = (P.cfg.get("project") or {}).get("title") or "literature-harness"
    U = usage(P)
    pages = []

    def write(name, heading, inner):
        f = out / name
        f.write_text(atlas_html.page(heading, inner, title, reader=True), encoding="utf-8")
        pages.append(f)

    for pid, pt in P.points.items():
        if only and pid != only:
            continue
        first = shown((pt.secs.get("言いたいこと") or pid).strip().splitlines()[0])
        write(f"point-{pid}.html", first[:40], body(P, pid))
    import extract
    import paper_html
    pages += paper_html.build(P, out, only)
    if not only:
        pages += extract.build(P, out)
    write("reading.html", "通読", reading_index(P))
    if "map" not in SHOWN:                             # no overview: the reader opens on the list of readings
        write(FILES["map"], "通読", reading_index(P))
    sink = {}
    ap_a = appendix_a(P, U, sink)
    write(FILES["a"], "付録 A 全体マップ", appendix_page(P, "a", ap_a, U, sink, out))
    write(FILES["b"], "付録 B 前提知識", appendix_page(P, "b", appendix_b(P, U), U))
    write(FILES["c"], "付録 C 資料どうしの関係", appendix_page(P, "c", appendix_c(P, U), U))
    return pages
