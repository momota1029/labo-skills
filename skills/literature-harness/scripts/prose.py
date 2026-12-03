# -*- coding: utf-8 -*-
"""Our own running text, wherever it appears: the glue of a route, the prose of a 言いたいこと, the
explanation of a term. One form of link does the work: `[[id]]` names a statement, a term, a record or
a diagram, and `[[id|書き方]]` writes it another way. A term opens where it is read, so a word can be
explained without leaving the sentence; the long form stays in 付録 B. Nothing is fetched."""
import html as H
import itertools
import re

import sketch

e = H.escape

CSS = """
.pr{font-family:"Noto Serif JP","Hiragino Mincho ProN","Yu Mincho",serif;font-size:16px;line-height:2;margin:12px 0}
.pr a{color:var(--acc)}
.tm{display:inline}
.tm>input.tmck{position:absolute;opacity:0;width:0;height:0}
.tm>label{cursor:pointer;border-bottom:1px dotted var(--acc)}
.tm>label:after{content:"？";font-size:10px;vertical-align:super;color:var(--acc)}
.tm>input.tmck:checked+label:after{content:"×";color:var(--mute)}
.tm>input.tmck:focus+label{outline:2px solid var(--acc);outline-offset:2px}
.tmd{display:none}
.tm>input.tmck:checked~.tmd{display:inline-block;background:#f7f9fb;border-left:3px solid var(--acc);
     border-radius:4px;padding:4px 9px;margin:3px 0 3px 4px;font-size:13.5px;line-height:1.8;
     font-family:system-ui,sans-serif;vertical-align:top}
.tmd .more{color:var(--mute)}
.tmu{display:block;margin-top:4px;font-size:12px;color:var(--mute)}
.tmd .skwrap{margin:6px 0 2px}
.pr .miss{color:var(--bad)}
@media (max-width:600px){.pr{font-size:15.5px;line-height:1.95}.tmd{margin-left:0}}
""" + sketch.CSS

_N = itertools.count(1)

LINK = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")


def term_word(P, tid):
    t = P.terms.get(tid)
    return (t.get("title") or t.fm.get("word") or tid) if t is not None else tid


def term_html(P, tid, shown=None, depth=0):
    """A term read in place: the word, its explanation, a small drawing when the card has one, and the
    words that explanation itself leans on, each of which opens the same way (one level deep)."""
    t = P.terms.get(tid)
    if t is None:
        return f'<span class="miss">[[{e(tid)}]]</span>'
    word = shown or term_word(P, tid)
    say = t.secs.get("説明") or t.secs.get("Explanation") or ""
    more = f' <a class="more" href="appendix-b.html#d-{e(tid)}">くわしくは付録 B</a>' \
        if (t.secs.get("もっと言うと") or t.secs.get("More")) else ""
    fig = sketch.figure(t.get("sketch"), getattr(P, "stencils", {}), t.get("caption"),
                        aria=str(t.get("title") or tid)) if t.get("sketch") else ""
    uses = ""
    if depth < 1:
        inner = [term_html(P, u, depth=depth + 1) for u in (t.get("uses") or []) if u in P.terms]
        if inner:
            uses = '<span class="tmu">この説明で使っている語：' + "・".join(inner) + "</span>"
    k = f"tmk{next(_N)}"
    return (f'<span class="tm"><input type="checkbox" class="tmck" id="{k}">'
            f'<label for="{k}">{e(word)}</label>'
            f'<span class="tmd">{e(say)}{more}{fig}{uses}</span></span>')


def html(P, text, known=None, *, terms=True, href=None):
    """Paragraphs of our text. `[[id]]` becomes a link to a statement or diagram, or a term that opens
    where it stands; an id we do not have is marked so the check and the reader see the same gap."""
    known = set(P.claims) if known is None else set(known)
    href = href or (lambda i: f"#{i}")

    def one(m):
        i, shown = m.group(1).strip(), (m.group(2) or "").strip() or None
        if i in getattr(P, "terms", {}):
            return term_html(P, i, shown) if terms else e(shown or term_word(P, i))
        if i in known:
            return f'<a href="{e(href(i))}">{e(shown or short(P, i))}</a>'
        if i in P.diagrams:
            return f'<a href="#dg-{e(i)}">{e(shown or (P.diagrams[i] or {}).get("title") or i)}</a>'
        if i in P.records:
            r = P.records[i]
            s = P.sources.get(r.get("src")) or {}
            return (f'<a class="note" href="records.html#{e(i)}" title="{e(r.get("loc") or "")}">'
                    f'{e(shown or s.get("title") or r.get("src") or i)}</a>')
        return f'<span class="miss">[[{e(i)}]]</span>'

    out = []
    for para in re.split(r"\n{2,}", str(text or "")):
        if para.strip():
            out.append(f'<p class="pr">{LINK.sub(one, e(para.strip()))}</p>')
    return "".join(out)


def short(P, cid):
    c = P.claims.get(cid)
    t = (c.secs.get("文") or c.secs.get("Statement") or cid) if c else cid
    return (t[:24] + "…") if len(t) > 25 else t
