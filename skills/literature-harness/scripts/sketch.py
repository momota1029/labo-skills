# -*- coding: utf-8 -*-
"""A small drawing beside a word.

A 用語 card may carry `sketch`: a few shapes that say what the thing looks like, drawn small enough
to sit inside the word's fold and again in the appendix. It is our own drawing of an idea — not a
figure taken from a source and not evidence. A statement's evidence is still its records, and a
drawing that makes a claim about the subject is a diagram card, which the checks hold to records.

The harness knows only geometry. Shapes (each takes `at: [x, y]` and an optional `label`):
  rect    a rectangle                          w, h
  round   a rectangle with fully rounded ends  w, h
  ellipse an ellipse                           w, h
  line    a straight segment                   to
  wave    a wavy line                          len, amp
  spiral  a run of loops                       len, turns, r
  dot     a small filled circle                r
  arrow   a segment with a head                to, dashed, blunt
  brace   a horizontal span marked below       len
  text    a label alone                        size, anchor, mute
Shapes that mean something in a field — a domain, a crystal cell, a simplex — are **stencils**:
named lists of shapes the project declares in `pool/stencils.yaml` (and a shared stencil file, if
`[terms].shared` names one). A sketch uses one as `{stencil: NAME, at: [x, y], scale: s, label: …}`.
Nothing is fetched."""
import html as H

e = H.escape

CSS = """
svg.sk{width:100%;height:auto;max-width:420px;background:#fff;border:1px solid var(--line);
       border-radius:6px;padding:2px}
svg.sk text{font:11px system-ui,sans-serif;fill:#333}
svg.sk .mute{fill:#6b7480}
.skwrap{display:block;margin:6px 0 2px}
.skcap{display:block;font-size:11.5px;color:var(--mute);margin-top:2px}
"""

INK = "#44505c"
ACC = "#1f5f8b"
SHAPES = {"rect", "round", "ellipse", "line", "wave", "spiral", "dot", "arrow", "brace", "text"}


def _xy(p, k="at"):
    v = p.get(k) or [0, 0]
    return float(v[0]), float(v[1])


def _label(x, y, text, size=11, anchor="middle", cls=""):
    return (f'<text x="{x:.0f}" y="{y:.0f}" text-anchor="{anchor}"'
            + (f' class="{cls}"' if cls else "")
            + (f' style="font-size:{size}px"' if size != 11 else "") + f">{e(str(text))}</text>")


