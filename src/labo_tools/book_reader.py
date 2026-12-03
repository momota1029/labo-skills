"""Reader-facing HTML assembled from a book route."""

from __future__ import annotations

import hashlib
import html
import re
from collections import Counter
from html.parser import HTMLParser
from itertools import groupby
from pathlib import Path

from .book import (BOLD_MD, BY_RE, ID_RE, LIST_LINE, MENTION_RE, Book, BookError, Card, card_environment, card_label,
                   require_route_dependencies, route_outline)
from .book_borrows import OWNER_ID, VERSION, BorrowSnapshots, declarations
from .book_html import INDEX_MACROS, MATHJAX
from .book_review import MATH
from .book_equations import Equations, TEX_REF, display_math, fields
from .reading_page import render_reading_page

FRAGMENT_ASSET = Path(__file__).resolve().parent / "assets/book_reader_links.js"
BORROW_TARGET = "book-borrow-target"

NAMES = {
    "ja": {"axiom": "公理", "corollary": "系", "definition": "定義", "example": "例", "exercise": "演習",
           "lemma": "補題", "proposition": "命題", "theorem": "定理", "convention": "規約", "proof": "証明",
           "solution": "解答", "appendix": "付録"},
    "en": {"axiom": "Axiom", "corollary": "Corollary", "definition": "Definition", "example": "Example",
           "exercise": "Exercise", "lemma": "Lemma", "proposition": "Proposition", "theorem": "Theorem",
           "convention": "Convention", "proof": "Proof", "solution": "Solution", "appendix": "Appendix"},
}
BODY_FIELDS = {
    "A5": ("question",),
}


def _plain(text: str, link, label_to_id: dict[str, str]) -> str:
    text = html.escape(text, quote=False)
    text = BOLD_MD.sub(r"<strong>\1</strong>", text)
    text = re.sub(r"\\textbf\{([^{}]*)\}", r"<strong>\1</strong>", text)
    text = re.sub(r"\\emph\{([^{}]*)\}", r"<em>\1</em>", text)
    text = BY_RE.sub(lambda m: "（" + "、".join(link(cid.strip()) for cid in m[1].split(",")) + "）", text)
    text = MENTION_RE.sub(lambda m: link(m[1]), text)

    def tex_ref(match):
        labels = match[2].split(",")
        if all(label.strip() in label_to_id for label in labels):
            return "、".join(link(label_to_id[label.strip()], match[1]) for label in labels)
        return match[0]

    return TEX_REF.sub(tex_ref, text)


def _blocks(text: str, link, label_to_id: dict[str, str], math_nodes=()) -> str:
    """Format the card's paragraphs and lists while keeping TeX math opaque."""
    math = []

    def hold_math(match):
        math.append(html.escape(match[0], quote=False))
        return f"\x00{len(math) - 1}\x00"

    text = INDEX_MACROS.sub("", MATH.sub(hold_math, text))
    out, lines, items, list_tag, start = [], [], [], "", 1

    def inline(value):
        value = _plain(value, link, label_to_id)
        value = re.sub(r"\x00(\d+)\x00", lambda m: math[int(m[1])], value)
        return re.sub(r"\x01(\d+)\x01", lambda m: math_nodes[int(m[1])], value)

    def flush_paragraph():
        if lines:
            out.append(f'<p>{inline(" ".join(lines))}</p>')
            lines.clear()

    def flush_list():
        if items:
            start_attr = f' start="{start}"' if list_tag == "ol" and start != 1 else ""
            out.append(f"<{list_tag}{start_attr}>" + "".join(f"<li>{inline(item)}</li>" for item in items)
                       + f"</{list_tag}>")
            items.clear()

    for line in text.splitlines():
        match = LIST_LINE.match(line)
        if match and not line.startswith("\\"):
            flush_paragraph()
            tag = "ol" if match[1] else "ul"
            if tag != list_tag:
                flush_list()
                list_tag = tag
            if not items:
                start = int(match[1]) if tag == "ol" else 1
            items.append(match[2])
        elif items and line.strip() and line.startswith((" ", "\t")):
            items[-1] += " " + line.strip()
        else:
            flush_list()
            if line.strip():
                lines.append(line.strip())
            else:
                flush_paragraph()
    flush_list()
    flush_paragraph()
    return "".join(out)


