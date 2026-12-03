# -*- coding: utf-8 -*-
"""通読（一部抜粋）: a reading assembled from a request instead of read from a saved point.

A point is a reading someone stands behind: its sections were written, checked and anchored. An extract is
what you get when you say what you want to see — a target, a compound, a direction, the cases that
conflict, a word — and the pool answers with the part of the survey that matches, in the order you ask for.
It is not saved and it makes no claim of its own: no 言いたいこと, no new fact. What it shows is

  - the sections whose key statements match (sections are cards that read on their own, so any selection
    of them reads);
  - for a matching statement no section carries, a **簡易** section drawn straight from its card — the
    statement, what does the work in it, its figure, its note, and the words it uses opened in place;
  - at its foot, what it does not say outright and what shows the opposite, computed as for any reading.

Facets come from the project's own schema (the roles it declared, with their labels) plus direction, class
(共通 / 条件つき / 食い違い / 単独) and source. The orders offered are those the project's data can support:
along the pathway when it has figures, conflicts first, strongest first, easiest first when it has rungs,
newest sources first when sources have a year. A good extract is promoted to a point: `new-section` writes
the draft of a section for a 簡易 one, and the page prints the point's card for the rest. Built from the
project; nothing is fetched."""
import html as H
import json
import re
import urllib.parse as U
from collections import Counter, OrderedDict
from pathlib import Path

import lit
import paper_html
import prose
import reader_html as R
import tags
import walk_html

e = R.e

NONFACET = ("q", "order", "rel")      # parts of a request that are not a facet: words, the order of sections, how the relation table is grouped
LIST_FACET = "list"          # the item's own class in the table the project started from (not from the papers)
ROLE_FACETS = ("target", "item", "system")           # what walk_html.claim_facets reads out of the scope
CLASS_RANK = {"conflict": 0, "conditional": 1, "common": 2, "single": 3, "gap": 4}
STRONG_RANK = {"common": 0, "conditional": 1, "single": 2, "conflict": 3, "gap": 4}
ORDER_LABELS = OrderedDict([
    ("given", "札の並び"), ("upstream", "地図の上流から"), ("conflict", "食い違いを先に"),
    ("strong", "強い順（共通 → 条件つき → 単独）"), ("easy", "やさしい順（前提の語だけの節から）"),
    ("newest", "新しい資料から")])


# ------------------------------------------------------------------ facets
def words(P):
    """The project's own names for what the pages speak of: the subject (the item), the key role (what the item is
    related to), and the two columns of their relation: the key the table gives the item, the key the papers name."""
    rl = P.schema.get("role_labels") or {}
    sub, key = P.schema["subject"], P.schema.get("key_role", "target")
    item, k = str(rl.get(sub, sub)), str(rl.get(key, key))
    return {"item": item, "key": k, "list_key": f"一覧での{k}", "paper_key": f"文献が名指す{k}", "pair": f"二つの{k}"}


def facet_labels(P):
    rl = P.schema.get("role_labels") or {}
    sub, ctx, key = P.schema["subject"], P.schema.get("context"), P.schema.get("key_role", "target")
    out = OrderedDict([("target", rl.get(key, key)), ("item", rl.get(sub, sub)),
                       ("system", rl.get(ctx, ctx) if ctx else "系"), ("direction", "向き"),
                       ("class", "分類"), ("source", "資料")])
    if list_classes(P):
        out = OrderedDict([("list", f"一覧での{rl.get(key, key)}")] + list(out.items()))
    for f, t in tags.facets(P).items():          # the user's own columns (a screen result): after the list's class
        out[f] = str(t.get("label") or f)
        out.move_to_end(f, last=False)
    if pathway_index(P)[1]:
        out["pathway"] = "Pathway（Reactome）"
    return out


def pathway_index(P, top=80):
    """({gene: [pathway id]}, {pathway id: name}) for the pathways worth asking for: the most-cited ones that are
    not named for a disease, a mutation or an immune cell (the survey is about muscle cells)."""
    def make():
        import pathway_table as PT
        rows = [r for r in PT.table(P, 2) if not PT.is_disease(r["name"])][:top]
        genes, names = {}, {}
        for r in rows:
            names[r["id"]] = r["name"]
            for g in r["genes"]:
                genes.setdefault(g, []).append(r["id"])
        return genes, names
    return _memo(P, "_x_pwindex", make)


def list_classes(P):
    """The class each item has in the table the project was started from (a vendor's catalogue column
    naming what it acts on): {class: [item, ...]}. It is not a statement from a paper, so it can name a
    class no paper mentions — which is the point: every class of the list gets its own extract, and one
    no paper covers says so instead of vanishing."""
    out = OrderedDict()
    for r in P.records.values():
        if r.get("kind") != "description":
            continue
        v = r.get("value") or {}
        i = (r.get("about") or {}).get(P.schema["subject"])
        for t in [v.get("target")] + list(v.get("also_targets") or []):
            t = str(t or "").strip()
            if t and i and i not in out.setdefault(t, []):
                out[t].append(i)
    return out


def list_names(P):
    """Which names a statement's key role may carry for each class of the list (`pool/list-targets.yaml`,
    {class: [name, ...]}): a paper that stops the same target with another drug, or with a knockdown,
    names the target, not the list's compound. Optional; a class without an entry matches through its
    items alone."""
    d = lit.load_yaml(P.root / "pool/list-targets.yaml", {}) or {}
    return {str(k): [str(x) for x in (v if isinstance(v, list) else [v])] for k, v in d.items()}


def claim_row(P, cid, steps=None):
    """What a statement is about, as a request would name it."""
    f = {k: list(v) for k, v in walk_html.claim_facets(P, cid).items()}
    c = P.claims[cid]
    f["class"] = [lit.classify(P, c.fm)]
    pg, pn = pathway_index(P)
    if pn:
        import pathway_table as PT
        ids = []
        for g in PT.claim_genes(P, cid):
            for pid in pg.get(g, []):
                if pid not in ids:
                    ids.append(pid)
        f["pathway"] = ids
    lc = list_classes(P)
    if lc:
        names = list_names(P)
        mine = set()
        for t in f.get("target") or []:
            mine |= keys_of_value(P, "target", t)
        f["list"] = [t for t, its in lc.items()
                     if set(its) & set(f.get("item") or [])
                     or any(keys_of_value(P, "target", n) & mine for n in names.get(t, []))]
    for tf in tags.facets(P):
        vs = []
        for i in f.get("item") or []:
            v = tags.value_of(P, tf, i)
            if v not in vs:
                vs.append(v)
        f[tf] = vs or [tags.UNTAGGED]
    srcs = []
    for rid in P.deps(cid) or []:
        r = P.records.get(rid)
        if r and r.get("src") and r["src"] not in srcs:
            srcs.append(r["src"])
    f["source"] = srcs
    return f


