# -*- coding: utf-8 -*-
"""A 言いたいこと read as a paper: only the reading, in the layout writing-harness, book-harness and
method-harness share for reading (large serif type, adjustable size and line length, light and dark,
a contents list, comments that carry the card id). No tabs and no controls: the point is the title, the
reason is the lead, the sections are the sections, a key statement is a card with its figure, and the
limits of the claim close it — what it does not say outright and what shows the opposite. Everything
that is not the reading is a small arrow into the appendices, and the appendices lead back.

The order of the sections is chosen from the list (`?order=name`, `?sections=a,b`). Built from the
project; nothing is fetched."""
import hashlib
import html as H
import json
import re
import sys
from pathlib import Path

import lit
import prose
import reader_html as R
import walk_html

e = R.e

CSS = """
:root{--acc:var(--link);--mute:var(--muted);--line:var(--rule);--ink:var(--fg);--bad:#a12a2a}
.pr{font-family:inherit;font-size:1em;line-height:inherit;margin:.7em 0}
.lead{font-size:1.02em;color:var(--muted);margin:.2em 0 1.6em}
#secs{counter-reset:sec}
.rsec{counter-reset:st}
.rsec>h2:before{counter-increment:sec;content:counter(sec) ". ";color:var(--muted)}
.card.key{counter-increment:st;margin:1.6em 0}
.card.key .lbl:before{content:"文 " counter(sec) "-" counter(st)}
.card.key header{font-weight:600;margin-bottom:.4em}
.card.key .txt{margin:.5em 0}
.card.key .pt{background:transparent;border-left:3px solid var(--accent);color:var(--fg);padding:.2em .8em;margin:.6em 0;font-size:.92em}
.card.key .fx{background:#fff}
.card.key .go,.tail .go{font-size:.8em;color:var(--muted)}
.card.key .chip{margin-left:.4em}
.tmd,.tm>input.tmck:checked~.tmd{background:var(--box)!important;color:var(--fg)}
figure.dgb .fx{background:#fff}
.tail ul{padding-left:1.2em}
.tail .k-outside{color:var(--bad)}
.quiet{color:var(--muted);font-size:.9em}
svg.dg text,svg.sk text{font-family:system-ui,-apple-system,"Hiragino Sans",sans-serif}
pre{background:var(--box);padding:.6em .9em;border-radius:4px;overflow:auto;font-size:.82em;line-height:1.6;white-space:pre-wrap}
#toc a{display:block;padding:.2em .6em}
""" + prose.CSS


