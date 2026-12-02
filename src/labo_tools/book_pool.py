"""Prepare and verify a portable, dependency-complete set of fact cards."""

from __future__ import annotations

from collections import defaultdict, deque
import hashlib
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from . import book as bk
from . import book_sharing as sharing

MANIFEST = "manifest.json"
VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
META = (*sharing.PUBLIC_META, "area", "variant", "owner", "conventions", "illustrates", "well_defined")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sections(card):
    visible = sharing.public_text(card)
    required = {key for key, _, _ in card.template.required} if not card.legacy else {"body"}
    extra = {key: card.sections[key] for key in required - visible.keys() if key in card.sections}
    return visible | extra, bool(extra)


def _projection(card):
    kept, needs_exact = _sections(card)
    headings = (*card.template.required, *card.template.optional, bk.BODY)
    sections = [f"## {ja}\n\n{kept[key]}" for key, ja, _ in headings if key in kept]
    meta = {key: card.meta[key] for key in META if key in card.meta}
    meta["status"] = "stated" if card.meta.get("status") == "stated" else "drafted"
    body = "\n\n".join(sections)
    return bk.Card(card.path, meta, body), bk.dump_card(meta, body).encode("utf-8"), needs_exact


def _portable(card) -> bool:
    return (card is not None and card.template is not None and card.template.scope == "pool"
            and bool(bk.ID_RE.fullmatch(card.id)))


def _label_index(book):
    labels = defaultdict(set)
    for card in book.cards.values():
        if _portable(card):
            labels[bk.card_label(card)].add(card.id)
            for text in _sections(card)[0].values():
                for label in bk.LABEL.findall(text):
                    labels[label].add(card.id)
    return labels


def _references(card, labels):
    targets = set(card.ref_ids())
    for group in bk.BY_RE.findall(card.body):
        targets.update(item.strip() for item in group.split(","))
    unresolved = []
    for match in bk.RAW_TEX_REFERENCE.finditer(card.body):
        for label in (item.strip() for item in (match[1] or match[2]).split(",")):
            owners = labels.get(label, ())
            if len(owners) == 1:
                targets.update(owners)
            else:
                unresolved.append(label)
    return targets, unresolved


def select(book, seeds):
    """Follow selected proofs and every reference retained in the portable text."""
    seeds = list(dict.fromkeys(seeds))
    if not seeds:
        raise bk.BookError("Choose at least one fact card for the pool")
    labels = _label_index(book)
    receipts = sharing._receipts(book)
    queue = deque((cid, "selection") for cid in seeds)
    rows, unavailable = {}, {}
    while queue:
        cid, origin = queue.popleft()
        if cid in rows or cid in unavailable:
            continue
        card = book.cards.get(cid)
        if not _portable(card):
            unavailable[cid] = origin
            continue
        projected, content, needs_exact = _projection(card)
        path = card.path.relative_to(book.root).as_posix()
        if card.path.is_symlink() or not _card_path(path, cid):
            raise bk.BookError(f"POOL-PATH {cid}: use a real pool/<area>/<id>.md file")
        reason = None
        if sharing.LOCAL_INPUT.search(content.decode("utf-8")):
            reason = "local-input"
        digest = _sha(content)
        recorded = receipts.get(cid, ())
        if not reason and digest not in recorded:
            reader_approved = sharing.public_digest(card) in recorded
            if needs_exact or not reader_approved:
                reason = "portable-text-needs-check" if reader_approved else "unchecked"
        rows[cid] = {"id": cid, "path": path, "sha256": digest, "status": reason or "ready",
                     "requested_by": origin, "content": content}
        targets, unresolved = _references(projected, labels)
        for label in unresolved:
            unavailable[f"{cid}:{label}"] = cid
        if card.kind in ("A1", "A2", "A5") and (proof := book.chosen_proof(cid)):
            targets.add(proof)
        queue.extend((target, cid) for target in sorted(targets) if target != cid)
    missing = [{"id": cid, "status": "missing-fact-or-label", "requested_by": origin}
               for cid, origin in sorted(unavailable.items())]
    return list(rows.values()), missing


def _card_path(path: str, cid: str) -> bool:
    parts = path.split("/")
    return (len(parts) >= 3 and parts[0] == "pool" and parts[-1] == f"{cid}.md"
            and all(VERSION.fullmatch(part) for part in parts[1:-1]))