def keys_of_value(P, facet, v):
    """What a facet value stands for: a family of the key role stands for its members, so asking for the
    family `p38` also takes the statements about `p38α/β` or `MAPK14`."""
    if facet == "target":
        return set(P.key_members(v)) | {v}
    return {v}


def matches(P, facet, wanted, have):
    """Does a statement's values for a facet include one of the wanted ones?"""
    if facet != "target":
        return bool(set(wanted) & set(have))
    mine = set()
    for t in have:
        mine |= keys_of_value(P, facet, t)
    return any(keys_of_value(P, facet, w) & mine for w in wanted)


def facet_values(P, rows):
    """Every value of every facet that some statement has, with how many statements match it (a family
    counts the statements of its members), most first."""
    out = OrderedDict((k, Counter()) for k in facet_labels(P))
    for f in rows.values():
        for k in out:
            out[k].update(f.get(k) or [])
    for v in (list_classes(P) if "list" in out else {}):
        out["list"].setdefault(v, 0)               # a class no statement mentions is still offered
    for tf in tags.facets(P):
        for v, _l in tags.values(P, tf):
            out[tf].setdefault(v, 0)
    tg = out["target"]
    for v in list(tg):
        tg[v] = sum(1 for f in rows.values() if matches(P, "target", [v], f.get("target") or []))
    return out


def value_label(P, facet, v):
    if facet == "class":
        return lit.CLASS_JA.get(v, v)
    if facet == "direction":
        return P.direction_ja(v)
    if facet == "source":
        return R.src_label(P, v)
    if facet == "item":
        return R.item_name(P, v)
    if facet == "pathway":
        return pathway_index(P)[1].get(v, v)
    if facet in tags.facets(P):
        return tags.label_of(P, facet, v)
    return v


# ------------------------------------------------------------------ the request
def parse(query):
    """A request from a query string or a dict: facet values (repeatable), words `q`, an order."""
    if isinstance(query, str):
        query = U.parse_qs(query)
    q = {k: ([v] if isinstance(v, str) else list(v)) for k, v in dict(query).items()}
    req = {k: [x for x in v if x] for k, v in q.items() if k not in NONFACET}    # any facet, a tag included
    req["q"] = " ".join(q.get("q", [])).strip()
    req["order"] = (q.get("order") or [""])[0]
    req["rel"] = (q.get("rel") or [""])[0] if (q.get("rel") or [""])[0] in ("target", "item") else ""
    return {k: v for k, v in req.items() if v}


def words_of(P, cid):
    c = P.claims[cid]
    return "\n".join(str(v) for v in c.secs.values()) + "\n" + " ".join(
        sum([v if isinstance(v, list) else [v] for v in (c.get("scope") or {}).values()], []))


def expand_word(P, w):
    """A word of the request and the other names of the same explained thing (washout → 洗い流し)."""
    out = {w.lower()}
    tid = {k.lower(): t for k, t in lit.term_words(P).items()}.get(w.lower())
    if tid:
        out |= {k.lower() for k, t in lit.term_words(P).items() if t == tid}
    return out


def select(P, req, rows):
    """The statements a request matches: every named facet must match (any one of its values), every
    word must occur in the statement, its note or its scope, or name something it is about."""
    out = []
    ws = req.get("q", "").split()
    for cid, f in rows.items():
        if any(not matches(P, k, req[k], f.get(k) or []) for k in req if k not in NONFACET and req.get(k)):
            continue
        if ws:
            hay = words_of(P, cid) + " " + " ".join(sum(f.values(), []))
            for t in f.get("target") or []:
                hay += " " + " ".join(P.key_members(t))
            hay = hay.lower()
            if any(not any(x in hay for x in expand_word(P, w)) for w in ws):
                continue
        out.append(cid)
    return out


def describe(P, req, order):
    lab = facet_labels(P)
    bits = [f"{lab[k]} ＝ " + "・".join(value_label(P, k, v) for v in req[k])
            for k in lab if req.get(k)]
    if req.get("q"):
        bits.append(f"言葉 ＝ {req['q']}")
    return "条件：" + ("　／　".join(bits) if bits else "（絞らない：全部）") + "　／　並び：" + ORDER_LABELS.get(order, order)


# ------------------------------------------------------------------ the sections
def autolink(P, text):
    """Our own note with the first occurrence of each explained word opened where it stands."""
    words = sorted(lit.term_words(P).items(), key=lambda kv: -len(kv[0]))
    known = lit.assumed(P)
    done = set()
    for w, tid in words:
        if tid in done or lit.term_level(P, P.terms[tid]) in known:
            continue
        parts = lit.LINK_RE.split(text)
        links = [m.group(0) for m in lit.LINK_RE.finditer(text)]
        for k, seg in enumerate(parts):
            if lit.mentions(w, seg):
                j = seg.find(w)
                parts[k] = seg[:j] + f"[[{tid}|{w}]]" + seg[j + len(w):]
                done.add(tid)
                break
        if tid in done:
            out = parts[0]
            for n, lk in enumerate(links):
                out += lk + parts[n + 1]
            text = out
    return text, done


def bare_section(P, cid):
    """A statement no section carries, drawn from its card alone."""
    c = P.claims[cid]
    said = (c.secs.get("文") or cid).strip()
    title = re.split(r"[。．]", said)[0][:34]
    note, _ = autolink(P, str(c.secs.get("注") or ""))
    _, used = autolink(P, said + "\n" + str(c.secs.get("要点") or "") + "\n" + str(c.secs.get("注") or ""))
    terms = "　".join(f"[[{t}]]" for t in sorted(used))
    read = [{"claim": cid}] + ([{"text": "この文で使う語：" + terms}] if terms else [])
    return {"id": f"bare-{cid}", "title": title, "main": [cid], "also": [], "read": read,
            "card": False, "note": note, "bare": True}


