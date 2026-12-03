# -*- coding: utf-8 -*-
"""Drawing of a diagram as SVG: layers, boxes, arrows, intervention marks (all, and per group), markers.
The drawing grows to hold every element; styles follow each element's state (lit.element_state)."""
import html as H
import json
import re
import shutil

import lit

e = lambda s: H.escape("" if s is None else str(s))  # noqa: E731

CLASS_COLOR = {"common": "#2e7d32", "conditional": "#1f5f8b", "single": "#8a6d00", "conflict": "#a12a2a"}
INFERRED = "#8a939c"
UNVERIFIED = "#b3bac2"


def tw(s):
    """Approximate text width at 12.5px: wide characters count about twice."""
    return sum(12.5 if ord(c) > 0x2E80 else 7.2 for c in str(s))


def node_box(n, nid):
    label = str(n.get("label") or nid)
    lines = label.split("\n")
    sub = str(n.get("sub") or "")
    w = max(70, max(tw(x) for x in lines) + 24, (tw(sub) * 0.8 + 20) if sub else 0)
    return label, w, 18 + 15 * len(lines) + (13 if sub else 0)


def shape_svg(shape, x, y, hw, hh, fill, stroke, dash):
    a = f'class="shape" fill="{fill}" stroke="{stroke}"{dash}'
    if shape == "pill":
        return f'<rect x="{x - hw:.1f}" y="{y - hh:.1f}" width="{2 * hw:.1f}" height="{2 * hh:.1f}" rx="{hh:.1f}" {a}/>'
    if shape == "ellipse":
        return f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{hw + 6:.1f}" ry="{hh + 2:.1f}" {a}/>'
    if shape == "hex":
        k = min(12, hw / 3)
        pts = [(x - hw, y), (x - hw + k, y - hh), (x + hw - k, y - hh), (x + hw, y), (x + hw - k, y + hh), (x - hw + k, y + hh)]
        return f'<polygon points="{" ".join(f"{px:.1f},{py:.1f}" for px, py in pts)}" {a}/>'
    if shape == "diamond":
        pts = [(x - hw - 8, y), (x, y - hh - 6), (x + hw + 8, y), (x, y + hh + 6)]
        return f'<polygon points="{" ".join(f"{px:.1f},{py:.1f}" for px, py in pts)}" {a}/>'
    if shape == "outcome":
        return f'<rect x="{x - hw:.1f}" y="{y - hh:.1f}" width="{2 * hw:.1f}" height="{2 * hh:.1f}" rx="2" {a}/>'
    return f'<rect x="{x - hw:.1f}" y="{y - hh:.1f}" width="{2 * hw:.1f}" height="{2 * hh:.1f}" rx="7" {a}/>'


def clip(ax, ay, bx, by, hw, hh):
    """Point where the segment from the centre (ax, ay) towards (bx, by) leaves a box of half sizes hw, hh."""
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return ax, ay
    t = min(hw / abs(dx) if dx else 1e9, hh / abs(dy) if dy else 1e9)
    return ax + dx * t, ay + dy * t


def mark_label(P, item):
    m = (P.marks or {}).get(item)
    if not isinstance(m, dict):
        return None
    return ((P.cfg.get("marks") or {}).get("labels") or {}).get(m.get("label"), m.get("label"))


def all_interventions(P, dg):
    return list(dg.get("interventions") or []) + lit.auto_interventions(P, dg)