def write_cards(rows, directory: Path) -> None:
    for row in rows:
        path = directory / row["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(row["content"])


def preview(rows, directory: Path) -> None:
    directory.mkdir(parents=True)
    write_cards(rows, directory)


def record(book, route, unit, rows, checked):
    if not bk.ID_RE.fullmatch(route):
        raise bk.BookError("Use a stable route ID for recording portable cards")
    book.load_route(route)
    available = {row["id"]: row for row in rows}
    for cid, digest in checked.items():
        row = available.get(cid)
        if row is None or row["sha256"] != digest or row["status"] == "local-input":
            raise bk.BookError(f"POOL-CHECK {cid}: use an exact portable preview without local inputs")
    return sharing.write_receipt(book, route, unit, checked)


def export(rows, missing, seeds, output: Path, version: str, terms: str | None):
    blocked = [row["id"] for row in rows if row["status"] != "ready"] + [row["id"] for row in missing]
    if blocked:
        raise bk.BookError(f"POOL-BLOCKED {len(blocked)}: " + ", ".join(blocked[:12]) + "; list the pool without --out")
    if not VERSION.fullmatch(version):
        raise bk.BookError("Use a short package version containing letters, digits, dots, underscores or hyphens")
    if terms and sharing.LOCAL_INPUT.search(terms):
        raise bk.BookError("Remove local paths or file inclusions from the reuse terms")
    if output.exists() or output.is_symlink():
        raise bk.BookError(f"Choose a new package directory: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".pool-export-", dir=output.parent) as tmp:
        stage = Path(tmp) / "package"
        stage.mkdir()
        write_cards(rows, stage)
        data = {"schema": 1, "version": version, "seeds": list(dict.fromkeys(seeds)), "reuse_terms": terms,
                "cards": {row["id"]: {"path": row["path"], "sha256": row["sha256"]} for row in rows}}
        (stage / MANIFEST).write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                                      encoding="utf-8")
        result = verify(stage)
        stage.rename(output)
    return result


def verify(directory: Path, against: Path | None = None):
    files = set()
    for path in directory.rglob("*"):
        if path.is_symlink():
            raise bk.BookError(f"Links are outside the pool package format: {path.relative_to(directory)}")
        if path.is_file():
            files.add(path.relative_to(directory).as_posix())
    try:
        data = json.loads((directory / MANIFEST).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise bk.BookError("Invalid JSON in the portable pool manifest") from exc
    if (not isinstance(data, dict) or type(data.get("schema")) is not int or data["schema"] != 1
            or not isinstance(data.get("version"), str)
            or not VERSION.fullmatch(data["version"]) or not isinstance(data.get("cards"), dict) or not data["cards"]
            or (data.get("reuse_terms") is not None and not isinstance(data["reuse_terms"], str))):
        raise bk.BookError("Invalid portable pool manifest")
    if sharing.LOCAL_INPUT.search(data.get("reuse_terms") or ""):
        raise bk.BookError("Reuse terms contain a local path or file inclusion")
    records = data["cards"]
    expected = {MANIFEST}
    for cid, row in records.items():
        if (not bk.ID_RE.fullmatch(cid) or not isinstance(row, dict) or not isinstance(row.get("path"), str)
                or not _card_path(row["path"], cid) or not isinstance(row.get("sha256"), str)
                or not sharing.DIGEST.fullmatch(row["sha256"])):
            raise bk.BookError(f"Invalid pool manifest entry: {cid}")
        path = row["path"]
        if path not in files or _sha((directory / path).read_bytes()) != row["sha256"]:
            raise bk.BookError(f"POOL-HASH {cid}: missing or changed bytes")
        expected.add(path)
    if expected != files:
        raise bk.BookError("Unexpected files in portable pool: " + ", ".join(sorted(files - expected)[:10]))
    seeds = data.get("seeds")
    if not isinstance(seeds, list) or not seeds or any(not isinstance(cid, str) or cid not in records for cid in seeds):
        raise bk.BookError("Manifest seeds must name cards in the package")
    book = bk.Book(directory, use_cache=False)
    if set(book.cards) != records.keys():
        raise bk.BookError("Parsed card IDs differ from the pool manifest")
    labels = _label_index(book)
    for cid, card in book.cards.items():
        if not _portable(card) or card.path != directory / records[cid]["path"]:
            raise bk.BookError(f"Invalid portable card: {cid}")
        _, content, _ = _projection(card)
        if content != card.path.read_bytes() or sharing.LOCAL_INPUT.search(content.decode("utf-8")):
            raise bk.BookError(f"POOL-PROJECTION {cid}: unexpected metadata, text fields or local input")
        targets, unresolved = _references(card, labels)
        if missing := sorted(targets - records.keys()) + unresolved:
            raise bk.BookError(f"POOL-REFERENCES {cid}: " + ", ".join(missing))
    checks = bk.check(book)
    if checks["errors"]:
        raise bk.BookError("\n".join(checks["errors"]))
    existing = bk.Book(against, use_cache=False).cards if against else {}
    matches, conflicts = [], []
    for cid in sorted(existing.keys() & records.keys()):
        card = existing[cid]
        same = _portable(card) and _sha(_projection(card)[1]) == records[cid]["sha256"]
        (matches if same else conflicts).append(cid)
    return {"cards": len(records), "version": data["version"], "terms_set": bool(data.get("reuse_terms")),
            "warnings": checks["warnings"], "matching": matches, "conflicts": conflicts}