def cover(P, chosen):
    """Section cards with a matching key statement, then a 簡易 section for each match they leave out."""
    chosen = list(chosen)
    secs, covered = [], set()
    for sid, c in P.sections.items():
        mains = list(c.get("main") or [])
        hit = [m for m in mains if m in chosen]
        if hit:
            secs.append(lit._section(sid, c.fm, True, c.secs.get("注") or ""))
            covered |= set(hit)
    secs += [bare_section(P, cid) for cid in chosen if cid not in covered]
    return secs


# ------------------------------------------------------------------ the order
def available_orders(P, steps):
    keys = ["given"]
    if any(st.get("diagram") for st in steps.values()):
        keys.append("upstream")
    keys += ["conflict", "strong"]
    if len({lit.term_level(P, t) for t in P.terms.values()}) > 1:      # words on more than one rung
        keys.append("easy")
    if any((s.get("year") or None) for s in (c.fm for c in P.sources.values())):
        keys.append("newest")
    return keys


def claim_year(P, cid):
    ys = [P.sources[P.records[r]["src"]].get("year") for r in (P.deps(cid) or [])
          if r in P.records and P.records[r].get("src") in P.sources]
    ys = [int(y) for y in ys if isinstance(y, (int, str)) and str(y).isdigit()]
    return max(ys) if ys else 0


def rung_of(P, text):
    """The highest rung of the words a text uses: how much a reader must already know to read it."""
    ladder = lit.levels(P)
    top = 0
    for w, tid in lit.term_words(P).items():
        if lit.mentions(w, text):
            lv = lit.term_level(P, P.terms[tid])
            top = max(top, ladder.index(lv) if lv in ladder else 0)
    return top


def sort_sections(P, secs, key, steps):
    def claims(s):
        return [c for c in s["main"] if c in P.claims]
    pos = {s["id"]: i for i, s in enumerate(secs)}
    if key == "upstream":
        def k(s):
            xs = [(steps[c].get("dgi", 99), steps[c].get("y") or 0) for c in claims(s) if c in steps and steps[c].get("diagram")]
            return (min(xs) if xs else (99, 0), pos[s["id"]])
    elif key == "conflict":
        k = lambda s: (min((CLASS_RANK.get(lit.classify(P, P.claims[c].fm), 9) for c in claims(s)), default=9), pos[s["id"]])
    elif key == "strong":
        k = lambda s: (min((STRONG_RANK.get(lit.classify(P, P.claims[c].fm), 9) for c in claims(s)), default=9), pos[s["id"]])
    elif key == "easy":
        k = lambda s: (rung_of(P, "\n".join(str(i.get("text") or "") for i in s["read"]) + "\n"
                               + "\n".join(str(P.claims[c].secs.get("文") or "") for c in claims(s))), pos[s["id"]])
    elif key == "newest":
        k = lambda s: (-max((claim_year(P, c) for c in claims(s)), default=0), pos[s["id"]])
    else:
        k = lambda s: pos[s["id"]]
    return sorted(secs, key=k)


# ------------------------------------------------------------------ the result
def _memo(P, name, make):
    """Computed once per loaded project (a server answers many requests from one load)."""
    if not hasattr(P, name):
        setattr(P, name, make())
    return getattr(P, name)


def assemble(P, req, steps=None, rows=None):
    steps = steps if steps is not None else _memo(P, "_x_steps", lambda: walk_html.walk_data(P))
    rows = rows if rows is not None else _memo(P, "_x_rows", lambda: {c: claim_row(P, c, steps) for c in P.claims})
    avail = available_orders(P, steps)
    order = req.get("order") if req.get("order") in avail else "given"
    chosen = select(P, req, rows)
    secs = sort_sections(P, cover(P, chosen), order, steps)
    return {"req": req, "order": order, "chosen": chosen, "sections": secs, "steps": steps, "rows": rows,
            "bare": [s for s in secs if s.get("bare")], "avail": avail}


def draft_point(res):
    ids = [s["id"] for s in res["sections"] if s["card"]]
    bare = [s["main"][0] for s in res["sections"] if s.get("bare")]
    body = ("---\nid: pt-（名前）\nkind: point\norder: given\nsections: [" + ", ".join(ids) + "]\n---\n\n"
            "## 言いたいこと\n（一行で。この組み合わせが何を言うのかを、自分の言葉で）\n\n## なぜそう言えるか\n（任意）\n")
    todo = "".join(f"python3 <skill>/scripts/lit.py --root <project> new-section --claim {c}\n" for c in bare)
    return body, todo


def searched_block(P, names, lc):
    """What was searched for the items of these classes, from the search ledgers: each search, its date and
    hits, and how its hits were decided (counts by the rule that decided them). Shown when the class has
    no statement of its own, so an empty class says what was looked for rather than only that nothing was found."""
    mine = {i for t in names for i in lc.get(t, [])}
    rows = []
    for sid, sd in sorted(P.searches.items()):
        if not mine & set(sd.get("items") or []):
            continue
        hits = sd.get("hits") or {}
        dec = sd.get("decisions") or {}
        inc = sum(1 for d in dec.values() if isinstance(d, dict) and d.get("decision") == "include")
        by = Counter((d.get("screen") or "") for d in dec.values() if isinstance(d, dict) and d.get("decision") != "include")
        why = "、".join(f"{k} {n}" for k, n in by.most_common(3))
        rows.append(f"<tr><td>{e(sid)}</td><td>{e(str(sd.get('date') or ''))}</td><td>{len(hits)}</td><td>{inc}</td>"
                    f"<td>{e(why)}</td></tr>")
    if not rows:
        return ""
    return ('<section class="tail" id="t-searched"><h2>この分類について調べたこと</h2>'
            f'<p class="quiet">一覧の{words(P)["item"]}の名前、{words(P)["key"]}の名前、供給元の製品ページにある別名と化学名で、PubMed と PMC を検索した記録。'
            '当たった論文は、すべて判断と理由が台帳に書いてある。</p>'
            '<div style="overflow-x:auto"><table style="font-size:.85em"><tr><th>検索</th><th>日付</th><th>当たった件数</th><th>取り込んだ</th>'
            f'<th>取り込まなかった理由（多い順）</th></tr>{"".join(rows)}</table></div></section>')