def _wave(x, y, length, amp=6, step=14, stroke=INK, width=2):
    pts = [f"M{x:.0f},{y:.0f}"]
    for i in range(max(1, int(length // step))):
        pts.append(f"Q{x + step * (i + 0.5):.0f},{y + (amp if i % 2 == 0 else -amp):.0f} "
                   f"{x + step * (i + 1):.0f},{y:.0f}")
    return f'<path d="{" ".join(pts)}" fill="none" stroke="{stroke}" stroke-width="{width}"/>'


def shape_svg(p):
    kind = p.get("kind")
    x, y = _xy(p)
    lab = p.get("label")
    fill = p.get("fill")
    if kind in ("rect", "round", "ellipse"):
        w, h = float(p.get("w", 90)), float(p.get("h", 34))
        fill = fill or ("#eef4f9" if kind == "rect" else "#fdf3e3")
        if kind == "ellipse":
            out = (f'<ellipse cx="{x:.0f}" cy="{y:.0f}" rx="{w / 2:.0f}" ry="{h / 2:.0f}" fill="{fill}" '
                   f'stroke="{INK}" stroke-width="1.4"/>')
        else:
            r = h / 2 if kind == "round" else 5
            out = (f'<rect x="{x - w / 2:.0f}" y="{y - h / 2:.0f}" width="{w:.0f}" height="{h:.0f}" '
                   f'rx="{r:.0f}" fill="{fill}" stroke="{INK}" stroke-width="1.4"/>')
        return out + (_label(x, y + 4, lab) if lab else "")
    if kind == "line":
        x2, y2 = _xy(p, "to")
        out = (f'<line x1="{x:.0f}" y1="{y:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" stroke="{p.get("stroke") or INK}" '
               f'stroke-width="{p.get("width", 1.6)}"/>')
        return out + (_label((x + x2) / 2, min(y, y2) - 5, lab, cls="mute") if lab else "")
    if kind == "wave":
        length = float(p.get("len", 200))
        out = _wave(x, y, length, float(p.get("amp", 6)))
        return out + (_label(x + length / 2, y - 14, lab, cls="mute") if lab else "")
    if kind == "spiral":
        length, turns, r = float(p.get("len", 120)), int(p.get("turns", 3)), float(p.get("r", 13))
        d = []
        for i in range(turns * 2):
            x1 = x + length * i / (turns * 2)
            x2 = x + length * (i + 1) / (turns * 2)
            d.append(f"M{x1:.0f},{y:.0f} A{r:.0f},{r:.0f} 0 0 {i % 2} {x2:.0f},{y:.0f}")
        out = f'<path d="{" ".join(d)}" fill="none" stroke="{p.get("stroke") or ACC}" stroke-width="1.8"/>'
        return out + (_label(x + length / 2, y - r - 6, lab, cls="mute") if lab else "")
    if kind == "dot":
        r = float(p.get("r", 5))
        out = f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.0f}" fill="{fill or "#d7a04a"}"/>'
        return out + (_label(x, y - r - 4, lab) if lab else "")
    if kind == "arrow":
        x2, y2 = _xy(p, "to")
        dash = ' stroke-dasharray="5 4"' if p.get("dashed") else ""
        head = "tee" if p.get("blunt") else "head"
        out = (f'<line x1="{x:.0f}" y1="{y:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" stroke="{INK}" '
               f'stroke-width="1.6"{dash} marker-end="url(#sk-{head})"/>')
        return out + (_label((x + x2) / 2, min(y, y2) - 5, lab, cls="mute") if lab else "")
    if kind == "brace":
        length = float(p.get("len", 120))
        out = (f'<path d="M{x:.0f},{y:.0f} v4 h{length:.0f} v-4" fill="none" stroke="{INK}" '
               f'stroke-width="1.2"/>')
        return out + (_label(x + length / 2, y + 16, lab, cls="mute") if lab else "")
    if kind == "text":
        return _label(x, y, lab, size=float(p.get("size", 11)), anchor=p.get("anchor", "middle"),
                      cls="mute" if p.get("mute") else "")
    return ""


def _place(p, dx, dy, s):
    """A shape of a stencil moved to where the sketch puts the stencil, and scaled."""
    q = dict(p)
    for k in ("at", "to"):
        if isinstance(q.get(k), list):
            q[k] = [dx + s * float(q[k][0]), dy + s * float(q[k][1])]
    for k in ("w", "h", "len", "r", "amp"):
        if q.get(k) is not None:
            q[k] = s * float(q[k])
    return q


def expand(parts, stencils, depth=0):
    """Stencils replaced by the shapes they stand for; a stencil may use another, a few levels deep."""
    out = []
    for p in parts or []:
        if not isinstance(p, dict):
            continue
        name = p.get("stencil")
        if name is None:
            out.append(p)
            continue
        st = (stencils or {}).get(name)
        if st is None or depth > 4:
            continue
        dx, dy = _xy(p)
        s = float(p.get("scale", 1))
        inner = expand(st.get("parts") if isinstance(st, dict) else st, stencils, depth + 1)
        out += [_place(q, dx, dy, s) for q in inner]
        if p.get("label"):
            off = float((st.get("label_at") or [0, 0])[1]) if isinstance(st, dict) else 0
            out.append({"kind": "text", "at": [dx, dy + s * off], "label": p["label"]})
    return out


def problems(sk, stencils):
    """What cannot be drawn: an unknown shape or a stencil nobody declared."""
    bad = []
    if not isinstance(sk, dict) or not isinstance(sk.get("parts"), list):
        return ["sketch は size と parts をもつ"]
    for p in sk["parts"]:
        if not isinstance(p, dict):
            bad.append(f"部品ではない: {p!r}"[:80])
        elif p.get("stencil") is not None:
            if p["stencil"] not in (stencils or {}):
                bad.append(f"型紙 {p['stencil']} がない")
        elif p.get("kind") not in SHAPES:
            bad.append(f"描けない形 {p.get('kind')!r}（{'・'.join(sorted(SHAPES))}）")
    return bad


def svg(sk, stencils=None, *, aria=""):
    """One small figure. `sk` is {size: [w, h], parts: [...]}."""
    if not isinstance(sk, dict):
        return ""
    w, h = (sk.get("size") or [360, 110])[:2]
    body = "".join(shape_svg(p) for p in expand(sk.get("parts"), stencils))
    return (f'<svg class="sk" viewBox="0 0 {int(w)} {int(h)}" role="img" aria-label="{e(aria)}">'
            '<defs>'
            f'<marker id="sk-head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" '
            f'markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{INK}"/></marker>'
            f'<marker id="sk-tee" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="7" '
            f'markerHeight="7" orient="auto"><path d="M5,0 L5,10" stroke="{INK}" stroke-width="2"/></marker>'
            '</defs>' + body + "</svg>")


def figure(sk, stencils=None, caption=None, aria=""):
    """The drawing with its caption. Inline-level wrappers only: a drawing sits inside a paragraph (the
    fold of a word), where a block element would end the paragraph and let the drawing escape."""
    body = svg(sk, stencils, aria=aria or (caption or ""))
    if not body:
        return ""
    return (f'<span class="skwrap">{body}'
            + (f'<span class="skcap">{e(caption)}</span>' if caption else "") + "</span>")