def _identity(card: Card, seen: set[str]) -> str:
    cid = html.escape(card.id)
    anchor = "" if card.id in seen else f' id="{cid}"'
    seen.add(card.id)
    return f'{anchor} data-card="{cid}"'


def _borrow_pins(cards):
    for _, entry in declarations(cards):
        if isinstance(entry, dict) and all(isinstance(entry.get(key), str) for key in ("owner", "card", "version")):
            yield entry["owner"], entry["card"], entry["version"]


class ReaderBorrowTargets(HTMLParser):
    def __init__(self, page: str):
        super().__init__()
        self.anchors = Counter()
        self.card_anchors = set()
        self.pins = set()
        self.feed(page)

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if cid := attrs.get("id"):
            self.anchors[cid] += 1
            if attrs.get("data-card") == cid:
                self.card_anchors.add(cid)
        if tag != "meta" or attrs.get("name") != BORROW_TARGET:
            return
        parts = (attrs.get("content") or "").split()
        if (len(parts) == 3 and OWNER_ID.fullmatch(parts[0]) and ID_RE.fullmatch(parts[1])
                and VERSION.fullmatch(parts[2])):
            self.pins.add(tuple(parts))


def _owner_targets(book, route, shown, consumers):
    snapshots = BorrowSnapshots(book)
    pins = set()
    for consumer in consumers:
        sequence = book.sequence(book.load_route(consumer))
        cards = (book.cards[entry["id"]] for entry in sequence if entry["id"] in book.cards)
        for owner, cid, pin in _borrow_pins(cards):
            if owner != route:
                continue
            if cid not in shown or snapshots.version(owner, cid) != pin:
                raise BookError(f"cannot export {owner}/{cid}: the {consumer} borrow does not match this reader")
            pins.add((owner, cid, pin))
    return "".join(f'<meta name="{BORROW_TARGET}" content="{html.escape(" ".join(pin))}">' for pin in sorted(pins))