def members_block(P, res):
    """For a request naming a class of the list: the list's own items of that class, and for each how
    many statements the survey has about it. A class no paper covers shows its items with none."""
    req = res["req"]
    names = req.get("list") or []
    if not names:
        return ""
    lc = list_classes(P)
    said = Counter()
    for cid in res["chosen"]:
        for i in res["rows"][cid].get("item") or []:
            said[i] += 1
    rows_html, n_with = [], 0
    for t in names:
        for i in lc.get(t, []):
            n = sum(1 for c, f in res["rows"].items() if i in (f.get("item") or []))
            n_with += 1 if n else 0
            rows_html.append(f'<li>{e(R.item_name(P, i))}　<span class="quiet">'
                             + (f"この{words(P)['item']}についての文 {n} 件" if n else f"この{words(P)['item']}についての文はまだない") + "</span></li>")
    if not rows_html:
        return ""
    return searched_block(P, names, lc) + (f'<section class="tail" id="t-members"><h2>一覧のこの分類にある{words(P)["item"]}</h2>'
            f'<p class="quiet">{len(rows_html)} 個のうち、その{words(P)["item"]}自身についての文があるのは {n_with} 個。'
            f'同じ{words(P)["key"]}を別の手段で止めた論文の文は、上の節にある。一覧の分類は表の列そのままで、論文の主張ではない。</p>'
            f'<ul>{"".join(rows_html)}</ul></section>')


def request_items(P, req):
    """The items a request names at item level (an item, a tag, a class of the list), in the project's order;
    None when it names none of these."""
    got = None
    lc = list_classes(P)
    for k, vs in req.items():
        if k in tags.facets(P):
            ids = set(tags.items_with(P, k, vs))
        elif k == "list":
            ids = set(sum((lc.get(v, []) for v in vs), []))
        elif k == "item":
            ids = set(vs)
        else:
            continue
        got = ids if got is None else got & ids
    return None if got is None else [i["id"] for i in P.items or [] if isinstance(i, dict) and i["id"] in got]


OV_CSS = """<style>
.ov{margin:1.2em 0}.ov .fx{border:1px solid var(--line,#ddd);border-radius:8px;background:#fff;padding:4px}
.ov svg.dg{width:100%;height:auto}.ov svg.dg .marks-group{display:none}
.ov svg.dg .el:not(.mk){opacity:.5}.ov svg.dg .node{opacity:.5}.ov svg.dg .node.in{opacity:1}
.ov svg.dg .node.in .shape{stroke:#d97706;stroke-width:2.5}
.ov svg.dg .el.mk.out{opacity:.16}.ov svg.dg .el.mk.in{opacity:1}
.ov svg.dg .el.mk.in rect{fill:#fff1d6;stroke:#d97706;stroke-width:3}.ov svg.dg .el.mk.in text{font-weight:700}
.ov .cap{font-size:.85em;color:var(--muted,#76736d)}
</style>"""


def overview_block(P, items):
    """The whole map with this reading's items lit and every other item of the list faded, so that the group
    is seen against the whole: where it sits, and what lies around it. The map taken is the one with most
    of the items' marks; none, or no map with marks of theirs, gives nothing."""
    import diagram_svg
    want = set(items)
    best, n_best = None, 0
    for did, dg in P.diagrams.items():
        marks = diagram_svg.all_interventions(P, dg)
        n = len({m.get("item") for m in marks if m.get("item") in want})
        if n > n_best:
            best, n_best, n_all = did, n, len({m.get("item") for m in marks})
    if not best:
        return ""
    dg = P.diagrams[best]
    svg = diagram_svg.svg(P, best, dg, focus=want)
    return (f'<figure class="ov" id="t-overview">{OV_CSS}<div class="fx">{svg}</div>'
            f'<p class="cap">全体図：<b>{e(dg.get("title") or best)}</b>。明るい印はこの読みの{words(P)["item"]} {n_best} 個'
            f'（読みの {len(want)} 個のうち地図に置けたもの）、薄い印は一覧のほかの{words(P)["item"]}（地図にある {n_all - n_best} 個）。'
            f'印はどの{words(P)["key"]}に付いているかを示す。</p></figure>')


def search_status(P):
    """{item: {searches, found, included}}: how many searches named the item, how many papers they found and how many
    of those were taken in (the search ledger, read as it stands)."""
    out = {}
    for sr in P.searches.values():
        inc = sum(1 for d in (sr.get("decisions") or {}).values() if isinstance(d, dict) and d.get("decision") == "include")
        for it in sr.get("items") or []:
            o = out.setdefault(it, {"searches": 0, "found": 0, "included": 0})
            o["searches"] += 1
            o["found"] += int(sr.get("count") or 0)
            o["included"] += inc
    return out


def relations(P, items, rows):
    """For each item: the class it has in the table the project started from (the target the list gives it), the
    targets the statements about it name, how many statements, which way their records go, and whether the two
    targets agree. The list's target and the papers' target are kept apart: they can differ."""
    import excerpt
    lc = list_classes(P)
    names = list_names(P)
    cls_of = {}
    for t, its in lc.items():
        for i in its:
            cls_of.setdefault(i, []).append(t)
    lit_t = {}
    for cid, f in rows.items():
        if P.claims[cid].kind != "claim":
            continue
        for i in f.get("item") or []:
            for t in f.get("target") or []:
                lit_t.setdefault(i, Counter())[t] += 1
    out = []
    ss = search_status(P)
    for i in items:
        lt = excerpt.literature(P, i)
        lst = cls_of.get(i, [])
        got = lit_t.get(i, Counter())
        mine = set()
        for t in got:
            mine |= keys_of_value(P, "target", t)
        agree = any(keys_of_value(P, "target", n) & mine for c in lst for n in names.get(c, []) + [c])
        W = words(P)
        state = ("文なし" if not lt["claims"] else f"{W['list_key']}どおり" if agree
                 else f"文献の{W['key']}は別" if got and lst else f"{W['key']}を言っていない" if not got else "")
        out.append({"item": i, "list": lst, "lit": [t for t, _n in got.most_common(4)], "claims": lt["claims"],
                    "dirs": lt["dirs"], "state": state,
                    "search": ss.get(i) or {"searches": 0, "found": 0, "included": 0}})
    return out