def svg(P, did, dg, focus=None, dynamic=False):
    """The diagram. With `focus` (item ids) the marks of those items are drawn first, in full and marked `in`,
    the other marks marked `out`, and the nodes they sit on `in`: the group seen against the whole. With `dynamic`
    every mark of every item is written once, hidden, in a stack for its node (`marks-dyn`, `g.stk`); the page
    shows and places the marks of the items it holds (`window.dgPlace`), so the set can change without drawing again."""
    nodes = dg.get("nodes") or {}
    W, Hh = (dg.get("size") or [900, 560])
    geo = {}
    for nid, n in nodes.items():
        label, w, h = node_box(n, nid)
        geo[nid] = (float(n["xy"][0]), float(n["xy"][1]), w / 2, h / 2, label)
    box = [0.0, 0.0, float(W), float(Hh)]

    def grow(x0, y0, x1, y1):
        box[0], box[1] = min(box[0], x0), min(box[1], y0)
        box[2], box[3] = max(box[2], x1), max(box[3], y1)
    out = ['@@SVGOPEN@@',
           '<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
           '<path d="M0,0 L10,5 L0,10 z" fill="context-stroke"/></marker>'
           '<marker id="tb" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="8" markerHeight="8" orient="auto">'
           '<path d="M5,0 L5,10" stroke="context-stroke" stroke-width="2.4"/></marker></defs>']

    import tags as T
    tfacet = T.mark_facet(P)
    import overview_map as OV
    ov_maps, ov_col = ({}, {})
    if did == OV.overview_id(P):
        ov_maps, ov_col = OV.node_maps(P)[0], OV.colours(P)

    def tagged(el):
        """(value, glyph, colour) of the drug a mark stands for in the tag the marks show, or None."""
        if not tfacet or not el.get("item"):
            return None
        v = T.value_of(P, tfacet, el.get("item"))
        lk = T.look(P, tfacet, v)
        return (v, lk[0], lk[1]) if lk else (v, "", "") if v not in (None, T.UNTAGGED) else None

    def style(el):
        st = lit.element_state(P, el)
        if st == "supported":
            return CLASS_COLOR[lit.classify(P, P.claims[el["claim"]].fm)], ""
        if st == "conflict":
            return CLASS_COLOR["conflict"], ""
        if st == "unverified":
            return UNVERIFIED, ' stroke-dasharray="2 4"'
        return INFERRED, ' stroke-dasharray="6 4"'

    for lane in dg.get("lanes") or []:
        y0, y1 = float(lane["y"][0]), float(lane["y"][1])
        grow(0, y0, W, y1)
        out.append(f'<rect x="0" y="{y0:.1f}" width="{W}" height="{y1 - y0:.1f}" fill="{e(lane.get("fill", "#f6f8fa"))}" '
                   f'stroke="{e(lane.get("stroke", "none"))}"/>'
                   f'<text x="8" y="{y0 + 16:.1f}" fill="#5b6673" style="font-weight:600">{e(lane.get("label"))}</text>')

    regs = {r["id"]: r for r in dg.get("regions") or [] if isinstance(r, dict) and r.get("xy") and r.get("size")}
    for r in regs.values():                           # an overview: a region for each theme, the detail maps named under its title
        x0, y0 = map(float, r["xy"]); w, h = map(float, r["size"])
        grow(x0, y0, x0 + w, y0 + h)
        ms = list(r.get("maps") or ([r["map"]] if r.get("map") else []))
        c = r.get("colour") or ov_col.get(r.get("map"), "#8a96a3")
        jumps, jx = [], x0 + 12
        nl = list(r.get("note_lines") or [])
        notes = "".join(f'<text class="rgnote" x="{x0 + 12:.1f}" y="{y0 + 38 + 15 * i:.1f}" style="font-size:11.5px" fill="#36404a">{e(t)}</text>'
                        for i, t in enumerate(nl))
        by = y0 + 30 + 15 * len(nl)
        for m in (r["jump"] if "jump" in r else ms):   # the buttons: the maps that open from here (`jump`), else all its maps
            tdg = P.diagrams.get(m) or {}
            t = str(tdg.get("title") or m)
            t = (t.split("：", 1)[1] if t.startswith("区画の図：") else t).split("（")[0].split("：")[0][:16]
            t = "▸ 区画の図を開く" if tdg.get("region_of") else f"話題の図 ▸ {t}" if dg.get("region_of") else f"▸ {t}"
            jumps.append(f'<g class="ovjump" data-map="{e(m)}" tabindex="0" role="link"><rect x="{jx - 3:.1f}" y="{by:.1f}" width="{tw(t) * 0.84 + 16:.1f}" '
                         f'height="16" rx="8" fill="#fff" stroke="{ov_col.get(m, c)}"/><text x="{jx + 4:.1f}" y="{by + 12:.1f}" style="font-size:10.5px" '
                         f'fill="#36404a">{e(t)}</text></g>')
            jx += tw(t) * 0.84 + 22
        out.append(f'<g class="ovreg" data-rid="{e(r.get("id"))}" data-maps="{e(" ".join(ms))}"><rect class="rg" x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{h:.1f}" rx="10" '
                   f'fill="{c}" fill-opacity=".05" stroke="{c}" stroke-width="2"/><text x="{x0 + 12:.1f}" y="{y0 + 21:.1f}" fill="{c}" '
                   f'style="font-weight:700;font-size:15px">{e(r.get("label"))}@@RGS:{e(r.get("id"))}@@<tspan class="rgsel" style="font-size:11.5px"></tspan></text>'
                   f'{notes}{"".join(jumps)}</g>')
    links_svg = []
    for lk in dg.get("links") or []:                  # lines between two regions: how many relations cross them (the width)
        a, b = regs.get(lk.get("from")), regs.get(lk.get("to"))
        if not a or not b:
            continue
        n = int(lk.get("relations") or 0) + int(lk.get("map_lines") or 0)
        ax, ay = a["xy"][0] + a["size"][0] / 2, a["xy"][1] + a["size"][1] / 2
        bx, by = b["xy"][0] + b["size"][0] / 2, b["xy"][1] + b["size"][1] / 2
        x1, y1 = clip(ax, ay, bx, by, a["size"][0] / 2, a["size"][1] / 2)
        x2, y2 = clip(bx, by, ax, ay, b["size"][0] / 2, b["size"][1] / 2)
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        dx, dy = x2 - x1, y2 - y1
        L = max(1.0, (dx * dx + dy * dy) ** 0.5)
        bend = min(120.0, 0.18 * L)
        cx, cy = mx - dy / L * bend, my + dx / L * bend
        qx, qy = 0.25 * x1 + 0.5 * cx + 0.25 * x2, 0.25 * y1 + 0.5 * cy + 0.25 * y2
        wdt = min(9.0, 1.2 + 1.6 * n ** 0.5)
        tip = (f'{a.get("label")} — {b.get("label")}：関係のデータベース {lk.get("relations", 0)}、地図の線 {lk.get("map_lines", 0)}'
               + ("。例：" + "、".join(lk.get("pairs") or []) if lk.get("pairs") else ""))
        links_svg.append(f'<g class="ovlink" data-maps="{e(a.get("map"))} {e(b.get("map"))}"><title>{e(tip)}</title>'
                         f'<path d="M{x1:.1f},{y1:.1f} Q{cx:.1f},{cy:.1f} {x2:.1f},{y2:.1f}" fill="none" stroke="#5b6673" stroke-opacity=".45" '
                         f'stroke-width="{wdt:.1f}" stroke-linecap="round"/>'
                         f'<rect x="{qx - 4 - 3.6 * len(str(n)):.1f}" y="{qy - 9:.1f}" width="{8 + 7.2 * len(str(n)):.1f}" height="17" rx="8" fill="#fff" stroke="#8a96a3"/>'
                         f'<text x="{qx:.1f}" y="{qy + 4:.1f}" text-anchor="middle" style="font-size:11px" fill="#36404a">{n}</text></g>')
    for ol in dg.get("outcome_links") or []:          # an outcome: the regions whose map lines end in it (shown when a map is lit)
        o = geo.get(ol.get("id"))
        for rid, n in (ol.get("from") or {}).items():
            r = regs.get(rid)
            if not o or not r:
                continue
            rx, ry = r["xy"][0] + r["size"][0] / 2, r["xy"][1] + r["size"][1]
            links_svg.append(f'<g class="ovout" data-maps="{e(r.get("map"))}"><title>{e(r.get("label"))} → {e(ol.get("label"))}：地図の線 {n}</title>'
                             f'<path d="M{rx:.1f},{ry:.1f} L{o[0]:.1f},{o[1] - o[3] - 4:.1f}" fill="none" stroke="#b07d1a" stroke-dasharray="4 3" '
                             f'stroke-width="{min(6.0, 1 + n ** 0.5):.1f}" marker-end="url(#ah)"/></g>')

    for el in dg.get("edges") or []:
        a, b = geo.get(el.get("from")), geo.get(el.get("to"))
        if not a or not b:
            continue
        via = [tuple(map(float, v)) for v in el.get("via") or []]
        first = via[0] if via else (b[0], b[1])
        last = via[-1] if via else (a[0], a[1])
        x1, y1 = clip(a[0], a[1], first[0], first[1], a[2] + 3, a[3] + 3)
        x2, y2 = clip(b[0], b[1], last[0], last[1], b[2] + 6, b[3] + 6)
        col, dash = style(el)
        mk = "tb" if el.get("type") == "inhibits" else "ah"
        lab = el.get("label") if el.get("label") is not None else (
            "" if dg.get("edge_labels") is False else lit.EDGE_TYPES_JA.get(el.get("type", "activates"), ""))
        pts = [(x1, y1)] + via + [(x2, y2)]
        mx, my = via[len(via) // 2] if via else ((x1 + x2) / 2, (y1 + y2) / 2)
        if lab:
            grow(mx, my - 18, mx + 6 + tw(lab), my)
        d = "M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in pts)
        out.append(f'<g class="el" tabindex="0" data-el="{e(el["id"])}" data-dg="{e(did)}">'
                   f'<path class="ln" d="{d}" fill="none" stroke="{col}" stroke-width="2"{dash} marker-end="url(#{mk})"/>'
                   f'<path d="{d}" fill="none" stroke="transparent" stroke-width="14"/>'
                   + (f'<text x="{mx + 6:.1f}" y="{my - 5:.1f}" fill="#5b6673">{e(lab)}</text>' if lab else "") + '</g>')
    for nid, (x, y, hw, hh, label) in geo.items():
        grow(x - hw, y - hh, x + hw, y + hh)
        n = nodes[nid]
        kind = n.get("kind", "entity")
        fill = {"entity": "#eef4f9", "readout": "#f4f1e6", "ext": "#ffffff"}.get(kind, "#eef4f9")
        dash = ' stroke-dasharray="4 3"' if kind == "ext" else ""
        genes = lit.keys_of(n)
        clickable = bool(n.get("claim") or n.get("basis") or genes)
        cls = " ".join(f"hl-{e(s)}-{e(g['id'])}" for s in P.highlights for gg in genes for g in P.groups_of_gene(gg, s))
        keys_attr = f' data-keys="{e(",".join(genes))}"' if genes else ""
        open_ = (f'<g class="el node {cls}" tabindex="0" data-el="{e(nid)}" data-dg="{e(did)}"{keys_attr}>' if clickable
                 else f'<g class="node {cls}" data-el="{e(nid)}" data-dg="{e(did)}"{keys_attr}>')
        fill = n.get("fill") or fill
        lines = str(label).split("\n")
        sub = str(n.get("sub") or "")
        lift = 6.5 if sub else 0                     # a short note on a small line under the label (`sub`)
        bold = ' style="font-weight:600"' if len(lines) > 1 else ""
        txt = "".join(f'<text x="{x:.1f}" y="{y + 4.5 - lift + 15 * (i - (len(lines) - 1) / 2):.1f}" text-anchor="middle"'
                      f'{bold if i == 0 else ""}>{e(s)}</text>' for i, s in enumerate(lines))
        if sub:
            txt += (f'<text class="sub" x="{x:.1f}" y="{y + 4.5 - lift + 15 * ((len(lines) - 1) / 2) + 13:.1f}" text-anchor="middle" '
                    f'style="font-size:10.5px;fill:#5b6673">{e(sub)}</text>')
        badge = (f'<circle cx="{x + hw - 2:.1f}" cy="{y - hh + 2:.1f}" r="8" fill="#f2d9a6" stroke="#b07d1a"/>'
                 f'<text x="{x + hw - 2:.1f}" y="{y - hh + 6:.1f}" text-anchor="middle" style="font-size:10px">P</text>'
                 if n.get("phospho") else "")
        omaps = ov_maps.get(nid, [])
        if omaps:                                    # on the overview: the other maps this box belongs to, a small square each
            open_ = open_.replace(f' data-el="{e(nid)}"', f' data-el="{e(nid)}" data-maps="{e(" ".join(omaps))}"', 1)
        squares = "".join(f'<rect class="ovm" x="{x - hw + 3 + 9 * i:.1f}" y="{y - hh + 3:.1f}" width="7" height="7" rx="1.5" fill="{ov_col.get(m, "#999")}"/>'
                          for i, m in enumerate([m for m in omaps if m not in ((regs.get(n.get("region")) or {}).get("maps") or [n.get("region")])]))
        more = squares + (f'<text x="{x + hw - 4:.1f}" y="{y + hh - 2:.1f}" text-anchor="end" style="font-size:11px;fill:#1f5f8b" class="dtl">▸詳</text>'
                if n.get("detail") else "")
        out.append(f'{open_}{shape_svg(n.get("shape", "box"), x, y, hw, hh, fill, "#7d8a97", dash)}{txt}{badge}{more}</g>')
    out.extend(links_svg)
    # interventions, stacked on a side of their node
    focus_at = set()

    def draw_marks(marks, max_marks, layer, group=""):
        stacks = {}
        if focus is not None:
            marks = sorted(marks, key=lambda el: el.get("item") not in focus)
        for el in marks:
            side = el.get("side") or ((nodes.get(el.get("at")) or {}).get("marks") or "top")
            stacks.setdefault((el.get("at"), side), []).append(el)
        res = [f'<g class="{layer}" data-group="{e(group)}">']
        used = []
        per_row = int(dg.get("marks_per_row", 3))
        for (at, side), els in stacks.items():
            if at not in geo:
                continue
            used.append(at)
            x, y, hw, hh, _ = geo[at]
            explicit = [el for el in els if not el.get("auto")]
            rest = [el for el in els if el.get("auto")]
            n_focus = sum(1 for el in els if el.get("item") in (focus or ()))
            shown = (explicit + rest)[:max(max_marks, len(explicit), min(n_focus, 14))]
            hidden = len(els) - len(shown)
            if hidden > 0:
                shown = shown + [{"id": at, "more": hidden, "at": at}]
            names = []
            for el in shown:
                it = P.item(el.get("item")) or {}
                nm = f'他 {el["more"]} 件' if el.get("more") else (el.get("label") or it.get("name") or el.get("item"))
                names.append(nm if len(nm) <= 18 else nm[:17] + "…")
            step = max(7 * len(nm) + 26 for nm in names) + 10
            els = shown
            for i, el in enumerate(els):
                name = names[i]
                w = 7 * len(name) + 26
                row, col = divmod(i, per_row)
                n_in_row = min(per_row, len(els) - row * per_row)
                if side == "top":
                    cx, cy = x + (col - (n_in_row - 1) / 2) * step, y - hh - 30 - 26 * row
                elif side == "bottom":
                    cx, cy = x + (col - (n_in_row - 1) / 2) * step, y + hh + 30 + 26 * row
                elif side == "left":
                    cx, cy = x - hw - 80 - step * col, y + (row - (len(els) - 1) // per_row / 2) * 26
                else:
                    cx, cy = x + hw + 80 + step * col, y + (row - (len(els) - 1) // per_row / 2) * 26
                tx, ty = clip(x, y, cx, cy, hw + 6, hh + 6)
                grow(cx - w / 2, cy - 12, cx + w / 2, cy + 12)
                if el.get("more"):
                    res.append(f'<g class="el" tabindex="0" data-el="{e(at)}" data-dg="{e(did)}">'
                               f'<rect x="{cx - w / 2:.1f}" y="{cy - 11:.1f}" width="{w:.1f}" height="22" rx="11" fill="#f3f5f7" stroke="{INFERRED}"/>'
                               f'<text x="{cx:.1f}" y="{cy + 4:.1f}" text-anchor="middle" fill="#5b6673">{e(name)}</text></g>')
                    continue
                col, dash = style(el)
                ml = mark_label(P, el.get("item"))
                srcs = list(el.get("sources") or (["literature"] if el.get("claim") else ["class"]))
                fill = "#fff"
                if el.get("auto"):        # the strongest source decides the look
                    if "description" in srcs:
                        col, dash, fill = "#1f5f8b", "", "#e8f1f8"
                    elif "measured" in srcs:
                        col, dash = ("#5b6673", ' stroke-dasharray="5 3"') if el.get("main", True) else ("#9aa3ad", ' stroke-dasharray="2 3"')
                    else:
                        col, dash = "#b07d1a", ' stroke-dasharray="1 3"'
                border = ' stroke="#d97706" stroke-width="2.5"' if ml else f' stroke="{col}"'
                tg = tagged(el)
                if tg and tg[2]:                                    # the drug's value in the user's table: colour and glyph of the mark
                    border = f' stroke="{tg[2]}" stroke-width="3" style="stroke:{tg[2]};stroke-width:3"'
                sx, sy = clip(cx, cy, x, y, w / 2, 11)
                fcls = "" if focus is None else (" in" if el.get("item") in focus else " out")
                is_in = fcls == " in"
                fcls += f" tg-{tg[0]}" if tg else ""
                if is_in:
                    focus_at.add(at)
                res.append(f'<g class="el mk{fcls}" tabindex="0" data-el="{e(el["id"])}" data-dg="{e(did)}" data-item="{e(el.get("item"))}" '
                           f'data-src="{e(" ".join(srcs))}" data-main="{1 if el.get("main", True) else 0}">'
                           f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="{col}" stroke-width="2"{dash} marker-end="url(#tb)"/>'
                           f'<rect x="{cx - w / 2:.1f}" y="{cy - 11:.1f}" width="{w:.1f}" height="22" rx="11" fill="{fill}"{border}{dash}/>'
                           f'<text x="{cx:.1f}" y="{cy + 4:.1f}" text-anchor="middle" fill="{col}">'
                           + (f'<tspan style="fill:{tg[2]};font-weight:700">{tg[1]}</tspan> ' if tg and tg[1] else "") + f'⊣ {e(name)}</text></g>')
        res[0] = res[0][:-1] + f' data-at="{e(" ".join(dict.fromkeys(used)))}">'
        res.append("</g>")
        return res

    def dyn_marks(marks):
        """Every mark once, hidden, grouped by the side of its node; the page places the ones it shows."""
        stacks = {}
        for el in marks:
            side = el.get("side") or ((nodes.get(el.get("at")) or {}).get("marks") or "top")
            if el.get("at") in geo:
                stacks.setdefault((el.get("at"), side), []).append(el)
        res = [f'<g class="marks-dyn" data-per="{int(dg.get("marks_per_row", 3))}">']
        for (at, side), els in stacks.items():
            x, y, hw, hh, _ = geo[at]
            els = [el for el in els if not el.get("auto")] + [el for el in els if el.get("auto")]
            res.append(f'<g class="stk" data-at="{e(at)}" data-side="{side}" data-x="{x:.1f}" data-y="{y:.1f}" '
                       f'data-hw="{hw:.1f}" data-hh="{hh:.1f}">')
            for el in els:
                it = P.item(el.get("item")) or {}
                nm = el.get("label") or it.get("name") or el.get("item")
                nm = nm if len(nm) <= 18 else nm[:17] + "…"
                w = 7 * len(nm) + 26
                tg = tagged(el)
                rs = f' style="stroke:{tg[2]};stroke-width:3"' if tg and tg[2] else ""
                gl = f'<tspan style="fill:{tg[2]};font-weight:700">{tg[1]}</tspan> ' if tg and tg[1] else ""
                w += 14 if gl else 0
                res.append(f'<g class="el mk{(" tg-" + tg[0]) if tg else ""}" tabindex="0" data-el="{e(el["id"])}" data-dg="{e(did)}" data-item="{e(el.get("item"))}" data-w="{w:.0f}">'
                           f'<line stroke="#d97706" stroke-width="2" marker-end="url(#tb)"/>'
                           f'<g class="bx"><rect x="{-w / 2:.1f}" y="-11" width="{w:.1f}" height="22" rx="11"{rs}/>'
                           f'<text x="0" y="4" text-anchor="middle">{gl}⊣ {e(nm)}</text></g></g>')
            res.append('<g class="el more" data-w="70"><g class="bx"><rect x="-35" y="-11" width="70" height="22" rx="11"/>'
                       '<text x="0" y="4" text-anchor="middle"></text></g></g></g>')
        res.append("</g>")
        return "".join(res)

    all_marks = all_interventions(P, dg)
    counts_only = dg.get("marks") == "counts"        # an overview: no drug marks, the counts under the boxes only
    if not counts_only:
        out.extend(draw_marks(all_marks, int(dg.get("marks_max", 6)), "marks-all"))
    _, hs_ = P.highlight_set()
    if counts_only:
        groups = []
    elif dynamic:
        draw_marks(all_marks, 14, "scratch")        # only to make the box large enough for a stack of 14
        out.append(dyn_marks(all_marks))
        groups = []
    else:
        groups = [] if focus is not None else [g for g in hs_.get("groups") or [] if isinstance(g, dict)]
    for g in groups:
        if not g.get("items"):
            continue
        mine = [el for el in all_marks if el.get("item") in set(g["items"])]
        if mine:
            out.extend(draw_marks(mine, int(dg.get("focus_marks_max", 12)), "marks-group", g["id"]))
    for el in dg.get("markers") or []:
        if el.get("at") not in geo:
            continue
        x, y, hw, hh, _ = geo[el["at"]]
        side = el.get("side", "bottom")
        label = str(el.get("prefix", "染色：")) + str(el.get("label") or "")
        w = 8 * len(label) + 20
        dx, dy = {"bottom": (0, hh + 40), "top": (0, -hh - 40), "left": (-hw - w / 2 - 30, 0),
                  "right": (hw + w / 2 + 30, 0)}.get(side, (0, hh + 40))
        cx, cy = x + dx + float(el.get("shift", 0)), y + dy
        grow(cx - w / 2, cy - 12, cx + w / 2, cy + 12)
        col, dash = style(el)
        out.append(f'<g class="el" tabindex="0" data-el="{e(el["id"])}" data-dg="{e(did)}">'
                   f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{x + float(el.get("shift", 0)) * 0.3:.1f}" y2="{y:.1f}" stroke="{col}" stroke-dasharray="2 3"/>'
                   f'<rect x="{cx - w / 2:.1f}" y="{cy - 11:.1f}" width="{w:.1f}" height="22" rx="4" fill="#fffbea" stroke="{col}"{dash}/>'
                   f'<text x="{cx:.1f}" y="{cy + 4:.1f}" text-anchor="middle">{e(label)}</text></g>')
    if tfacet:                    # under a box: how many of the drugs acting on it have each value in the user's table
        from collections import Counter as _C
        cnt = {}
        for el in all_marks:
            tg = tagged(el)
            if tg and tg[1] and el.get("at") in geo:
                cnt.setdefault(el["at"], _C())[tg] += 1
        order = {"down": 0, "up": 1, "none": 2}
        for at, c in cnt.items():
            x, y, hw, hh, _ = geo[at]
            spans = "".join(f'<tspan style="fill:{col};font-weight:700">{gl}{n}</tspan> '
                            for (v, gl, col), n in sorted(c.items(), key=lambda kv: (order.get((T.facets(P).get(tfacet) or {}).get("expect", {}).get(kv[0][0]), 9), kv[0][0])))
            out.append(f'<text class="tgs" x="{x - hw:.1f}" y="{y + hh + 12:.1f}" style="font-size:10px">{spans}</text>')
            grow(x - hw, y + hh, x + hw, y + hh + 16)
    # what the page needs to colour the boxes by a value of the tag (overview_map.PAINT_JS): the drugs acting on each box, the
    # box's region; in a region's title the drugs acting on its boxes by value
    node_items, reg_tags = {}, {}
    for el in all_marks:
        if el.get("at") in nodes and el.get("item"):
            node_items.setdefault(el["at"], set()).add(el["item"])
            rg = (nodes[el["at"]] or {}).get("region")
            tg = tagged(el)
            if rg and tg and tg[1]:
                reg_tags.setdefault(rg, {}).setdefault(tg, set()).add(el["item"])
    out.append("</svg>")
    m = 14
    vb = (box[0] - m, box[1] - m, box[2] - box[0] + 2 * m, box[3] - box[1] + 2 * m)
    out[0] = (f'<svg class="dg" data-dgid="{e(did)}" viewBox="{vb[0]:.0f} {vb[1]:.0f} {vb[2]:.0f} {vb[3]:.0f}" role="img" '
              f'aria-label="{e(dg.get("title"))}">')
    body = "".join(out)
    for rg in regs:
        c = reg_tags.get(rg) or {}
        exp = (T.facets(P).get(tfacet) or {}).get("expect", {}) if tfacet else {}
        rank = {"down": 0, "up": 1, "none": 2}
        spans = "".join(f'<tspan style="fill:{col}">{gl}{len(its)}</tspan> ' for (v, gl, col), its in
                        sorted(c.items(), key=lambda kv: (rank.get(exp.get(kv[0][0]), 9), kv[0][0])))
        body = body.replace(f"@@RGS:{e(rg)}@@", f'<tspan class="rgs" dx="10" style="font-size:11.5px;font-weight:400;fill:#5b6673">薬 {spans}</tspan>' if spans else "")
    for nid in [n for n in nodes if n in node_items or (nodes[n] or {}).get("region")]:     # a box with no drug still belongs to its frame
        its, reg = node_items.get(nid) or set(), (nodes.get(nid) or {}).get("region")
        body = re.sub(r'(<g class="(?:el )?node[^"]*"[^>]*? data-el="' + re.escape(e(nid)) + '"[^>]*? data-dg="' + re.escape(e(did)) + '")',
                      lambda m_: m_.group(1) + (f' data-items="{e(" ".join(sorted(its)))}"' if its else "")
                      + (f' data-reg="{e(reg)}"' if reg else ""), body, count=1)
    for at in focus_at:
        body = re.sub(r'(<g class="(?:el )?node[^"]*)(" [^>]*data-el="' + re.escape(e(at)) + '")', r"\1 in\2", body)
    return body


# Places the hidden marks of a map made with `dynamic=True`: those of the items in `set` ({id: 1}), a stack to a side of
# its node, moved on where they would cover a node or another stack's mark. Used by the 作業台 and by 付録 A.
PLACE_JS = ("<script>(function(){" + 'function clip(ax,ay,bx,by,hw,hh){var dx=bx-ax,dy=by-ay;if(!dx&&!dy)return [ax,ay];var t=Math.min(dx?hw/Math.abs(dx):1e9,dy?hh/Math.abs(dy):1e9);return [ax+dx*t,ay+dy*t];}\n' + 'function nodeBoxes(svg){if(svg._nb)return svg._nb;var NB=[];[].forEach.call(svg.querySelectorAll(\'.node\'),function(n){var r=n.querySelector(\'.shape\');if(!r)return;var b=r.getBBox();NB.push([b.x+b.width/2,b.y+b.height/2,b.width,b.height]);});if(NB.some(function(b){return b[2]>0;}))svg._nb=NB;return NB;}\nfunction hit(a,b){return Math.abs(a[0]-b[0])<(a[2]+b[2])/2+4&&Math.abs(a[1]-b[1])<(a[3]+b[3])/2+3;}\nwindow.dgPlace=function(svg,set){if(!svg)return;var dyn=svg.querySelector(\'.marks-dyn\');if(!dyn)return;var per=+dyn.dataset.per||3;\n [].forEach.call(svg.querySelectorAll(\'.node.in\'),function(n){n.classList.remove(\'in\');});\n var placed=nodeBoxes(svg).slice(),OUT={top:[0,-1],bottom:[0,1],left:[-1,0],right:[1,0]};\n [].forEach.call(dyn.querySelectorAll(\'.stk\'),function(s){\n  var ms=[].slice.call(s.querySelectorAll(\'.mk\')),more=s.querySelector(\'.more\');\n  ms.forEach(function(m){m.classList.remove(\'on\');});more.classList.remove(\'on\');\n  var on=ms.filter(function(m){return set[m.dataset.item];});if(!on.length)return;\n  var els=on.slice(0,14),hid=on.length-els.length;\n  if(hid>0){more.querySelector(\'text\').textContent=\'他 \'+hid+\' 件\';els.push(more);}\n  var x=+s.dataset.x,y=+s.dataset.y,hw=+s.dataset.hw,hh=+s.dataset.hh,side=s.dataset.side,o=OUT[side]||OUT.top;\n  var step=Math.max.apply(null,els.map(function(m){return +m.dataset.w;}))+10, rowsN=Math.floor((els.length-1)/per);\n  els.forEach(function(m,i){var row=Math.floor(i/per),col=i%per,nr=Math.min(per,els.length-row*per),cx,cy,w=+m.dataset.w;\n   if(side===\'top\'){cx=x+(col-(nr-1)/2)*step;cy=y-hh-30-26*row;}\n   else if(side===\'bottom\'){cx=x+(col-(nr-1)/2)*step;cy=y+hh+30+26*row;}\n   else if(side===\'left\'){cx=x-hw-80-step*col;cy=y+(row-rowsN/2)*26;}\n   else{cx=x+hw+80+step*col;cy=y+(row-rowsN/2)*26;}\n   var k=0,bx=cx,by=cy,vert=(side===\'left\'||side===\'right\');\n   while(k<16&&placed.some(function(q){return hit([cx,cy,w,22],q);})){k++;\n    if(vert){cy=by+((k%2)?1:-1)*26*Math.ceil(k/2);}else{cx=bx+o[0]*26*k;cy=by+o[1]*26*k;}}\n   placed.push([cx,cy,w,22]);\n   m.querySelector(\'.bx\').setAttribute(\'transform\',\'translate(\'+cx.toFixed(1)+\' \'+cy.toFixed(1)+\')\');\n   var ln=m.querySelector(\'line\');if(ln){var a=clip(cx,cy,x,y,w/2,11),b=clip(x,y,cx,cy,hw+6,hh+6);\n    ln.setAttribute(\'x1\',a[0].toFixed(1));ln.setAttribute(\'y1\',a[1].toFixed(1));ln.setAttribute(\'x2\',b[0].toFixed(1));ln.setAttribute(\'y2\',b[1].toFixed(1));}\n   m.classList.add(\'on\');});\n  var node=svg.querySelector(\'.node[data-el="\'+s.dataset.at+\'"]\');if(node)node.classList.add(\'in\');});};\n' + "})();</script>")
DYN_CSS = (
    "svg.dg .marks-dyn .mk,svg.dg .marks-dyn .more{display:none}svg.dg .marks-dyn .on{display:inline}"
    "svg.dg .marks-dyn .mk rect{fill:#fff1d6;stroke:#d97706;stroke-width:3}svg.dg .marks-dyn .mk text{font-weight:700;fill:#1d1d1f}"
    "svg.dg .marks-dyn .more rect{fill:#f3f5f7;stroke:#8a96a3}svg.dg .marks-dyn .more text{fill:#5b6673}"
    "svg.dg{overflow:visible}.apksel svg.dg .marks-all{opacity:.14}.apksel svg.dg .node{opacity:.5}.apksel svg.dg .node.in{opacity:1}"
    "svg.dg .node.in .shape{stroke:#d97706;stroke-width:2.5}")
