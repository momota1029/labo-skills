"""Versioned sharing decisions and the reader-facing card export."""

from collections import defaultdict
from copy import copy
import hashlib
import json
from pathlib import Path
import re
import tempfile

from . import book as bk
from .book_equations import fields

PUBLIC_META = (
    "id", "kind", "title", "env", "label", "legacy", "requires", "proves",
    "index", "formula_index", "source_attribution",
)
DIGEST = re.compile(r"[0-9a-f]{64}")
LOCAL_INPUT = re.compile(
    r"file://|/(?:Users|home|private/tmp)/|\\(?:input|include|includegraphics|includepdf|"
    r"verbatiminput|lstinputlisting)\b"
)


def public_text(card):
    """Return the reader body; the declared course convention also prints its scope."""
    keys = fields(card)
    if card.id == "conv-set-proof-writing" and "scope" in card.sections:
        keys = (*keys, "scope")
    return {key: card.sections[key] for key in keys if key in card.sections}


def public_markdown(card):
    meta = {key: card.meta[key] for key in PUBLIC_META if key in card.meta}
    titles = {key: ja for key, ja, _ in card.template.required + card.template.optional + (bk.BODY,)}
    body = "\n\n".join(f"## {titles[key]}\n\n{text}" for key, text in public_text(card).items())
    return bk.dump_card(meta, body)


def public_digest(card):
    return hashlib.sha256(public_markdown(card).encode("utf-8")).hexdigest()


def _route_cards(book, route):
    if not bk.ID_RE.fullmatch(route):
        raise bk.BookError("Use a stable route ID for sharing.")
    data = book.load_route(route)
    sequence = book.sequence(data)
    bk.require_route_dependencies(book, data, sequence)
    cards = {}
    for entry in sequence:
        cid = entry["id"]
        card = book.cards.get(cid)
        if card is None or not card.template or not card.kind.startswith(("A", "B")) or not bk.ID_RE.fullmatch(cid):
            raise bk.BookError(f"SHARE-NOT-READER {cid}: check the placement in {route}")
        cards[cid] = card
    return cards


def _receipts(book):
    stamps = defaultdict(set)
    for path in (book.root / "route").glob("*/share/*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))["cards"]
            if not isinstance(data, dict) or not all(
                bk.ID_RE.fullmatch(cid) and isinstance(digest, str) and DIGEST.fullmatch(digest)
                for cid, digest in data.items()
            ):
                raise ValueError("expected a card-to-SHA-256 map")
        except (OSError, ValueError, TypeError, KeyError) as error:
            raise bk.BookError(f"Cannot read sharing receipt {path.name}: {error}") from error
        for cid, digest in data.items():
            stamps[cid].add(digest)
    return stamps


def share_status(book, route, ids=None):
    placed = _route_cards(book, route)
    if ids is None:
        scope = placed
    else:
        scope = _selected_cards(book, route, placed, ids)
    stamps = _receipts(book)
    rows = []
    for cid, card in scope.items():
        digest = public_digest(card)
        recorded = stamps.get(cid, ())
        status = "ready" if digest in recorded else "changed" if recorded else "unchecked"
        rows.append({"id": cid, "sha256": digest, "status": status})
    return rows


def record_sharing(book, route, unit, checked):
    """Record the exact reader versions that a person or assigned reviewer checked."""
    if not bk.ID_RE.fullmatch(unit) or not checked:
        raise bk.BookError("Use a stable unit name and at least one checked card.")
    placed = _route_cards(book, route)
    scope = _selected_cards(book, route, placed, checked)
    for cid, digest in checked.items():
        if digest != public_digest(scope[cid]):
            raise bk.BookError(f"SHARE-CHANGED {cid}: review its current reader version")
    directory = book.root / "route" / route / "share"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{unit}.json"
    content = json.dumps({"cards": checked}, sort_keys=True, indent=2) + "\n"
    if path.exists():
        if path.read_text(encoding="utf-8") == content:
            return path
        raise bk.BookError(f"Sharing receipt {path.name} already exists; use a new unit name.")
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as stream:
        staged = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)
    return path


def _used_borrows(book, placed, *, verify=False):
    scope = {}
    borrowed = bk._borrowed_cards(placed.values())
    for card in placed.values():
        targets = set(card.requires) | set(card.meta.get("conventions") or ())
        for text in public_text(card).values():
            targets.update(bk.MENTION_RE.findall(text))
            for group in bk.BY_RE.findall(text):
                targets.update(cid.strip() for cid in group.split(","))
        for target in sorted(targets - placed.keys()):
            dep = book.cards.get(target)
            if target in borrowed and dep and dep.template and dep.kind.startswith("A"):
                scope[target] = dep
            elif verify:
                raise bk.BookError(f"SHARE-DEPENDENCY {card.id}: {target} needs a reader card or a declared prerequisite")
    return scope


def _selected_cards(book, route, placed, ids):
    available = placed | _used_borrows(book, placed)
    picked = {}
    for cid in ids:
        if cid not in available:
            raise bk.BookError(f"SHARE-SCOPE {cid}: neither placed nor used as a declared prerequisite in {route}")
        picked[cid] = available[cid]
    return picked


def require_shareable(book, route):
    """Check reader cards and the explicitly borrowed mathematical prerequisites they use."""
    placed = _route_cards(book, route)
    if not placed:
        raise bk.BookError("Sharing needs a route with reader cards.")
    checked = _receipts(book)
    scope = placed | _used_borrows(book, placed, verify=True)
    for cid, card in scope.items():
        if LOCAL_INPUT.search(public_markdown(card)):
            raise bk.BookError(f"SHARE-LOCAL-INPUT {cid}: resolve the local path or separately package the asset")
    pending = [cid for cid, card in scope.items() if public_digest(card) not in checked.get(cid, ())]
    if pending:
        raise bk.BookError(f"SHARE-UNCHECKED {len(pending)} card(s): " + ", ".join(pending[:12]))
    return placed


def reader_view(book, placed):
    """Use the same checked card bodies for PDF, HTML and Markdown."""
    reader = copy(book)
    reader.cards = book.cards.copy()
    for cid, card in placed.items():
        visible = copy(card)
        visible.sections = public_text(card)
        reader.cards[cid] = visible
    return reader


def write_shared_cards(placed, directory: Path):
    directory.mkdir()
    for cid, card in placed.items():
        (directory / f"{cid}.md").write_text(public_markdown(card), encoding="utf-8")