def search_text(s):
    return "まだ検索していない" if not s["searches"] else f"検索 {s['searches']} 回：当たった {s['found']}・取り込んだ {s['included']}"


def relation_block(P, res, items, href, by="target"):
    """The relation of drugs and targets as a table at the head of a reading: grouped by the target the list gives
    (the drugs of one target side by side) or by drug."""
    rel = relations(P, items, res["rows"])
    if not rel:
        return ""
    chosen = set(res["chosen"])
    facs = list(tags.facets(P))

    def row(r):
        i = r["item"]
        first = next((c for c in r["claims"] if c in chosen), None)
        name = f'<a href="{e(href(first))}">{e(R.item_name(P, i))}</a>' if first else e(R.item_name(P, i))
        cells = "".join(f"<td>{e(tags.label_of(P, f, tags.value_of(P, f, i)))}</td>" for f in facs)
        dirs = "・".join(P.direction_ja(d) for d in sorted(r["dirs"], key=lambda d: walk_html.DIRECTION_ORDER.index(d) if d in walk_html.DIRECTION_ORDER else 9))
        return (f"<tr><td>{name}</td>{cells}<td>{e('・'.join(r['list']) or '—')}</td><td>{e('・'.join(r['lit']) or '—')}</td>"
                f"<td>{e(dirs) or '—'}</td><td>{len(r['claims'])}</td><td>{e(r['state'])}</td><td>{e(search_text(r['search']))}</td></tr>")
    W = words(P)
    head = (f"<tr><th>{e(W['item'])}</th>" + "".join(f"<th>{e(str(tags.facets(P)[f].get('label') or f))}</th>" for f in facs)
            + f"<th>{e(W['list_key'])}</th><th>{e(W['paper_key'])}</th><th>向き</th><th>文</th><th>{e(W['pair'])}</th><th>検索</th></tr>")
    if by == "item":
        rows_html = "".join(row(r) for r in sorted(rel, key=lambda r: R.item_name(P, r["item"]).lower()))
    else:
        grp = {}
        for r in rel:
            grp.setdefault((r["list"] or [f"（一覧に{words(P)['key']}の分類がない）"])[0], []).append(r)
        ncol = 8 + len(facs)
        rows_html = "".join(
            f'<tr><th colspan="{ncol}" style="text-align:left;background:#f3f0e8">{e(t)} <span class="note">{len(rs)} 個</span></th></tr>'
            + "".join(row(r) for r in sorted(rs, key=lambda r: (-len(r["claims"]), R.item_name(P, r["item"]).lower())))
            for t, rs in sorted(grp.items(), key=lambda kv: (-sum(len(r["claims"]) for r in kv[1]), -len(kv[1]), kv[0])))   # where the papers say most first
    qs = U.urlencode([(k, x) for k, v in res["req"].items() if k not in ("rel",) for x in ([v] if isinstance(v, str) else v)], doseq=True)
    sw = "・".join(f'<a href="/extract?{e(qs)}&amp;rel={k}">{lab}</a>' if (by != k) else f"<b>{lab}</b>"
                   for k, lab in (("target", f"{W['key']}ごと"), ("item", f"{W['item']}ごと")))
    return (f'<section class="tail" id="t-relations"><h2>{e(W["item"])}と{e(W["key"])}の関係</h2>'
            f'<p class="quiet">並び：{sw}。「{e(W["list_key"])}」は、あなたの表が{e(W["item"])}に付けた{e(W["key"])}。'
            f'「{e(W["paper_key"])}」は、その{e(W["item"])}についての文が名指す{e(W["key"])}。二つが違うこと自体が、この調べものの見どころになる。'
            f'向きは文の根拠の記録が示すもの。</p><div style="overflow-x:auto"><table style="font-size:.85em">{head}{rows_html}</table></div></section>')


def items_block(P, res, items):
    """Every item the reading is about with what the pool holds for it — also the ones with no statement, so
    that the reading covers the whole group and an item the pool is silent on says so."""
    import excerpt
    facs = list(tags.facets(P))
    head = "".join(f"<th>{e(str(tags.facets(P)[f].get('label') or f))}</th>" for f in facs)
    rows_html, silent = [], 0
    for i in items:
        lt = excerpt.literature(P, i)
        silent += 0 if lt["claims"] else 1
        cells = "".join(f"<td>{e(tags.label_of(P, f, tags.value_of(P, f, i)))}</td>" for f in facs)
        cls = "・".join(f"{lit.CLASS_JA.get(c, c)} {n}" for c, n in Counter(lt["classes"]).most_common())
        dirs = "・".join(P.direction_ja(d) for d in sorted(lt["dirs"], key=lambda d: walk_html.DIRECTION_ORDER.index(d) if d in walk_html.DIRECTION_ORDER else 9))
        rows_html.append(f"<tr><td>{e(R.item_name(P, i))}</td>{cells}<td>{len(lt['claims'])}</td>"
                         f"<td>{e(cls) or '—'}</td><td>{e(dirs) or '—'}</td></tr>")
    IL = words(P)["item"]
    return (f'<section class="tail" id="t-items"><h2>この読みの{IL}</h2>'
            f'<p class="quiet">{len(items)} 個のうち、その{IL}自身についての文があるのは {len(items) - silent} 個。'
            '表の列は一覧そのままで、論文の主張ではない。向きは文の根拠の記録が示すもの。</p>'
            f'<div style="overflow-x:auto"><table style="font-size:.85em"><tr><th>{IL}</th>{head}<th>文</th><th>分類</th><th>向き</th></tr>'
            + "".join(rows_html) + "</table></div></section>")


