"""`labo book ...`: command line for the book card system (see book.py, book_ops.py, book_review.py)."""

from __future__ import annotations

import json
from os.path import relpath
from pathlib import Path
from urllib.parse import quote

import yaml

from . import book as bk
from . import book_ops as ops
from . import book_review as rev
from . import book_receipt as receipts
from . import book_rounds as rounds
from . import book_sharing as sharing
from .book import Book, BookError
from .book_borrows import BorrowSnapshots

DEFAULT_ROOT = "local/materials/book"
LOCAL_MATHJAX = "local/cache/mathjax/3.2.2/tex-svg-full.js"
ACTIONS = ("check", "status", "search", "new", "anchor", "borrow", "closure", "impact", "graph", "outline", "render", "read", "html",
           "show", "list", "merge", "rename", "retire", "restructure", "deps", "promote", "reject",
           "review-input", "review-scope", "review-delta", "record-review", "review-receipt", "leak-check", "next", "release", "place", "share",
           "pool-export", "pool-verify")


def register(areas, add_workspace) -> None:
    parser = areas.add_parser("book", help="card system for books: shared pool, routes, graph views, intake review")
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ACTIONS:
        sub = actions.add_parser(name)
        add_workspace(sub)
        sub.add_argument("--root", default=DEFAULT_ROOT, help=f"book root, workspace-relative (default {DEFAULT_ROOT})")
        sub.add_argument("--format", choices=("text", "json"), default="text")
        if name in ("check", "status", "borrow", "graph", "outline", "render", "read", "html", "deps", "review-input", "leak-check", "list", "next"):
            sub.add_argument("--route", required=name in ("borrow", "graph", "outline", "render", "read", "html", "review-input", "next"),
                             help="route slug")
        if name == "share":
            sub.add_argument("--route", required=True)
            sub.add_argument("--cards-file", help="one reader card or used borrowed prerequisite ID per line")
            mode = sub.add_mutually_exclusive_group()
            mode.add_argument("--preview", metavar="DIR", help="write local copies of the selected reader cards")
            mode.add_argument("--record", metavar="UNIT", help="record the versions listed in --checked")
            mode.add_argument("--verify-ready", action="store_true", help="check the route for shared export")
            sub.add_argument("--checked", help="one reviewed ID and reader SHA-256 per line")
        if name == "pool-export":
            sub.add_argument("--cards-file", required=True, help="one fact-card ID per line")
            mode = sub.add_mutually_exclusive_group()
            mode.add_argument("--preview", metavar="DIR", help="write exact portable cards for local review")
            mode.add_argument("--record", metavar="UNIT", help="record exact reviewed versions under --route")
            mode.add_argument("--out", metavar="DIR", help="write a verified portable pool package")
            sub.add_argument("--route", help="route that records checked portable cards")
            sub.add_argument("--checked", help="one reviewed card ID and portable SHA-256 per line")
            sub.add_argument("--version", help="package version for --out")
            sub.add_argument("--terms", help="file containing reuse terms for --out")
        if name == "pool-verify":
            sub.add_argument("--package", required=True, help="portable pool package directory")
            sub.add_argument("--against", help="existing book root to compare for ID conflicts")
        if name in ("closure", "impact", "graph", "html"):
            sub.add_argument("--candidates", action="store_true",
                             help="also follow requires_candidates (unconfirmed dependency candidates)")
        if name == "search":
            sub.add_argument("query")
            sub.add_argument("--limit", type=int, default=8)
            sub.add_argument("--kind", action="append", help="restrict to a card kind (repeatable)")
        if name == "new":
            sub.add_argument("kind")
            sub.add_argument("id")
            sub.add_argument("--title", default="")
            sub.add_argument("--variant")
            sub.add_argument("--area", dest="pool_area", help="pool directory for a fact card")
            sub.add_argument("--route")
            sub.add_argument("--decision", help="after the pool search: reuse | variant:<id> | new")
            sub.add_argument("--reason")
            sub.add_argument("--proves", help="proof (A3): the claim it proves")
            sub.add_argument("--target", help="finding (D1): the card it is about")
            sub.add_argument("--severity", choices=bk.SEVERITY)
            sub.add_argument("--summary", help="finding (D1): one-line statement")
        if name == "borrow":
            sub.add_argument("id", help="prerequisite card in the owning route")
        if name in ("anchor", "closure", "impact", "show", "restructure"):
            sub.add_argument("ids", nargs="+")
        if name == "list":
            sub.add_argument("--kind")
            sub.add_argument("--area", dest="list_area")
            sub.add_argument("--status")
            sub.add_argument("--stale", action="store_true")
            sub.add_argument("--legacy", action="store_true")
            sub.add_argument("--limit", type=int, default=0)
        if name in ("merge", "rename", "retire"):
            sub.add_argument("--apply", action="store_true", help="do it (default: print the plan)")
        if name == "merge":
            sub.add_argument("keep")
            sub.add_argument("drop")
        if name == "rename":
            sub.add_argument("old")
            sub.add_argument("new")
        if name == "retire":
            sub.add_argument("id")
            sub.add_argument("--reason", required=True)
            sub.add_argument("--force", action="store_true")
        if name == "deps":
            sub.add_argument("--write", action="store_true", help="store candidates as requires_candidates")
        if name in ("promote", "reject"):
            sub.add_argument("id")
            sub.add_argument("--only", help="comma-separated candidates (default: all)")
        if name == "graph":
            sub.add_argument("--out", help="workspace-relative YAML path (default: route/<slug>/dependencies.yaml)")
        if name == "render":
            sub.add_argument("--level", default="L3", choices=sorted(bk.LEVELS))
            sub.add_argument("--out", help="output .tex path (default: print to stdout)")
            sub.add_argument("--standalone", action="store_true", help="a complete document with preamble")
            sub.add_argument("--language", default="ja", choices=sorted(bk.HEADS))
            sub.add_argument("--preamble", help="file with the whole preamble (replaces the built-in one)")
            sub.add_argument("--title")
            sub.add_argument("--term-macro", help="project macro for index terms, e.g. termat -> \\termat{label}{reading}{term}")
            sub.add_argument("--formula-macro", help="project macro for formula index entries, e.g. formulaat")
        if name == "html":
            sub.add_argument("--slice", dest="slice_", help="closure:<id> | impact:<id> | section:<n> | area:<name> "
                                                              "| kinds:A1,A2")
        if name in ("read", "html"):
            sub.add_argument("--name", help="write output/<name>.html (the page is regenerable, so output/ is fine)")
            sub.add_argument("--out", help="write to this path instead")
        if name == "read":
            sub.add_argument("--language", default="ja", choices=("ja", "en"))
            sub.add_argument("--mathjax-bundle", help=f"MathJax SVG bundle to embed (uses {LOCAL_MATHJAX} if present)")
            sub.add_argument("--borrow-targets-for", action="append", default=[], metavar="ROUTE",
                             help="record exact anchor versions for a route that borrows from this reader")
            sub.add_argument("--borrow-reader", action="append", default=[], metavar="HTML",
                             help="link borrowed prerequisites to this verified owner HTML")
        if name == "review-input":
            sub.add_argument("--out", required=True, help="new folder for the frozen packets (workspace-relative)")
            sub.add_argument("--kind", default="math", choices=("math", "output"))
            sub.add_argument("--max-chars", type=int, default=60000,
                             help="target characters per cards.md, including context")
            sub.add_argument("--cards", help="comma-separated card ids (their proofs follow)")
            sub.add_argument("--cards-file", help="file with one card id per line")
            sub.add_argument("--section", help="stable route section id or zero-based index")
            sub.add_argument("--closure", help="a card and everything it needs")
            sub.add_argument("--unreviewed", choices=("math", "output"), help="cards without a current review of this kind")
            sub.add_argument("--exact", action="store_true", help="include only the IDs in the explicit card list")
            sub.add_argument("--reuse", action="store_true", help="reuse the same verified exact input when it exists")
            sub.add_argument("--compare", action="append", default=[], metavar="REVIEW_ID=STATEMENT_ID",
                             help="include a statement for comparison with one REVIEW card, repeatable")
        if name == "review-scope":
            sub.add_argument("--route", required=True, help="expected route slug")
            sub.add_argument("--cards-file", required=True, help="fixed scope, one complete REVIEW card id per line")
            sub.add_argument("--input", required=True, action="append", help="a packet or an input folder, repeatable")
            sub.add_argument("--blind", action="store_true", help="reject reviewer-facing cards with past review metadata")
            sub.add_argument("--source-plan", help="JSON source registry with paths and SHA-256 values")
            sub.add_argument("--source", action="append", default=[], metavar="C1_ID[=PDF]",
                             help="resolve and verify this registered source, repeatable")
        if name == "review-delta":
            sub.add_argument("--route", required=True)
            sub.add_argument("--kind", choices=("math", "output"), default="output",
                             help="review kind (default: output)")
            sub.add_argument("--cards-file", required=True, help="complete review scope, one card ID per line")
            sub.add_argument("--prior", action="append", nargs=2, required=True, metavar=("MANIFEST", "REPORT"),
                             help="a registered prior review, oldest first, repeatable")
            sub.add_argument("--recheck-file", help="write just the IDs needing review, one per line")
        if name == "record-review":
            sub.add_argument("--packet", help="a packet folder whose reviewer wrote result/<packet>.md ending in a RESULT line "
                                              "(then no other option is needed)")
            sub.add_argument("--manifest")
            sub.add_argument("--report", help="the returned report (stored by hash only)")
            sub.add_argument("--result", choices=("pass", "findings"))
            sub.add_argument("--kind", choices=("math", "output"))
            sub.add_argument("--ids", help="comma-separated ids actually checked (default: the whole packet)")
            sub.add_argument("--check-only", action="store_true", help="validate an explicit report against its manifest")
        if name == "review-receipt":
            sub.add_argument("mode", choices=("prepare", "check", "apply"))
            sub.add_argument("--case", required=True, help="frozen review case directory")
            sub.add_argument("--reviewer", required=True, help="reviewer run ID from host assignment or completion")
            sub.add_argument("--producer", help="producer run ID from the host (prepare)")
            sub.add_argument("--packet", help="case packet name (prepare; default packet-01)")
            sub.add_argument("--from-ready", action="store_true", help="use the producer and complete math packet in READY.json (prepare)")
            sub.add_argument("--report", default="result/math-review.md", help="case-relative report path (prepare)")
            sub.add_argument("--next-request", help="request file to hand off after a clean receipt (prepare)")
        if name == "next":
            sub.add_argument("--compact", action="store_true", help="one action line for the coordinator (text output)")
            sub.add_argument("--role", default="all", choices=rounds.ROLES, help="the coordinator's role")
            sub.add_argument("--review-dir", help="folder for review packets and their results")
            sub.add_argument("--work-dir", help="folder where worker prompt files are written")
            sub.add_argument("--source-text", action="append", help="local source text for the verbatim check (repeatable)")
            sub.add_argument("--claim", help="claim a dispatched unit for this holder (always pass it when running for real)")
            sub.add_argument("--ttl-hours", type=float, default=12.0, help="claims and unanswered packets expire after this")
            sub.add_argument("--batch-chars", type=int, default=30000)
            sub.add_argument("--skip-legacy", action="store_true",
                             help="carry imported (legacy) cards over as they are: no restructure or dependency units for them")
        if name == "place":
            sub.add_argument("route_name", metavar="ROUTE")
            sub.add_argument("ids", nargs="+")
            sub.add_argument("--section", help="section id, title or index; declare missing sections in chaptered routes")
            sub.add_argument("--after", help="put the cards right after this listed card")
        if name == "release":
            sub.add_argument("unit")
            sub.add_argument("--done", action="store_true", help="mark the unit finished (for units not derived from state)")
        if name == "leak-check":
            sub.add_argument("--source-text", action="append", required=True,
                             help="directory (or file) of local source text, repeatable; never reported or copied")
            sub.add_argument("--ngram", type=int, default=8)
            sub.add_argument("--min-run", type=int, default=12, help="report runs of at least this many words")