def renderer():
    """The layout the other harnesses share, when this checkout has it."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
        from labo_tools.reading_page import render_reading_page
        return render_reading_page
    except Exception:   # noqa: BLE001  a standalone copy still reads
        return None


def plain_page(title, toc, body):
    return (f'<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>{title}</title><style>'
            ':root{--link:#1f5fa8;--muted:#76736d;--rule:#e2ddd3;--box:#f3f0e8;--accent:#8a5a00;--fg:#1d1d1f;--bg:#fbfaf7}'
            'body{margin:0;background:var(--bg);color:var(--fg);font:19px/1.95 "Noto Serif JP","Hiragino Mincho ProN",serif}'
            'main{max-width:36em;margin:0 auto;padding:2em 1em 30vh}h1{font-size:1.5em;line-height:1.5}'
            'h2{font-size:1.2em;border-bottom:1px solid var(--rule);margin:2.4em 0 1em}'
            '.card{margin:1.6em 0;padding:.6em 1em;border-left:4px solid var(--rule);background:var(--box);border-radius:4px}'
            '.cid{float:right;font:12px ui-monospace,monospace;color:var(--muted)}a{color:var(--link)}'
            f'</style></head><body><nav id="toc">{toc}</nav><main><h1>{title}</h1>{body}</main></body></html>')


def card(P, cid, steps, pid):
    """A key statement as a card: its figure, the statement, what does the work in it, and a way to its
    records. The number follows the order the sections are read in."""
    c = P.claims[cid]
    d = steps.get(cid) or {}
    fig = R.focused_svg(P, d["diagram"], d["refs"]) if d.get("diagram") and d.get("refs") else ""
    point = c.secs.get("要点") or c.secs.get("Point") or ""
    return (f'<div class="card key" id="key-{e(cid)}"><header><span class="kname"><span class="lbl"></span></span>'
            f'<span class="chip">{lit.CLASS_JA[lit.classify(P, c.fm)]}</span>{lit.review_chip(P, cid)}<span class="cid">{e(cid)}</span></header>'
            f'{fig}<div class="txt">{e(c.secs.get("文") or c.secs.get("Statement"))}</div>'
            + (f'<div class="pt">要点：{e(point)}</div>' if point else "")
            + f'<div class="go"><a href="appendix-a.html{R.pq(pid)}#a-{e(cid)}">↗ 記録と、言ったこととやったことの対応（付録 A）</a></div></div>')


def tail(P, pid, pt, says, href):
    """What closes a claim: the range it holds for, what it does not say outright, what shows the
    opposite. Each is a section of its own; none is hidden above the text. An extract has no point, so
    no range of its own."""
    out = []
    note = pt.secs.get("注") if pt is not None else None
    if note:
        out.append(f'<section class="tail" id="t-range"><h2>この言い分の範囲</h2>'
                   f'{prose.html(P, note, set(P.claims), href=href)}</section>')
    outside = R.outside_block(P, pid, says)
    if outside:
        outside = outside.replace('<h3 class="sec" style="margin-top:34px">', "<h2>", 1)
        outside = re.sub(r"</h3>", "</h2>", outside, count=1)
        out.append(f'<section class="tail" id="t-outside">{outside}</section>')
    n, bits = R.against_items(P, pid, says)
    out.append('<section class="tail" id="t-against"><h2>この言い分と食い違う結果</h2>'
               + (f'<p class="quiet">同じ条件で逆の向きを示した記録と文が {n} 件ある。</p><ul>{bits}</ul>' if n
                  else f'<p class="quiet">{R.NO_AGAINST}</p>') + "</section>")
    return "".join(out)


BARE_NOTE = ('<p class="quiet"><span class="chip">簡易</span>　この節は文のカードからそのまま起こした。'
             '地の文はなく、新しい事実は足していない。</p>')


def sections_html(P, secs, steps, pid):
    mains = {c for s in secs for c in s["main"]}
    out = []
    for s in secs:
        out.append(f'<section class="rsec" data-sec="{e(s["id"])}" id="sec-{e(s["id"])}">'
                   f'<h2>{e(s["title"] or s["id"])}</h2>' + (BARE_NOTE if s.get("bare") else "")
                   + R.read_block(P, s, steps, pid, mains, block=card) + "</section>")
    return "".join(out), mains


def toc_html(P, secs, pid, orders, back, tail_ids=True):
    return ("<ol>" + "".join(f'<li><a href="#sec-{e(s["id"])}">{e(s["title"] or s["id"])}</a></li>' for s in secs) + "</ol>"
            + ('<p><a href="#t-range">範囲</a>・' if False else "<p>")
            + '<a href="#t-outside">言い切れていないこと</a>・<a href="#t-against">食い違う結果</a></p>'
            + back)


FIG_RE = re.compile(r'<div class="fx">(<svg class="dg".*?</svg>)</div>', re.S)
ON_RE = re.compile(r'(<g class="[^"]*?) on("[^>]*?data-el="([^"]*)")')
LAZY_LIB = """(function(){
function fill(d){if(d.dataset.done)return;d.dataset.done=1;
 var t=document.getElementById('dgt-'+d.dataset.t);if(!t)return;
 var s=t.content.firstElementChild.cloneNode(true);s.setAttribute('viewBox',d.dataset.vb);
 var on={};(d.dataset.on?d.dataset.on.split('|'):[]).forEach(function(id){on[id]=1;});
 s.querySelectorAll('[data-el]').forEach(function(g){if(on[g.getAttribute('data-el')])g.classList.add('on');});
 d.textContent='';d.appendChild(s);}
var io=null;
window.dgLazy=function(root){
 var all=[].slice.call((root||document).querySelectorAll('.fx.lz'));
 if('IntersectionObserver' in window){
  io=io||new IntersectionObserver(function(es){es.forEach(function(x){if(x.isIntersecting){fill(x.target);io.unobserve(x.target);}});},{rootMargin:'1500px 0px'});
  all.forEach(function(d){io.observe(d);});
 }else{all.forEach(fill);}
};
window.addEventListener('beforeprint',function(){[].forEach.call(document.querySelectorAll('.fx.lz'),fill);});
})();"""
LAZY_JS = "<script>" + LAZY_LIB + "dgLazy(document);</script>"


def lighten(body, sink=None):
    """Each figure of the same map is written once: the map goes into a <template>, and a figure becomes a
    small placeholder with its view (viewBox) and the elements that are bright in it, filled in when it nears
    the screen. The map is the same in every card of a page and only the crop and the bright elements differ,
    so a page with many figures weighs the map once. A figure that does not reduce to this stays as it is."""
    store = {}
    ident = lambda b: hashlib.sha1(b.encode("utf-8")).hexdigest()[:10]  # noqa: E731  the same map has the same id on every page

    def one(m):
        svg = m.group(1)
        vb = re.search(r'viewBox="([^"]*)"', svg)
        if not vb:
            return m.group(0)
        ons = [x.group(3) for x in ON_RE.finditer(svg)]
        base = ON_RE.sub(r"\1\2", svg)
        base = re.sub(r'viewBox="[^"]*"', 'viewBox="@@"', base, count=1)
        if "@@" not in base:
            return m.group(0)
        n = store.setdefault(base, ident(base))
        w, h = (float(x) for x in vb.group(1).split()[2:4])
        return (f'<div class="fx lz" data-t="{n}" data-vb="{vb.group(1)}" data-on="{H.escape("|".join(dict.fromkeys(ons)))}">'
                f'<div style="aspect-ratio:{w:.0f}/{h:.0f}"></div></div>')
    out = FIG_RE.sub(one, body)
    if not store:
        return body
    maps = {n: b.replace('viewBox="@@"', "") for b, n in store.items()}
    if sink is not None:            # the caller writes the maps once, for pieces of a page loaded later
        sink.update(maps)
        return out
    return out + "".join(f'<template id="dgt-{n}">{b}</template>' for n, b in maps.items()) + LAZY_JS


def render_page(P, plain, html_title, body, toc):
    """The shared reading layout around a body (or a plain copy of it when the checkout lacks it)."""
    body = lighten(body)
    for tid, label in (("t-outside", "言い切れていないこと"), ("t-range", "範囲")):      # a link to a section the page does not have
        if f'id="{tid}"' not in body:
            toc = toc.replace(f'<a href="#{tid}">{label}</a>・', "").replace(f'・<a href="#{tid}">{label}</a>', "")
    body = f"<style>{CSS}</style>" + body
    render = renderer()
    if render is None:
        return plain_page(e(plain), toc, body)
    out = render(e(plain), "ja", toc, body, mathjax_bundle="", font_px=19, width_em=36)
    return out.replace(f"<h1>{e(plain)}</h1>", f"<h1>{html_title}</h1>", 1)


def page(P, pid):
    pt = P.points[pid]
    secs = lit.point_sections(P, pt)
    steps = walk_html.walk_data(P)
    says = [c for c in lit.point_claims(P, pid) if c in P.claims]
    sec_html, mains = sections_html(P, secs, steps, pid)
    href = (lambda i: f"#key-{i}" if i in mains else f"appendix-a.html{R.pq(pid)}#a-{i}")
    why = pt.secs.get("なぜそう言えるか")
    fig = pt.get("figure")
    fig_html = (R.figure_block(P, fig["diagram"], list(fig.get("refs") or []), fig.get("title"))
                if isinstance(fig, dict) and fig.get("diagram") in P.diagrams else "")
    orders = {"全部": [s["id"] for s in secs]}
    orders.update(lit.point_orders(pt))
    back = ((("<p>並び：" + "・".join(f'<a href="paper-{e(pid)}.html?order={e(k)}">{e(k)}</a>' for k in orders) + "</p>")
             if len(secs) > 1 else "")
            + f'<p><a href="point-{e(pid)}.html">付録つきで読む</a>・<a href="appendix-a.html{R.pq(pid)}">付録 A</a>・'
              f'<a href="appendix-b.html{R.pq(pid)}">付録 B</a>・<a href="appendix-c.html{R.pq(pid)}">付録 C</a>・'
              '<a href="extract.html">一部抜粋</a>・<a href="reading.html">一覧</a></p>')
    body = ((f'<p class="lead">{prose.html(P, why, set(P.claims), href=href)}</p>' if why else "") + fig_html
            + f'<div id="secs">{sec_html}</div>' + tail(P, pid, pt, says, href)
            + f'<script type="application/json" id="orders">{json.dumps(orders, ensure_ascii=False)}</script>'
            + R.READ_JS)
    body = body.replace('href="appendix-b.html#', f'href="appendix-b.html{R.pq(pid)}#')
    toc = toc_html(P, secs, pid, orders, back)
    if pt.secs.get("注"):
        toc = toc.replace("<p><a href=\"#t-outside\">", "<p><a href=\"#t-range\">範囲</a>・<a href=\"#t-outside\">", 1)
    say = pt.secs.get("言いたいこと") or pid
    plain = R.shown(say).strip()
    first = prose.html(P, say.strip().split("\n\n")[0], set(P.claims), href=href)
    return render_page(P, plain, re.sub(r'^<p class="pr">|</p>$', "", first), body, toc)


def build(P, out, only=None):
    out.mkdir(parents=True, exist_ok=True)
    pages = []
    for pid in P.points:
        if only and pid != only:
            continue
        f = out / f"paper-{pid}.html"
        f.write_text(page(P, pid), encoding="utf-8")
        pages.append(f)
    return pages