def page(P, req, steps=None, rows=None, items=None, title=None, note=None):
    """The extract as a paper in the shared reading layout, with no 言いたいこと of its own. `items` (a list of
    item ids) adds the table of every item, with or without statements; `title` and `note` name an excerpt."""
    res = assemble(P, req, steps, rows)
    if items is None:
        items = request_items(P, res["req"])
    secs = res["sections"]
    says = list(res["chosen"])
    for s in secs:                       # the claims a section carries beyond the chosen ones count too
        says += [c for c in s["main"] + s["also"] if c in P.claims and c not in says]
    sec_html, mains = paper_html.sections_html(P, secs, res["steps"], None)
    href = (lambda i: f"#key-{i}" if i in mains else f"appendix-a.html#a-{i}")
    n_bare = len(res["bare"])
    desc = describe(P, res["req"], res["order"])
    if title:
        desc = f"{title}（{len(items or [])} 個）" + (f"　{note}" if note else "") + "　／　並び：" + ORDER_LABELS.get(res["order"], res["order"])
    lead = (f'<p class="lead">{e(desc)}。該当する文 {len(res["chosen"])} 件。節 {len(secs) - n_bare} 個'
            + (f'と、節がないので文のカードから起こした簡易の節 {n_bare} 個' if n_bare else "")
            + "。これは主張を持たない抜粋で、地の文のない節は新しい事実を足していない。</p>")
    if not secs:
        lead += ('<p class="quiet">この条件に合う文はない。空白の文と検索の台帳は '
                 '<a href="appendix-a.html#a-gaps">付録 A</a> にある。</p>')
    body_draft, todo = draft_point(res)
    keep = ('<section class="tail" id="t-keep"><h2>この組み合わせを通読として残す</h2>'
            '<p class="quiet">点のカードの雛形。言いたいことを自分の言葉で書き、検査を通すと通読になる。</p>'
            f'<pre>{e(body_draft)}</pre>'
            + (f'<p class="quiet">簡易の節を札にするには、地の文を書くための雛形を出す：</p><pre>{e(todo)}</pre>' if todo else "")
            + "</section>")
    orders = {"この並び": [s["id"] for s in secs]}
    qs = U.urlencode([(k, x) for k, v in res["req"].items() if k != "order" for x in ([v] if isinstance(v, str) else v)], doseq=True)
    back = ('<p>並びを変える：' + "・".join(
        f'<a href="/extract?{e(qs)}&amp;order={k}">{e(ORDER_LABELS[k])}</a>' for k in res["avail"]) + "</p>"
        f'<p><a href="extract.html?{e(qs)}">条件を変える</a>・<a href="appendix-a.html">付録 A</a>・'
        '<a href="appendix-b.html">付録 B</a>・<a href="appendix-c.html">付録 C</a>・<a href="reading.html">通読の一覧</a></p>')
    rel = relation_block(P, res, items, href, res["req"].get("rel") or "target") if items else ""
    body = (lead + rel + (overview_block(P, items) if items else "") + f'<div id="secs">{sec_html}</div>' + (items_block(P, res, items) if items is not None else "")
            + members_block(P, res) + paper_html.tail(P, None, None, says, href) + keep
            + f'<script type="application/json" id="orders">{json.dumps(orders, ensure_ascii=False)}</script>' + R.READ_JS)
    toc = paper_html.toc_html(P, secs, None, orders, back)
    ptitle = title or "通読（一部抜粋）"
    return paper_html.render_page(P, ptitle, e(ptitle), body, toc), res


# ------------------------------------------------------------------ the tab
def slug(v):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", str(v)).strip("-") or "x"


def declared(P):
    """Roles for which extracts are made ahead of time: only those the project declared in
    `[reader].extract_by`, which a person chose after being asked — there is no default."""
    by = list((P.cfg.get("reader") or {}).get("extract_by") or [])
    return [r for r in by if r in facet_labels(P)]


FORM_JS = """<script>
(function(){
var note=document.getElementById('nolive');
if(location.protocol==='file:'||location.hostname.indexOf('github')>=0){note.hidden=false;}
var q=new URLSearchParams(location.search), D=JSON.parse(document.getElementById('xdata').textContent);
var box={};document.querySelectorAll('#xform input[name=item]').forEach(function(c){box[c.value]=c;});
document.querySelectorAll('#xform input[type=checkbox]').forEach(function(c){
  if((q.getAll(c.name)||[]).indexOf(c.value)>=0)c.checked=true;});
if(q.get('q'))document.getElementById('xq').value=q.get('q');
if(q.get('order'))document.getElementById('xo').value=q.get('order');
document.querySelectorAll('.xfilter').forEach(function(f){f.addEventListener('input',function(){
  var s=f.value.toLowerCase();f.parentNode.querySelectorAll('label').forEach(function(l){
    l.style.display=l.textContent.toLowerCase().indexOf(s)<0?'none':'';});});});
/* a tag value (the screen's up, down, ...) ticks the items it marks; the items are what the request names */
function relation(){var rows=[],n=0;D.order.forEach(function(i){var c=box[i];if(!c||!c.checked)return;n++;var r=D.items[i];
  rows.push('<tr><td>'+r.name+'</td><td>'+r.tag+'</td><td>'+(r.list||'—')+'</td><td>'+(r.lit||'—')+'</td><td>'+r.n+'</td><td>'+r.state+'</td><td>'+r.search+'</td></tr>');});
 document.getElementById('xrel').innerHTML=n?'<p class="note">チェックの付いた'+D.L.item+' '+n+' 個</p><div style="overflow-x:auto"><table style="font-size:.85em"><tr><th>'+D.L.item+'</th><th>'+D.taglabel+'</th><th>'+D.L.list_key+'</th><th>'+D.L.paper_key+'</th><th>文</th><th>'+D.L.pair+'</th><th>検索</th></tr>'+rows.join('')+'</table></div>':'<p class="note">'+D.L.item+'にチェックを付けると、ここに、その'+D.L.item+'と'+D.L.key+'の関係が出る。</p>';}
document.querySelectorAll('#xform input.xtag').forEach(function(c){
  c.removeAttribute('name');     /* a helper: the request is made of the items */
  c.addEventListener('change',function(){var its=(D.tags[c.dataset.facet]||{})[c.dataset.value]||[];its.forEach(function(i){if(box[i])box[i].checked=c.checked;});relation();});});
document.getElementById('xform').addEventListener('change',function(ev){if(ev.target.name==='item')relation();});
document.getElementById('xall').addEventListener('click',function(ev){var m=ev.target.dataset.act;if(!m)return;ev.preventDefault();
  D.order.forEach(function(i){if(box[i])box[i].checked=(m==='all');});relation();});
relation();
})();
</script>"""