def build_reader(book: Book, route: str, *, language: str = "ja", mathjax_bundle: str | None = None,
                 tex_numbers: dict[str, str] | None = None, borrow_targets_for=(),
                 borrow_readers: dict[str, ReaderBorrowTargets] | None = None) -> str:
    """Use the L4 reading order, with the same shared counter as the default TeX build."""
    names = NAMES[language]
    data = book.load_route(route)
    cards = book.cards
    continuous = data.get("continuous_reader", False)
    ja = language == "ja"
    sequence = book.sequence(data)
    require_route_dependencies(book, data, sequence)
    entries = [e for e in sequence if e["id"] in cards and cards[e["id"]].kind.startswith(("A", "B"))]
    shown = {e["id"] for e in entries}
    external = {}
    if borrow_readers:
        targets = {pin: path for path, reader in borrow_readers.items() for pin in reader.pins
                   if pin[1] in reader.card_anchors and reader.anchors[pin[1]] == 1}
        for pin in _borrow_pins(cards[cid] for cid in shown):
            if pin in targets:
                external[pin[1]] = (targets[pin], *pin)
    labels = {card_label(cards[cid]): cid for cid in shown}
    typed = data.get("typed_navigation", False)
    equations = Equations([cards[e["id"]] for e in entries], strict=typed, enabled=typed)
    labels.update({label: label for label in equations.selected})
    tex_numbers = tex_numbers or {}
    outline = route_outline(data, (e["section"] for e in entries))
    numbers = Counter()
    refs = {}
    eq_numbers, equation_count = {}, Counter()
    for entry in entries:
        section = entry["section"]
        for formula in equations.by_card[entry["id"]]:
            label = formula.label
            if label in equations.selected and label not in eq_numbers:
                equation_count[section] += 1
                eq_numbers[label] = tex_numbers.get(label, f"{outline[section]['number']}.{equation_count[section]}")
    for entry in entries:
        card = cards[entry["id"]]
        section = entry["section"]
        env = card_environment(card)
        if env:
            numbers[section] += 1
            prefix = outline[section]["number"]
            number = tex_numbers.get(card_label(card), f"{prefix}.{numbers[section]}")
            refs.setdefault(card.id, f"{names.get(env, env)} {number}")
        elif card.kind == "A6":
            refs[card.id] = str(card.meta.get("title") or names["convention"])

    def link(cid, style="cref"):
        if cid in eq_numbers:
            number = eq_numbers[cid]
            label = number if style == "ref" else f"({number})" if style == "eqref" else (
                f"式({number})" if language == "ja" else f"Equation ({number})")
        else:
            label = refs.get(cid, str(cards[cid].meta.get("title") or cid) if cid in cards else cid)
        label = html.escape(label)
        if cid in shown or cid in eq_numbers:
            return f'<a class="ref" href="#{html.escape(cid)}">{label}</a>'
        if cid in external:
            path, owner, _, version = external[cid]
            return (f'<a class="ref book-borrow-ref" href="{html.escape(path)}#{cid}" '
                    f'title="{owner}" data-borrow-version="{version}">{label}</a>')
        return label

    def content(card, keys):
        marked = []

        def emit(formula):
            kind = "display" if formula.display else "inline"
            math = display_math(formula)
            def ref_in_math(match):
                ids = [label.strip() for label in match[2].split(",")]
                if not all(label in eq_numbers for label in ids):
                    return match[0]
                return r",\ ".join(r"\href{#" + label + "}{" +
                    (f"({eq_numbers[label]})" if match[1] != "ref" else eq_numbers[label]) + "}" for label in ids)
            math = html.escape(TEX_REF.sub(ref_in_math, math), quote=False)
            left, right = (r"\[", r"\]") if formula.display else (r"\(", r"\)")
            id_attr = f' id="{formula.label}"' if formula.label not in seen_equations else ""
            seen_equations.add(formula.label)
            marked.append(f'<span class="book-equation equation-{kind}"{id_attr}>'
                          f'{left}{math}{right}<a class="equation-number" href="#{formula.label}">'
                          f'({eq_numbers[formula.label]})</a></span>')
            return f"\x01{len(marked) - 1}\x01"

        text = "\n\n".join(equations.rewrite(card, key, emit) for key in keys if card.sections.get(key))
        return _blocks(text, link, labels, marked)

    def credit(card):
        attribution = card.meta.get("source_attribution")
        if attribution and card.kind in ("A2", "A3"):
            label = "出典" if ja else "Source"
            return f'<p class="cite"><strong>{label}</strong>　{html.escape(str(attribution))}</p>'
        return ""

    def proof_steps(card):
        return content(card, (key for key in fields(card) if key in ("steps", "body"))) + credit(card)

    def proof_guide(card):
        if continuous:
            return guidance(card, (key for key in fields(card) if key == "overview"),
                            identity=f' data-card="{html.escape(card.id)}"')
        return guidance(card, (key for key in fields(card) if key in ("overview", "pattern")),
                        identity=f' data-card="{html.escape(card.id)}"')

    def proof(card, title, *, intro=""):
        label = "証明を閉じる" if ja else "Close proof"
        close = f'<button type="button" class="book-proof-close" data-close-proof>{label}</button>' if continuous else ""
        before = "" if continuous else proof_guide(card)
        return (f'{before}<details class="proof"{_identity(card, seen)}><summary>{title}</summary>'
                f'{intro}{proof_steps(card)}{close}</details>')

    def guidance(card, keys, *, identity=""):
        labels = {key: ja_label if ja else en for key, ja_label, en in card.template.optional}
        return "".join(f'<div class="book-guidance"{identity}><strong>{labels[key]}</strong>{content(card, (key,))}</div>'
                       for key in keys if card.sections.get(key))

    def statement(card, *, key=False):
        env = card_environment(card) or "convention"
        heading = html.escape(refs.get(card.id, names.get(env, env)))
        title = str(card.meta.get("title") or "") if env != "convention" else ""
        label = f'<span class="kname">{heading}</span>'
        if title:
            label += f'（{html.escape(title)}）'
        visible = fields(card) if card.legacy else BODY_FIELDS.get(card.kind, fields(card))
        identity = _identity(card, seen)
        css = " book-key" if key else ""
        parts = [f'<article class="card k-{html.escape(env)}{css}"{identity}><header>{label}</header>',
                 f'<div class="stmt">{content(card, (field for field in visible if field != "application"))}</div>']
        if "application" in visible:
            parts.append(guidance(card, ("application",)))
        parts.append(credit(card))
        if card.kind == "A5" and card.sections.get("solution"):
            parts.append(f'<details class="proof"><summary>{names["solution"]}</summary>'
                         f'{content(card, ("solution",))}</details>')
        return parts

    toc, body, seen, seen_equations = [], [], set(), set()
    main_name, detail_name, index_name = (("通読", "付録 A　詳読・証明", "カード索引") if ja else
                                         ("Reading", "Appendix A · Details and proofs", "Card index"))
    details, reading_started = [], False
    proofs_by_claim = {}
    if continuous:
        all_key_ids = {item["card"] for section in data["sections"] for item in section["items"]
                       if item.get("reader_main")}
        for cid in dict.fromkeys(e["id"] for e in entries):
            candidate = cards[cid]
            if candidate.kind == "A3" and (owner := candidate.meta.get("proves")):
                proofs_by_claim.setdefault(owner, []).append(candidate)
        body.append('<nav class="book-reader-nav" aria-label="' + ("読書の案内" if ja else "Reading navigation") + '">')
        if data["sections"] and data["sections"][0]["preface"]:
            body.append(f'<a href="#book-preface">{"まえがき" if ja else "Preface"}</a>')
        body.append(f'<a href="#book-reading">{main_name}</a><a href="#book-details">{detail_name}</a>'
                    f'<a href="#book-card-index">{index_name}</a></nav>')
    for section, group in groupby(entries, key=lambda e: e["section"]):
        view = outline[section]
        current = data["sections"][section] if section < len(data["sections"]) else None
        preface = continuous and current is not None and current["preface"]
        if continuous and not preface and not reading_started:
            body.append(f'<h2 id="book-reading">{main_name}</h2>')
            toc.append(f'<a class="toc-chapter" href="#book-reading">{main_name}</a>')
            reading_started = True
        if (chapter := view.get("chapter")) and not preface and (not continuous or current is not None):
            ordinal = chapter["number"]
            if chapter.get("appendix"):
                prefix = f"{names['appendix']} {ordinal}"
            else:
                prefix = f"第{ordinal}章" if ja else f"Chapter {ordinal}"
            heading = chapter["title"]
            title = html.escape(f"{prefix}　{heading}" if heading else prefix)
            target = f"chapter-{chapter['id']}"
            toc.append(f'<a class="toc-chapter" href="#{target}">{title}</a>')
            body.append(f'<h2 id="{target}">{title}</h2>')
        heading = view["title"]
        if heading is None:
            heading = names["appendix"] if view.get("legacy_appendix") else ("補足資料" if ja else "Supplement")
        target = "book-preface" if preface else view["id"]
        title = html.escape(heading if preface else f"{view['number']}　{heading}")
        level = "h3" if (data.get("hierarchical") or continuous) and not preface else "h2"
        css = ' class="toc-section"' if data.get("hierarchical") or (continuous and not preface) else ""
        if not continuous or current is not None:
            toc.append(f'<a{css} href="#{target}">{title}</a>')
            body.append(f'<{level} id="{target}">{title}</{level}>')
        items = [cards[e["id"]] for e in group]
        if continuous:
            key_ids = {item["card"] for item in (current or {}).get("items", ()) if item.get("reader_main")}
            supplements = []
            for index, card in enumerate(items):
                if card.kind.startswith("B") and current is not None:
                    keys = fields(card)
                    identity = _identity(card, seen)
                    lead = index == 0 and card.kind in ("B1", "B5") and not preface
                    label = "この節で分かること" if ja else "What this section establishes"
                    start = f'<strong>{label}</strong>' if lead else ""
                    css = " reader-section-lead" if lead else ""
                    body.append(f'<section class="prose{css}"{identity}>{start}{content(card, keys)}</section>')
                elif card.id in key_ids and card.kind != "A3":
                    body.extend(statement(card, key=True))
                    for proof_card in proofs_by_claim.get(card.id, ()):
                        if proof_card.id in seen:
                            continue
                        body.append(proof_guide(proof_card))
                        label = "詳しい証明" if ja else "Full proof"
                        body.append(proof(proof_card, label))
                    body.append("</article>")
                else:
                    supplements.append(card)
            if supplements:
                appendix = [f'<details class="book-detail-fold" id="detail-{target}"><summary>{title}</summary>']
                if current is not None:
                    label = "この節の通読に戻る" if ja else "Return to this section"
                    body.append(f'<p class="book-detail-link"><a href="#detail-{target}">{detail_name}</a></p>')
                    appendix.append(f'<p class="book-detail-link"><a href="#{target}">{label}</a></p>')
                for card in supplements:
                    if card.kind == "A3":
                        owner = card.meta.get("proves")
                        if owner in all_key_ids:
                            appendix.append(f'<p class="book-detail-link">{link(card.id)}</p>')
                        else:
                            title = f'{names["proof"]} {html.escape(refs[owner])}' if owner in refs else names["proof"]
                            claim = f'<p class="book-detail-link">{link(owner)}</p>' if owner else ""
                            appendix.append(proof(card, title, intro=claim + proof_guide(card)))
                    elif card.kind.startswith("B"):
                        appendix.append(f'<section class="prose"{_identity(card, seen)}>{content(card, fields(card))}</section>')
                    else:
                        appendix.extend(statement(card))
                        appendix.append("</article>")
                details.extend((*appendix, "</details>"))
            continue
        index = 0
        while index < len(items):
            card = items[index]
            index += 1
            if card.kind.startswith("B"):
                ident = _identity(card, seen)
                body.append(f'<section class="prose"{ident}>{content(card, fields(card))}</section>')
            elif card.kind == "A3":
                owner = str(card.meta.get("proves", ""))
                title = f'{names["proof"]} {link(owner)}' if owner else names["proof"]
                body.append(proof(card, title))
            else:
                body.extend(statement(card))
                while index < len(items) and items[index].kind == "A3" and items[index].meta.get("proves") == card.id:
                    following = items[index]
                    body.append(proof(following, names["proof"]))
                    index += 1
                body.append("</article>")
    if continuous:
        if not reading_started:
            body.append(f'<h2 id="book-reading">{main_name}</h2>')
        toc.append(f'<a class="toc-chapter" href="#book-details">{detail_name}</a>')
        body.extend((f'<h2 id="book-details">{detail_name}</h2>', *details))
        toc.append(f'<a class="toc-chapter" href="#book-card-index">{index_name}</a>')
        body.append(f'<h2 id="book-card-index">{index_name}</h2>')
    def index_term(term):
        # Index metadata uses the same inline TeX notation as the card body.
        value = html.escape(term)
        return re.sub(r"\$([^$]+)\$", lambda m: r"\(" + m[1] + r"\)", value)

    terms, formulas, patterns = [], [], []
    for cid in dict.fromkeys(e["id"] for e in entries):
        card = cards[cid]
        if "pattern" in fields(card) and (pattern := card.sections.get("pattern")):
            patterns.append((pattern, pattern, cid))
        for key, target_list in (("index", terms), ("formula_index", formulas)):
            for item in card.meta.get(key) or []:
                item = item if isinstance(item, dict) else {"term": item}
                target = item.get("target") or cid
                target_list.append((item.get("reading") or item["term"], item["term"], target))
    catalog_title = "定義・定理・演習一覧" if ja else "Definitions, theorems and exercises"
    groups = (
        ("term-index", "用語索引" if ja else "Term index", terms),
        # Proof patterns are internal production guidance, not part of the
        # continuous reader. Keep them available in non-continuous catalogs.
        ("proof-pattern-index", "証明の手筋索引" if ja else "Proof techniques",
         [] if continuous else patterns),
        ("formula-index", "記号・主要式索引" if ja else "Formula index", formulas),
        ("statement-index", catalog_title, [(str(i).zfill(8), cards[cid].meta.get("title") or cid, cid)
            for i, cid in enumerate(dict.fromkeys(e["id"] for e in entries))
            if card_environment(cards[cid])]),
        ("equation-index", "数式番号一覧" if ja else "Equation numbers",
         [(str(i).zfill(8), "", label) for i, label in enumerate(eq_numbers)]),
    )
    for target, title, items in groups:
        if items:
            toc.append(f'<a href="#{target}">{title}</a>')
            level = "h3" if continuous else "h2"
            body.append(f'<{level} id="{target}">{title}</{level}><ul class="book-index">')
            for _, term, cid in sorted(items):
                body.append(f'<li>{index_term(str(term))} {link(cid)}</li>')
            body.append("</ul>")
    text = "\n".join(body)
    heading = html.escape(str(data["title"]))
    digest = hashlib.sha256(f"{heading}\n{text}".encode()).hexdigest()[:12]
    style = ("<style>.equation-display{display:block;position:relative;padding-inline-end:3.6em}"
             ".equation-display .equation-number{position:absolute;right:0;top:50%;transform:translateY(-50%)}"
             ".equation-inline .equation-number{font-size:.76em;vertical-align:super;padding-inline-start:.18em}"
             ".book-index li{margin-block:.3em}"
             ".book-guidance{margin-block:.75em;padding-inline-start:.85em;border-inline-start:2px solid currentColor}"
             ".book-guidance p{margin-block:.25em 0}"
             ".book-reader-nav{display:flex;flex-wrap:wrap;gap:.35em 1.25em;margin:1em 0 2em;font-size:.85em}"
             ".reader-section-lead{border-inline-start:3px solid var(--rule);padding-inline-start:1em}"
             ".reader-section-lead p{margin-top:.4em}"
             ".card.book-key{border-width:0 0 0 3px;border-radius:0;margin:1.35em 0}"
             ".book-detail-link{font-size:.85em}.book-detail-fold{margin:1em 0}"
             ".book-detail-fold>summary,.card.book-key>.proof>summary{cursor:pointer;color:var(--accent);font-weight:600}"
             ".book-proof-close{font:inherit;font-size:.85em;padding:.25em .7em;cursor:pointer;"
             "border:1px solid var(--rule);border-radius:4px;background:var(--box);color:var(--fg)}"
             "@media(pointer:coarse){.book-proof-close{min-height:44px}}</style>")
    page = render_reading_page(heading, language, "".join(toc), style + text, mathjax=MATHJAX,
                               mathjax_bundle=mathjax_bundle, width_em=36, version=f"{route} / {digest}")
    if borrow_targets_for:
        page = page.replace("</head>", _owner_targets(book, route, shown, borrow_targets_for) + "</head>", 1)
    script = FRAGMENT_ASSET.read_text(encoding="utf-8")
    return page.removesuffix("</body></html>") + f"<script>\n{script}</script></body></html>"
