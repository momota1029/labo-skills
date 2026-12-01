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
import walk_html

e = R.e

LIST_FACET = "list"          # the item's own class in the table the project started from (not from the papers)
ROLE_FACETS = ("target", "item", "system")           # what walk_html.claim_facets reads out of the scope
CLASS_RANK = {"conflict": 0, "conditional": 1, "common": 2, "single": 3, "gap": 4}
STRONG_RANK = {"common": 0, "conditional": 1, "single": 2, "conflict": 3, "gap": 4}
ORDER_LABELS = OrderedDict([
    ("given", "札の並び"), ("upstream", "地図の上流から"), ("conflict", "食い違いを先に"),
    ("strong", "強い順（共通 → 条件つき → 単独）"), ("easy", "やさしい順（前提の語だけの節から）"),
    ("newest", "新しい資料から")])


# ------------------------------------------------------------------ facets
def facet_labels(P):
    rl = P.schema.get("role_labels") or {}
    sub, ctx, key = P.schema["subject"], P.schema.get("context"), P.schema.get("key_role", "target")
    out = OrderedDict([("target", rl.get(key, key)), ("item", rl.get(sub, sub)),
                       ("system", rl.get(ctx, ctx) if ctx else "系"), ("direction", "向き"),
                       ("class", "分類"), ("source", "資料")])
    if list_classes(P):
        out = OrderedDict([("list", f"一覧での{rl.get(key, key)}")] + list(out.items()))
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
    return v


# ------------------------------------------------------------------ the request
def parse(query):
    """A request from a query string or a dict: facet values (repeatable), words `q`, an order."""
    if isinstance(query, str):
        query = U.parse_qs(query)
    q = {k: ([v] if isinstance(v, str) else list(v)) for k, v in dict(query).items()}
    req = {k: [x for x in q.get(k, []) if x] for k in ("pathway", "list", "target", "item", "system", "direction", "class", "source")}
    req["q"] = " ".join(q.get("q", [])).strip()
    req["order"] = (q.get("order") or [""])[0]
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
        if any(not matches(P, k, req[k], f.get(k) or []) for k in ("pathway", "list", "target", "item", "system", "direction", "class", "source")
               if req.get(k)):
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
                             + (f"この化合物についての文 {n} 件" if n else "この化合物についての文はまだない") + "</span></li>")
    if not rows_html:
        return ""
    return ('<section class="tail" id="t-members"><h2>一覧のこの分類にある化合物</h2>'
            f'<p class="quiet">{len(rows_html)} 個のうち、その化合物自身についての文があるのは {n_with} 個。'
            '同じ標的を別の薬や遺伝子操作で止めた論文の文は、上の節にある。一覧の分類は表の列そのままで、論文の主張ではない。</p>'
            f'<ul>{"".join(rows_html)}</ul></section>')


def page(P, req, steps=None, rows=None):
    """The extract as a paper in the shared reading layout, with no 言いたいこと of its own."""
    res = assemble(P, req, steps, rows)
    secs = res["sections"]
    says = list(res["chosen"])
    for s in secs:                       # the claims a section carries beyond the chosen ones count too
        says += [c for c in s["main"] + s["also"] if c in P.claims and c not in says]
    sec_html, mains = paper_html.sections_html(P, secs, res["steps"], None)
    href = (lambda i: f"#key-{i}" if i in mains else f"appendix-a.html#a-{i}")
    n_bare = len(res["bare"])
    desc = describe(P, res["req"], res["order"])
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
    body = (lead + f'<div id="secs">{sec_html}</div>' + members_block(P, res) + paper_html.tail(P, None, None, says, href) + keep
            + f'<script type="application/json" id="orders">{json.dumps(orders, ensure_ascii=False)}</script>' + R.READ_JS)
    toc = paper_html.toc_html(P, secs, None, orders, back)
    title = "通読（一部抜粋）"
    return paper_html.render_page(P, title, e(title), body, toc), res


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
var q=new URLSearchParams(location.search);
document.querySelectorAll('#xform input[type=checkbox]').forEach(function(c){
  if((q.getAll(c.name)||[]).indexOf(c.value)>=0)c.checked=true;});
if(q.get('q'))document.getElementById('xq').value=q.get('q');
if(q.get('order'))document.getElementById('xo').value=q.get('order');
document.querySelectorAll('.xfilter').forEach(function(f){f.addEventListener('input',function(){
  var s=f.value.toLowerCase();f.parentNode.querySelectorAll('label').forEach(function(l){
    l.style.display=l.textContent.toLowerCase().indexOf(s)<0?'none':'';});});});
})();
</script>"""


def tab_page(P, pregenerated, steps=None, rows=None):
    steps = steps if steps is not None else walk_html.walk_data(P)
    rows = rows if rows is not None else {c: claim_row(P, c, steps) for c in P.claims}
    vals = facet_values(P, rows)
    lab = facet_labels(P)
    groups = []
    for f, cnt in vals.items():
        if not cnt:
            continue
        boxes = "".join(
            f'<label><input type="checkbox" name="{f}" value="{e(v)}"> {e(value_label(P, f, v))} '
            f'<span class="note">{n}</span></label>' for v, n in cnt.most_common())
        many = len(cnt) > 8
        groups.append(f'<details class="xg"{" open" if (not many or f in ("target", "list")) else ""}>'
                      f'<summary>{e(lab[f])}（{len(cnt)}）</summary>'
                      + ('<input class="xfilter" placeholder="絞り込み">' if many else "")
                      + f'<div class="xbox">{boxes}</div></details>')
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
            '<div class="row"><label>言葉　<input id="xq" name="q" placeholder="例：BRD4  washout  p38"></label>'
            f'<label>並び　<select id="xo" name="order">{opts}</select></label>'
            '<button type="submit">この条件で読む</button></div></form>'
            + pre + f"</div>{FORM_JS}")


def build(P, out, steps=None):
    """The tab page and, for the roles the project declared, an extract for every value of each."""
    out.mkdir(parents=True, exist_ok=True)
    steps = steps if steps is not None else walk_html.walk_data(P)
    rows = {c: claim_row(P, c, steps) for c in P.claims}
    pages, pre = [], []
    for role in declared(P):
        for v, _n in facet_values(P, rows)[role].most_common():
            html, res = page(P, {role: [v]}, steps, rows)
            name = f"extract-{role}-{slug(v)}.html"
            (out / name).write_text(html, encoding="utf-8")
            pages.append(out / name)
            pre.append((name, value_label(P, role, v)))
    import atlas_html
    title = (P.cfg.get("project") or {}).get("title") or "literature-harness"
    f = out / "extract.html"
    f.write_text(atlas_html.page("通読（一部抜粋）", tab_page(P, pre, steps, rows), title), encoding="utf-8")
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