def tab_page(P, pregenerated, steps=None, rows=None):
    steps = steps if steps is not None else walk_html.walk_data(P)
    rows = rows if rows is not None else {c: claim_row(P, c, steps) for c in P.claims}
    vals = facet_values(P, rows)
    lab = facet_labels(P)
    groups = []
    ids = [i["id"] for i in P.items or [] if isinstance(i, dict)]
    tagf = list(tags.facets(P))

    def group(f, cnt, title, shut=False, helper=False):
        boxes = "".join(
            f'<label><input type="checkbox" name="{f}" value="{e(v)}"{f" class=xtag data-facet={f} data-value={chr(34)}{e(v)}{chr(34)}" if helper else ""}> '
            f'{e(value_label(P, f, v))} <span class="note">{n}</span></label>' for v, n in cnt)
        many = len(cnt) > 8
        return (f'<details class="xg"{" open" if (not shut and (not many or f in ("item", "list"))) else ""}>'
                f'<summary>{e(title)}（{len(cnt)}）</summary>'
                + ('<input class="xfilter" placeholder="絞り込み">' if many else "")
                + (f'<p class="note" id="xall"><a href="#" data-act="all">すべてチェック</a>　<a href="#" data-act="none">すべて外す</a></p>' if f == "item" and not shut else "")
                + f'<div class="xbox">{boxes}</div></details>')
    for f, cnt in vals.items():
        if not cnt:
            continue
        if f == "item":                        # the drugs of the list (every one, with or without statements) are what is ticked
            mine = sorted(ids, key=lambda i: (-cnt.get(i, 0), R.item_name(P, i).lower()))
            groups.insert(len(tagf), group(f, [(i, cnt.get(i, 0)) for i in mine], f"{lab[f]}（一覧）"))
            rest = [(v, n) for v, n in cnt.most_common() if v not in set(ids)]
            if rest:
                groups.append(group(f, rest, f"{lab[f]}（一覧にない名前）", shut=True))
            continue
        groups.append(group(f, cnt.most_common(), lab[f], shut=f in ("target", "pathway", "system", "source"), helper=f in tagf))
    import excerpt
    rel = {r["item"]: r for r in relations(P, ids, rows)}
    tf0 = tagf[0] if tagf else None
    xd = {"L": words(P), "order": [i for i in sorted(ids, key=lambda i: R.item_name(P, i).lower())],
          "tags": {f: {v: excerpt.marked(P, f, v) for v, _l in tags.values(P, f)} for f in tagf},
          "taglabel": str(tags.facets(P)[tf0].get("label") or tf0) if tf0 else "",
          "items": {i: {"name": H.escape(R.item_name(P, i)), "tag": H.escape(tags.label_of(P, tf0, tags.value_of(P, tf0, i))) if tf0 else "",
                        "list": H.escape("・".join(rel[i]["list"])), "lit": H.escape("・".join(rel[i]["lit"])),
                        "n": len(rel[i]["claims"]), "state": rel[i]["state"],
                        "search": search_text(rel[i]["search"]), "s": rel[i]["search"]["searches"]} for i in ids}}
    avail = available_orders(P, steps)
    opts = "".join(f'<option value="{k}">{e(ORDER_LABELS[k])}</option>' for k in avail)
    pre = ""
    if pregenerated:
        pre = ("<h3 class=\"sec\">作り置いた抜粋</h3><p class=\"note\">サーバーなしでも読める。"
               + "　".join(f'<a href="{e(f)}">{e(t)}</a>' for f, t in pregenerated) + "</p>")
    css = (".xg{background:#fff;border:1px solid var(--line);border-radius:8px;margin:8px 0;padding:0 12px}"
           ".xg summary{cursor:pointer;padding:8px 0;font-weight:600}.xbox{display:flex;flex-wrap:wrap;gap:4px 14px;"
           "padding:4px 0 10px;max-height:14em;overflow:auto}.xbox label{font-size:13px;white-space:nowrap}"
           ".xfilter{margin:0 0 6px;padding:3px 8px;font-size:13px;width:14em}"
           "#xform .row{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:10px 0}")
    return (f"<style>{R.CSS}{css}</style><div class=\"rdr\" style=\"max-width:980px\">{R.tabs('extract')}"
            '<h2>通読（一部抜粋）</h2><p class="note">見たいものを言うと、それに合う節を集めて、頼んだ並びで通読にする。'
            '保存した通読と違い、その場で組んだもので、自分の言いたいことは持たない。節のない文は、文のカードから起こした'
            '「簡易」の節で出る。</p>'
            '<p id="nolive" class="note" hidden>この画面から組むには、<code>lit.py serve</code> で開く。ファイルのままでは、'
            '下の作り置きだけ読める。</p>'
            f'<form id="xform" method="get" action="/extract">{"".join(groups)}'
            f'<h3 class="sec">チェックした{words(P)["item"]}と{words(P)["key"]}の関係</h3><div id="xrel"></div>'
            '<div class="row"><label>言葉　<input id="xq" name="q" placeholder="例：BRD4  washout  p38"></label>'
            f'<label>並び　<select id="xo" name="order">{opts}</select></label>'
            '<button type="submit">この条件で読む</button></div></form>'
            + pre + f'</div><script type="application/json" id="xdata">{json.dumps(xd, ensure_ascii=False)}</script>{FORM_JS}')


CHUNK = 40      # items to a page when a group is read whole: a page of a whole large group is too heavy to open