def _root(args) -> Path:
    root = Path(args.root)
    return (root if root.is_absolute() else args.workspace / root).resolve()


def _path(args, value: str) -> Path:
    p = Path(value)
    return (p if p.is_absolute() else args.workspace / p).resolve()


def _rel(args, path: Path) -> str:
    """Workspace-relative text; both sides resolved so a symlinked workspace (/tmp on macOS) works."""
    try:
        return str(Path(path).resolve().relative_to(args.workspace.resolve()))
    except ValueError:
        return str(path)


def _emit(args, data, lines) -> None:
    if args.format == "json":
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        for line in lines:
            print(line)


def _csv(value: str | None) -> list | None:
    return [x.strip() for x in value.split(",") if x.strip()] if value else None


def _checked_versions(path: Path) -> dict:
    checked = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if not parts:
            continue
        if len(parts) != 2 or parts[0] in checked:
            raise BookError("Expected distinct ID and SHA-256 pairs in --checked")
        checked[parts[0]] = parts[1]
    return checked


def run(args) -> int:
    root = _root(args)
    act = args.action
    # operations that rewrite cards read fresh under the lock themselves
    if act == "merge":
        lines = ops.merge(root, args.keep, args.drop, args.apply)
        _emit(args, lines, lines + ([] if args.apply else ["(dry run; pass --apply)"]))
        return 0
    if act == "review-receipt":
        case = _path(args, args.case)
        if args.mode == "prepare":
            if args.from_ready and args.packet:
                raise BookError("--from-ready selects the packet; use it without --packet")
            out = receipts.prepare(case, args.packet or "packet-01", args.report, args.producer, args.reviewer,
                                   _path(args, args.next_request) if args.next_request else None, from_ready=args.from_ready)
            line = (f"{out['action']} reviewer={out['reviewer']} assignment={out['assignment']}"
                    f" instructions={out['instructions']}")
        else:
            if args.producer or args.next_request or args.from_ready or args.packet:
                raise BookError("--producer, --next-request, --from-ready and --packet are prepare options")
            out = receipts.receive(root, case, args.reviewer, apply=args.mode == "apply")
            line = f"{out['action']} checked={out['checked']}"
            if out["action"] == "NEXT":
                line += f" request={out['next_request']}"
        _emit(args, out, [line])
        return 0
    if act == "share":
        if args.record:
            if not args.checked or args.cards_file:
                raise BookError("--record needs --checked and no --cards-file")
            checked = _checked_versions(_path(args, args.checked))
            with bk.book_lock(root):
                receipt = sharing.record_sharing(Book(root, use_cache=False), args.route, args.record, checked)
            rel = _rel(args, receipt)
            _emit(args, {"receipt": rel, "count": len(checked)}, [f"SHARE_RECORDED {len(checked)} {rel}"])
            return 0
        if args.checked or (args.verify_ready and args.cards_file):
            raise BookError("Use --checked with --record; --verify-ready checks the whole route")
        book = Book(root, use_cache=False)
        if args.verify_ready:
            count = len(sharing.require_shareable(book, args.route))
            _emit(args, {"ready": count}, [f"SHARE_READY {count}"])
            return 0
        ids = None
        if args.cards_file:
            ids = _path(args, args.cards_file).read_text(encoding="utf-8").split()
        rows = sharing.share_status(book, args.route, ids)
        if args.preview:
            if not ids:
                raise BookError("--preview needs a nonempty --cards-file")
            sharing.write_shared_cards({row["id"]: book.cards[row["id"]] for row in rows},
                                       _path(args, args.preview))
        totals = {state: sum(row["status"] == state for row in rows)
                  for state in ("ready", "unchecked", "changed")}
        lines = ["SHARE " + " ".join(f"{key}={value}" for key, value in totals.items())]
        if ids:
            lines += [f"{row['id']} {row['sha256']} {row['status']}" for row in rows]
        _emit(args, {"counts": totals, "cards": rows}, lines)
        return 0
    if act == "pool-export":
        from . import book_pool
        if (args.record and not (args.route and args.checked)) or (not args.record and (args.route or args.checked)):
            raise BookError("Use --route and --checked together with --record")
        if (args.out and not args.version) or (not args.out and (args.version or args.terms)):
            raise BookError("Use --version and optional --terms with --out")
        seeds = _path(args, args.cards_file).read_text(encoding="utf-8").split()
        if args.record:
            checked = _checked_versions(_path(args, args.checked))
            with bk.book_lock(root):
                book = Book(root, use_cache=False)
                rows, _ = book_pool.select(book, seeds)
                receipt = book_pool.record(book, args.route, args.record, rows, checked)
            _emit(args, {"receipt": _rel(args, receipt), "count": len(checked)},
                  [f"POOL_RECORDED {len(checked)} {_rel(args, receipt)}"])
            return 0
        rows, missing = book_pool.select(Book(root, use_cache=False), seeds)
        if args.out:
            target = _path(args, args.out)
            terms = _path(args, args.terms).read_text(encoding="utf-8") if args.terms else None
            result = book_pool.export(rows, missing, seeds, target, args.version, terms)
            _emit(args, {**result, "package": str(target)}, [f"POOL_EXPORTED {result['cards']} {target}"])
            return 0
        if args.preview:
            book_pool.preview(rows, _path(args, args.preview))
        report = [{key: value for key, value in row.items() if key != "content"} for row in rows] + missing
        ready = sum(row["status"] == "ready" for row in report)
        lines = [f"POOL_SCOPE ready={ready} blocked={len(report) - ready}"]
        lines += [f"{row['id']} {row.get('sha256', '-')} {row['status']} via={row['requested_by']}" for row in report]
        _emit(args, {"ready": ready, "cards": report}, lines)
        return 0
    if act == "pool-verify":
        from . import book_pool
        result = book_pool.verify(_path(args, args.package), _path(args, args.against) if args.against else None)
        _emit(args, result, [f"POOL_VERIFIED {result['cards']} matching={len(result['matching'])} "
                            f"conflicts={len(result['conflicts'])} terms={'set' if result['terms_set'] else 'unset'}"]
              + [f"POOL-CONFLICT {cid}" for cid in result["conflicts"]])
        return int(bool(result["conflicts"]))
    book = Book(root)
    if act == "check":
        res = bk.check(book, args.route)
        _emit(args, res, [f"ERROR {e}" for e in res["errors"]] + [f"warning {w}" for w in res["warnings"]]
              + [f"{len(book.cards)} cards: {len(res['errors'])} errors, {len(res['warnings'])} warnings"])
        return int(bool(res["errors"]))
    if act == "status":
        st = bk.status(book, args.route)
        lines = [f"cards: {st['cards']}  errors: {st['errors']}  warnings: {st['warnings']}  legacy: {st['legacy']}  "
                 f"unconfirmed dependency candidates: {st['candidates_pending']}  "
                 f"carried-over legacy cards in the route (not reviewed here): {st['carried_over_legacy']}"]
        lines += [f"  {k}: " + ", ".join(f"{s} {n}" for s, n in sorted(v.items())) for k, v in sorted(st["by_kind"].items())]
        r = st["review"]
        lines += [f"math review of fact cards: current {r['reviewed_current']}, stale {r['reviewed_stale']}, "
                  f"never {r['never_reviewed']} (of {r['math_cards']})",
                  "STALE: " + (", ".join(st["stale"]) or "none"),
                  "open major findings: " + (", ".join(st["open_major_findings"]) or "none"),
                  "scope audit: " + ", ".join(f"{k} {v}" for k, v in st["scope_audit"].items()),
                  "source mappings complete (every C2 OK or OUT, no open major finding, no error): " + str(st["complete"]),
                  "taken in (complete, and every fact card has a current math review): " + str(st["taken_in"])]
        _emit(args, st, lines)
        return 0
    if act == "search":
        hits = bk.search(book, args.query, args.limit, tuple(args.kind) if args.kind else None)
        def summary(card, limit):
            return card.summary(limit) or card.sections.get("pattern", "")[:limit]

        _emit(args, [{"score": s, "id": c.id, "kind": c.kind, "variant": c.meta.get("variant"), "title": c.meta.get("title"),
                      "status": c.meta.get("status"), "summary": summary(c, 100), "proves": c.meta.get("proves")}
                     for s, c in hits],
              [f"{s:.2f} {c.id} [{c.kind}{'/' + c.meta['variant'] if c.meta.get('variant') else ''}] "
               f"{c.meta.get('title', '')}: {summary(c, 80)}" +
               (f" → {c.meta['proves']}" if c.meta.get("proves") else "") for s, c in hits] or ["no similar card in the pool"])
        return 0
    if act == "new":
        path = bk.new_card(book, args.kind, args.id, title=args.title, variant=args.variant, area=args.pool_area,
                           route=args.route, decision=args.decision, reason=args.reason, target=args.target, proves=args.proves,
                           severity=args.severity, summary=args.summary)
        print("reuse the existing card; nothing written" if path is None else f"wrote {_rel(args, path)}")
        return 0
    if act == "borrow":
        try:
            version = BorrowSnapshots(book).version(args.route, args.id)
        except ValueError as exc:
            raise BookError(str(exc)) from exc
        data = {"card": args.id, "owner": args.route, "version": version}
        _emit(args, data, yaml.safe_dump([data], sort_keys=False).splitlines())
        return 0
    if act == "anchor":
        for cid in args.ids:
            if cid not in book.cards:
                raise BookError(f"unknown card {cid}")
            with bk.book_lock(book.root):
                anchors = bk.set_anchors(book.cards[cid], book)
            print(f"{cid}: " + ", ".join(f"{k}={v}" for k, v in anchors.items()))
        return 0
    if act in ("closure", "impact"):
        book.use_candidates = args.candidates
        for cid in args.ids:
            if cid not in book.cards:
                raise BookError(f"unknown card {cid}")
        if act == "closure":
            ids = book.closure(args.ids)
            lines = ["closure (selected cards and all hard prerequisites): " + ", ".join(ids)]
            data = {"ids": ids}
        else:
            ids = book.impact(args.ids)
            reread = book.stale_prose(ids)
            lines = ["impact (changed cards and everything depending on them): " + ", ".join(ids),
                     "reread (anchored prose): " + (", ".join(reread) or "none")]
            data = {"ids": ids, "reread": reread}
        _emit(args, data, lines)
        return 0
    if act == "graph":
        book.use_candidates = args.candidates
        graph = bk.build_graph(book, args.route, args.workspace)
        out = Path(args.out) if args.out else Path(Path(_rel(args, root))) / "route" / args.route / "dependencies.yaml"
        target = _path(args, str(out))
        target.write_text(yaml.safe_dump(graph, sort_keys=False, allow_unicode=True, width=100), encoding="utf-8")
        print(f"wrote {_rel(args, target)} ({len(graph['nodes'])} nodes); check it with "
              f"`labo dependencies check --graph {_rel(args, target)}`")
        return 0
    if act == "outline":
        data = book.load_route(args.route)
        seq = book.sequence(data)
        outline = bk.route_outline(data, (entry["section"] for entry in seq))
        lines = [f"# {data['title']}", ""]
        for index, heading in outline.items():
            if chapter := heading.get("chapter"):
                title = chapter["title"] or "付録"
                lines.extend((f"## {chapter['number']}　{title} 〔{chapter['id']}〕", ""))
            title = heading["title"] or "付録"
            lines.extend((f"### {heading['number']}　{title} 〔{heading['id']}〕", "",
                          "| カード | 種類・題名 | 直接前提・証明対象 |", "|---|---|---|"))
            heading["cards"] = []
            for entry in (row for row in seq if row["section"] == index):
                card = book.cards.get(entry["id"])
                if card is None:
                    raise BookError(f"missing card in outline: {entry['id']}")
                title = str(card.meta.get("title") or card.id).replace("|", r"\|").replace("\n", " ")
                deps = list(dict.fromkeys(card.requires + ([card.meta["proves"]] if card.meta.get("proves") else [])))
                heading["cards"].append({"id": card.id, "kind": card.kind, "title": title, "requires": deps})
                links = "、".join(f"`{cid}`" for cid in deps) or "—"
                lines.append(f"| `{card.id}` | {card.kind} {title} | {links} |")
            lines.append("")
        _emit(args, list(outline.values()), lines)
        return 0
    if act == "render":
        pre = _path(args, args.preamble).read_text(encoding="utf-8") if args.preamble else None
        text = bk.render_tex(book, args.route, args.level, standalone=args.standalone, language=args.language,
                             preamble=pre, title=args.title,
                             index_macros={k: v for k, v in (("term", args.term_macro), ("formula", args.formula_macro)) if v})
        if args.out:
            target = _path(args, args.out)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
            print(f"wrote {target}")
        else:
            print(text)
        return 0
    if act in ("read", "html"):
        from .book_html import build_page, write_page
        name = args.name
        if act == "read":
            from .book_reader import ReaderBorrowTargets, build_reader
            bundle_path = _path(args, args.mathjax_bundle or LOCAL_MATHJAX)
            bundle = bundle_path.read_text(encoding="utf-8") if args.mathjax_bundle or bundle_path.is_file() else None
            name = name or f"book-{args.route}"
            output = _path(args, args.out) if args.out else args.workspace / "output" / f"{name}.html"
            borrow_readers = {}
            for path in args.borrow_reader:
                source = _path(args, path)
                if source == output.resolve():
                    raise BookError("the owner reader and output must be separate HTML files")
                link = "./" + quote(relpath(source, output.parent))
                borrow_readers[link] = ReaderBorrowTargets(source.read_text(encoding="utf-8"))
            page = build_reader(book, args.route, language=args.language, mathjax_bundle=bundle,
                                borrow_targets_for=args.borrow_targets_for, borrow_readers=borrow_readers)
        else:
            book.use_candidates = args.candidates
            page = build_page(book, args.route, args.slice_)
        print(f"wrote {write_page(args.workspace, page, name, str(_path(args, args.out)) if args.out else None)}")
        return 0
    if act == "show":
        infos = [ops.show(book, cid) for cid in args.ids]
        _emit(args, infos, [line for info in infos for line in ops.render_show(info) + ["=" * 60]])
        return 0
    if act == "list":
        cards = ops.list_cards(book, route=args.route, kind=args.kind, area=args.list_area, status=args.status,
                               stale=args.stale, legacy=args.legacy, limit=args.limit)
        _emit(args, [{"id": c.id, "kind": c.kind, "status": c.meta.get("status"), "title": c.meta.get("title")}
                     for c in cards],
              [f"{c.id}  [{c.kind}] {c.meta.get('status', '')}  {c.meta.get('title', '')}" for c in cards]
              + [f"{len(cards)} cards"])
        return 0
    if act == "rename":
        lines = ops.rename(root, args.old, args.new, args.apply)
        _emit(args, lines, lines + ([] if args.apply else ["(dry run; pass --apply)"]))
        return 0
    if act == "retire":
        lines = ops.retire(root, args.id, args.reason, args.apply, args.force)
        _emit(args, lines, lines + ([] if args.apply else ["(dry run; pass --apply)"]))
        return 0
    if act == "restructure":
        for cid in args.ids:
            print(f"rewrote {ops.restructure(root, cid)}: fill the sections, delete '本文', set legacy: false, "
                  f"choose the variant")
        return 0
    if act == "deps":
        result = ops.deps_candidates(root, args.route, args.write)
        lines = [f"{result['cards_with_candidates']} cards cite {result['edges']} cards they do not yet require"
                 + (f"; wrote requires_candidates on {result['written']}" if args.write else " (dry run; --write stores them)")]
        lines += [f"  {k} <- {', '.join(v)}" for k, v in list(result["candidates"].items())[:40]]
        _emit(args, result, lines)
        return 0
    if act in ("promote", "reject"):
        fn = ops.promote if act == "promote" else ops.reject
        moved = fn(root, args.id, _csv(args.only))
        print(f"{act}: {', '.join(moved) or 'nothing'}"
              + ("" if moved else " (candidates exist only after `book deps --write`)"))
        return 0
    if act == "review-input":
        if args.exact and args.cards and args.cards_file:
            raise BookError("exact review input needs one card list")
        if args.reuse and not args.exact:
            raise BookError("--reuse requires --exact and an explicit card list")
        cards = _csv(args.cards)
        if args.cards_file:
            cards = [x.strip() for x in _path(args, args.cards_file).read_text(encoding="utf-8").splitlines() if x.strip()]
        comparisons = {}
        for spec in args.compare:
            target, _, statement = spec.partition("=")
            if not target or not statement:
                raise BookError("--compare needs REVIEW_ID=STATEMENT_ID")
            comparisons.setdefault(target, []).append(statement)
        sel = {"cards": cards, "section": args.section, "closure": args.closure, "unreviewed": args.unreviewed,
               "exact": args.exact, "comparisons": comparisons, "reuse": args.reuse}
        out = _path(args, args.out)
        reused = args.reuse and out.exists()
        dirs = rev.review_input(book, args.route, out, args.kind, args.max_chars, **sel)
        for d in dirs:
            print(f"{'reused' if reused else 'wrote'} {_rel(args, d)}")
        return 0
    if act == "review-scope":
        expected = _path(args, args.cards_file).read_text(encoding="utf-8").split()
        out = rev.review_scope(book, args.route, [_path(args, p) for p in args.input], expected, blind=args.blind)
        lines = [f"REVIEW_SCOPE_OK cards={len(out['ids'])}"]
        if args.source or args.source_plan:
            if not (args.source and args.source_plan):
                raise BookError("source verification needs both --source-plan and --source")
            attachments = {}
            for spec in args.source:
                cid, sep, path = spec.partition("=")
                if not cid or (sep and not path) or cid in attachments:
                    raise BookError("--source needs distinct C1_ID[=PDF] values")
                attachments[cid] = _path(args, path) if sep else None
            out["sources"] = rev.review_sources(book, args.workspace, _path(args, args.source_plan), attachments)
            lines.extend(f"SOURCE_OK {cid} {source['path']} sha256={source['sha256']}"
                         for cid, source in out["sources"].items())
        _emit(args, out, lines)
        return 0
    if act == "review-delta":
        expected = _path(args, args.cards_file).read_text(encoding="utf-8").split()
        priors = [(_path(args, manifest), _path(args, report)) for manifest, report in args.prior]
        out = rounds.review_delta(book, args.route, expected, priors, kind=args.kind)
        if args.recheck_file:
            rev.atomic_text(_path(args, args.recheck_file), "".join(f"{cid}\n" for cid in out["recheck"]))
        _emit(args, out, [f"REVIEW_DELTA recheck={len(out['recheck'])} carry={len(out['carry'])}",
                          "recheck: " + (", ".join(out["recheck"]) or "none")])
        return 0
    if act == "next":
        out = rounds.decide(book, args.route, workspace=args.workspace, root=root, role=args.role,
                            review_dir=_path(args, args.review_dir) if args.review_dir else None,
                            work_dir=_path(args, args.work_dir) if args.work_dir else None,
                            source_text=[str(_path(args, p)) for p in args.source_text or []] or None,
                            ttl_hours=args.ttl_hours, batch_chars=args.batch_chars, claim=args.claim,
                            skip_legacy=args.skip_legacy)
        if args.format == "json":
            print(json.dumps(out, ensure_ascii=False, indent=2))
        else:
            head = f"{out['action']} tier={out['tier']}"
            if args.compact:
                head += f" FINGERPRINT={out['fingerprint']}"
            if out["action"] == "DISPATCH":
                head += f" worker_role={out['worker_role']} unit={out['unit']} prompt={out.get('prompt_file') or '(inline)'}"
            if out["action"] == "RUN":
                head += f" command: {out['command']}"
            if args.compact:
                if out["action"] in ("WAIT", "BLOCKED"):
                    head += f" {out['reason']}"
                print(head)
                return 0
            print(head)
            print(f"reason: {out['reason']}")
            print(f"FINGERPRINT={out['fingerprint']}")
            s = out["summary"]
            print(f"state: cards {s['cards']} errors {s['errors']} legacy {s['legacy']} stale {s['stale']} "
                  f"audit {s['scope_audit']} review never {s['review']['never_reviewed']} stale {s['review']['reviewed_stale']} "
                  f"open packets {s['open_packets']} returned {s['returned_packets']} complete {s['complete']} "
                  f"taken_in {s['taken_in']} leak_checked {s['leak_checked']}")
        return 0
    if act == "place":
        placed = ops.place(root, args.route_name, args.ids, args.section, args.after)
        print("placed: " + (", ".join(placed) or "nothing (already in the route)"))
        return 0
    if act == "release":
        print(rounds.release(root, args.unit, args.done))
        return 0
    if act == "record-review":
        if args.check_only and (args.packet or args.result or args.ids or args.kind):
            raise BookError("--check-only uses --manifest and --report to validate the full report")
        if args.packet:
            res = rounds.record_from_packet(root, _path(args, args.packet))
            _emit(args, res, [f"recorded {len(res['recorded'])} cards as {res['result']}", "changed since the packet (not reviewed): "
                              + (", ".join(res["changed_since_packet"]) or "none")])
            return 0
        if not (args.manifest and args.report):
            raise BookError("record-review needs --packet, or both --manifest and --report")
        res = rounds.record_from_report(root, _path(args, args.manifest), _path(args, args.report), args.result,
                                        args.kind, _csv(args.ids), check_only=args.check_only)
        if args.check_only:
            _emit(args, res, [f"REVIEW_REPORT_OK checked={len(res['eligible'])} findings={len(res['finding_ids'] or [])}"])
            return 0
        _emit(args, res, [f"recorded {len(res['recorded'])} cards", "changed since the packet (not reviewed): "
                          + (", ".join(res["changed_since_packet"]) or "none"),
                          "not in --ids: " + (", ".join(res["not_listed"]) or "none")])
        return 0
    if act == "leak-check":
        stats: dict = {}
        hits = rev.leak_check(book, [_path(args, p) for p in args.source_text], route=args.route, ngram=args.ngram,
                              min_run=args.min_run, stats=stats)
        if not stats.get("words"):
            raise BookError("no source words were read: check the --source-text paths (an empty scan proves nothing)")
        if args.format == "text":
            print(f"scanned {stats['files']} files, {stats['words']} source words (not reported)")
        _emit(args, hits, [f"VERBATIM {h['id']}: {h['run_words']} consecutive words also in a source text: "
                           f"\"{h['card_words']}\"" for h in hits]
              + [f"{len(hits)} cards share a run of at least {args.min_run} words with the given source text"])
        return int(bool(hits))
    raise BookError(f"unknown action {act}")