def group_pages(P, out, role, steps, rows, chunk):
    """The reading of every value of a tag: one page per value, or parts of `chunk` items when the group is
    large. Returns [(file name, label, items, claim count)]."""
    done = []
    for v, label in tags.values(P, role):
        its = tags.items_with(P, role, [v])
        if not its:
            continue
        parts = [its[k:k + chunk] for k in range(0, len(its), chunk)] if len(its) > chunk else [None]
        for k, part in enumerate(parts, 1):
            base = f"extract-{role}-{slug(v)}"
            if part is None:
                html, res = page(P, {role: [v]}, steps, rows)
                name, lab = base + ".html", label
            else:
                lab = f"{label}（{k}/{len(parts)}）"
                html, res = page(P, {"item": part, "order": "given"}, steps, rows, items=part,
                                 title=f"{tags.facets(P)[role].get('label') or role}：{lab}")
                name = f"{base}-p{k}.html"
            (out / name).write_text(html, encoding="utf-8")
            done.append((name, lab, part or its, len(res["chosen"])))
    return done


def all_index(P, groups, excerpts):
    """The whole list as an index: every item with what the pool holds for it, and the readings of the
    groups and the excerpts, so that nothing of the list is left out and no page has to hold it all."""
    every = [i["id"] for i in P.items or [] if isinstance(i, dict)]
    lis = "".join(f'<li><a href="{e(n)}">{e(lab)}</a>　<span class="quiet">{len(its)} 個・文 {nc} 件</span></li>'
                  for n, lab, its, nc in groups)
    ex = "".join(f'<li><a href="{e(n)}">{e(lab)}</a></li>' for n, lab in excerpts)
    body = ('<p class="lead">一覧のすべての%s（%d 個）。表にないものも含む。一つの頁に全部は載せず、'
            '表の値ごと（大きい群は %d 個ずつ）の通読に分けた。</p>' % (words(P)["item"], len(every), CHUNK)
            + f'<section class="tail" id="t-groups"><h2>群ごとの通読</h2><ul>{lis}</ul></section>'
            + (f'<section class="tail" id="t-excerpts"><h2>一部抜粋</h2><ul>{ex}</ul></section>' if ex else "")
            + items_block(P, None, every))
    toc = '<p><a href="#t-groups">群ごと</a>・<a href="#t-excerpts">一部抜粋</a>・<a href="#t-items">全項目の表</a></p><p><a href="extract.html">通読（一部抜粋）へ</a></p>'
    return paper_html.render_page(P, "全項目の通読", e("全項目の通読"), body, toc)


def build(P, out, steps=None):
    """The tab page and, for the roles the project declared, an extract for every value of each."""
    out.mkdir(parents=True, exist_ok=True)
    steps = steps if steps is not None else walk_html.walk_data(P)
    rows = {c: claim_row(P, c, steps) for c in P.claims}
    reader = P.cfg.get("reader") or {}
    chunk = int(reader.get("chunk") or CHUNK)
    pages, pre, groups = [], [], []
    want_all = bool(reader.get("extract_all"))
    for role in dict.fromkeys(declared(P) + (list(tags.facets(P)) if want_all else [])):
        if role in tags.facets(P):
            for name, lab, its, nc in group_pages(P, out, role, steps, rows, chunk):
                pages.append(out / name); pre.append((name, f"{tags.facets(P)[role].get('label') or role}：{lab}"))
                groups.append((name, f"{tags.facets(P)[role].get('label') or role}：{lab}", its, nc))
            continue
        for v, _n in facet_values(P, rows)[role].most_common():
            html, res = page(P, {role: [v]}, steps, rows)
            name = f"extract-{role}-{slug(v)}.html"
            (out / name).write_text(html, encoding="utf-8")
            pages.append(out / name)
            pre.append((name, value_label(P, role, v)))
    import excerpt
    exs = []
    for ex in excerpt.load(P):
        items = [i for i in ex.get("items") or [] if P.item(i)]
        html, res = page(P, {"item": items, "order": ex.get("order") or "conflict"}, steps, rows,
                         items=items, title=f"抜粋：{ex.get('label') or ex['id']}", note=ex.get("note"))
        name = f"extract-ex-{slug(ex['id'])}.html"
        (out / name).write_text(html, encoding="utf-8")
        pages.append(out / name); pre.append((name, "抜粋：" + str(ex.get("label") or ex["id"])))
        exs.append((name, f"{ex.get('label') or ex['id']}（{len(items)} 個）"))
    if reader.get("workbench"):                            # the groups on one page, switched in place
        import workbench
        pages.append(workbench.build(P, out, steps, rows)); pre.insert(0, ("workbench.html", "作業台（切り替え）"))
    if want_all:                                           # every item of the list, in groups or not
        (out / "extract-all.html").write_text(all_index(P, groups, exs), encoding="utf-8")
        pages.append(out / "extract-all.html"); pre.insert(0, ("extract-all.html", "全項目（目次）"))
    import atlas_html
    title = (P.cfg.get("project") or {}).get("title") or "literature-harness"
    f = out / "extract.html"
    f.write_text(atlas_html.page("通読（一部抜粋）", tab_page(P, pre, steps, rows), title, reader=True), encoding="utf-8")
    keep = {p.name for p in pages}
    for old in out.glob("extract-*.html"):           # a reading of a value that is no longer asked for is not kept
        if old.name not in keep:
            old.unlink()
    return [f] + pages


def new_section(P, cid, sid=None):
    """The draft of a section for a statement: the places to write, and the figure the harness already
    knows to draw. It does not pass the checks until the author has written it."""
    c = P.claims[cid]
    sid = sid or "sec-" + re.sub(r"^cl-", "", cid)
    path = P.root / "pool/sections" / f"{sid}.md"
    if path.exists():
        raise SystemExit(f"{path} がすでにある")
    steps = walk_html.walk_data(P)
    dg = (steps.get(cid) or {}).get("diagram")
    said = (c.secs.get("文") or "").strip()
    body = ("---\nid: " + sid + "\nkind: section\ntitle: （この節が何についてか、名前を入れて書く）\n"
            f"main: [{cid}]\nread:\n- text: |-\n    （この文を読む前に要る説明を、自分の言葉で。語は [[tm-…]] で開く）\n"
            + (f"- diagram: {dg}\n- text: |-\n    （この図が何を示しているかを一文で）\n" if dg else "")
            + f"- claim: {cid}\n- text: |-\n    （この文が何を言い、どこまでしか言えないかを、自分の言葉で）\n---\n"
            f"## 注\n（任意。文の内容：{said[:60]}…）\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path
