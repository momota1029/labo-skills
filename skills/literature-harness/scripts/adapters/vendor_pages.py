# -*- coding: utf-8 -*-
"""Adapter: descriptions of items from pages the user saved by hand (a vendor's product pages, datasheets
as text), for a site that does not allow automated access. Nothing is fetched.

Each file (HTML or plain text) is matched to an item by its title or file name; the description section
(headings in [vendor].sections, default "Biological Activity" and "Description") is read; target names are
matched against the project's vocabulary (key symbols, protein names from records, group labels and their
aliases, [vendor].names); potency values (IC50, Ki, Kd, EC50) are extracted with their units. One
`description` record per item cites the file and holds the targets, the values and the text's fingerprint;
the text itself stays in the user's folder (local only).

    python3 <skill>/scripts/vendor_pages.py --root <project> --dir <folder> --src <source card>
"""
import html as H
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lit  # noqa: E402

VALUE_RE = re.compile(r"\b(IC50|IC₅₀|Ki|Kd|EC50|EC₅₀)\s*(?:values?\s*)?(?:of|=|~|≈|:)?\s*(?:are\s*)?([\d.]+)\s*(-|–|to|and|,)?\s*([\d.]+)?\s*(pM|nM|µM|μM|uM|mM)",
                      re.I)


def key(s):
    return re.sub(r"[\s\-‐–_/(),.]+", "", str(s)).lower()


def page_text(path):
    raw = Path(path).read_text(encoding="utf-8", errors="replace")
    if Path(path).suffix.lower() in (".html", ".htm"):
        title = re.search(r"<title[^>]*>(.*?)</title>", raw, re.S | re.I)
        raw = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
        raw = re.sub(r"<(h[1-6]|p|div|li|br|tr|section)[^>]*>", "\n", raw, flags=re.I)
        text = H.unescape(re.sub(r"<[^>]+>", " ", raw))
        return (H.unescape(title.group(1)).strip() if title else ""), re.sub(r"[ \t]+", " ", text)
    return "", raw


def section(text, headings):
    """Text under the first heading found, up to the next short line that looks like a heading."""
    lines = [x.strip() for x in text.splitlines()]
    for i, line in enumerate(lines):
        if any(line.lower().startswith(h.lower()) for h in headings):
            body = []
            for nxt in lines[i + 1:]:
                if body and nxt and len(nxt) < 40 and not nxt.endswith(".") and nxt[:1].isupper() and len(body) > 0 \
                        and not re.search(r"\d", nxt):
                    break
                if nxt:
                    body.append(nxt)
            return " ".join(body).strip()
    return ""


def vocabulary(P):
    """name -> keys, from keys themselves, protein names in records, group labels and aliases, and
    [vendor].names."""
    role = P.schema.get("key_role", "target")
    keys = {}   # a name that is itself a key stands for that key only (EGFR is EGFR, not its group)
    for r in P.records.values():
        k = (r.get("about") or {}).get(role)
        if k and len(P.key_members(k)) == 1:
            keys[key(k)] = k
    for hs in P.highlights.values():
        for g in hs.get("groups") or []:
            for k in lit.keys_of(g) if isinstance(g, dict) else []:
                keys[key(k)] = k
    names = {kk: {k} for kk, k in keys.items()}

    def add(name, ks):
        if name and key(name) not in keys:
            names.setdefault(key(name), set()).update(ks)
    for canon, info in ((P.vocab or {}).get(role) or {}).items():   # families and their aliases, from vocab.yaml
        if isinstance(info, dict):
            for n in [canon] + list(info.get("aliases") or []):
                add(n, P.key_members(canon))
    for hs in P.highlights.values():
        for g in hs.get("groups") or []:
            if isinstance(g, dict):
                ks = lit.keys_of(g)
                if ks:
                    for n in [g.get("label")] + list(g.get("aliases") or []):
                        add(n, ks)
    for r in P.records.values():
        v = r.get("value") if isinstance(r.get("value"), dict) else {}
        k = (r.get("about") or {}).get(P.schema.get("key_role", "target"))
        if k and v.get("name"):
            add(v["name"], [k])
    for n, ks in ((P.cfg.get("vendor") or {}).get("names") or {}).items():
        add(n, ks if isinstance(ks, list) else [ks])
    return names


def find_targets(text, names):
    """Keys whose names occur in the text as whole words (longest names first). A word joined by a hyphen
    or a slash is tried whole and in parts, so "EGFR-kinase", "VEGFR-2" and "Akt/PKB" are all found."""
    words = re.findall(r"[A-Za-z0-9α-ωΑ-Ω][A-Za-z0-9α-ωΑ-Ω\-/]*", text)
    split = [w for word in words for w in re.split(r"[-/]", word) if w]
    found = []
    for seq in (words, split) if split != words else (words,):
        spans = []
        for size in (4, 3, 2, 1):          # windows of up to 4 words, longest first
            for i in range(len(seq) - size + 1):
                if any(i < e and i + size > s for s, e in spans):
                    continue
                k = key(" ".join(seq[i:i + size]))
                if k in names:
                    spans.append((i, i + size))
                    for g in sorted(names[k]):
                        if g not in found:
                            found.append(g)
    return found


SALT = re.compile(r"\s+(hydrochloride|dihydrochloride|mesylate|maleate|citrate|malate|succinate|camsylate|"
                  r"trifluoroacetate|acetate)$", re.I)


def item_names(P):
    """normalised name -> item id; the name without its salt too, but an exact name always wins (a list
    holding both "X" and "X hydrochloride" must not send "X" to the salt), and so does the parent of a
    `same_as` pair."""
    items = [it for it in P.items or [] if isinstance(it, dict) and it.get("name")]
    by_name = {}
    for it in items:                                   # salt stripped first: exact names overwrite them
        k = key(SALT.sub("", it["name"]))
        if k not in by_name or not it.get("same_as"):
            by_name.setdefault(k, it["id"])
            if not it.get("same_as"):
                by_name[k] = it["id"]
    for it in items:
        by_name[key(it["name"])] = it["id"]
    return by_name


def match_item(P, *names):
    by_name = item_names(P)
    for n in names:
        if n and by_name.get(key(str(n).split("|")[0])):
            return by_name[key(str(n).split("|")[0])]
    return None


def config(P):
    """[vendor]: dir (folder of saved pages), src (source card), link (which [links.<name>] opens an item's
    page), label (the vendor's name)."""
    v = P.cfg.get("vendor") or {}
    return {"dir": P.root / v["dir"] if v.get("dir") else None, "src": v.get("src"), "link": v.get("link"),
            "label": v.get("label") or v.get("link") or "vendor"}


def file_name(name):
    return re.sub(r"[^\w\-+(). ]+", "_", str(name)).strip()[:120] or "page"


def save_page(P, item_id, text, title="", url=""):
    """Save text the user copied from a page (or sent from a bookmarklet) as <item name>.txt in [vendor].dir,
    then rewrite the description records. Returns {item, file, keys, warning}."""
    cf = config(P)
    if cf["dir"] is None or not cf["src"]:
        raise ValueError("[vendor] dir and src are not set in harness.toml")
    iid = item_id or match_item(P, title)
    if iid is None:
        return {"item": None, "warning": "どの項目のページか、題名から分からなかった"}
    it = P.item(iid) or {}
    cf["dir"].mkdir(parents=True, exist_ok=True)
    f = cf["dir"] / f"{file_name(it.get('name') or iid)}.txt"
    head = "".join(f"{k}: {v}\n" for k, v in (("Title", title), ("URL", url)) if v)
    f.write_text(head + ("\n" if head else "") + text, encoding="utf-8")
    warn = None
    names = {key(it.get("name")), key(SALT.sub("", it.get("name") or ""))} - {""}
    flat = key(text)
    if not any(n in flat for n in names):
        warn = f"貼った文に「{it.get('name')}」の名前が見当たらない（別の化合物のページかもしれない）"
    recs = write_records(P)
    rec = next((r for r in recs if r["about"].get(P.schema["subject"]) == iid), None)
    return {"item": iid, "name": it.get("name"), "file": f.name, "keys": (rec or {}).get("value", {}).get("keys", []),
            "warning": warn}


def write_records(P):
    cf = config(P)
    recs, _ = read_pages(P, cf["dir"], cf["src"])
    (P.root / "pool/records").mkdir(parents=True, exist_ok=True)
    (P.root / "pool/records/descriptions.yaml").write_text(
        yaml.safe_dump(recs, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
    return recs


def saved_items(P):
    cf = config(P)
    if cf["dir"] is None or not cf["dir"].is_dir():
        return set()
    by_name = item_names(P)
    return {by_name[key(f.stem.replace("_", " "))] for f in cf["dir"].iterdir()
            if f.suffix.lower() in (".html", ".htm", ".txt") and key(f.stem.replace("_", " ")) in by_name}


def values_in(text):
    """Potency values with their units; "IC50 values are 5 and 40 nM" gives two values, "5 - 40 nM" a range."""
    values = []
    for m in VALUE_RE.finditer(text or ""):
        v = {"measure": m.group(1).replace("₅₀", "50"), "value": float(m.group(2)),
             "unit": m.group(5).replace("μ", "µ").replace("uM", "µM")}
        if m.group(4) and m.group(3) in ("and", ","):     # two values (often for two targets, in order)
            values += [v, {**v, "value": float(m.group(4))}]
        else:
            values.append({**v, "upper": float(m.group(4))} if m.group(4) else v)
    return values


def read_pages(P, folder, src):
    headings = (P.cfg.get("vendor") or {}).get("sections") or ["Biological Activity", "Description"]
    names = vocabulary(P)
    by_name = item_names(P)
    recs, unmatched = [], []
    for f in sorted(Path(folder).iterdir()):
        if f.suffix.lower() not in (".html", ".htm", ".txt"):
            continue
        title, text = page_text(f)
        if not title and text.startswith("Title: "):
            title = text.split("\n", 1)[0][7:]
        iid = None
        for cand in (title.split("|")[0], f.stem.replace("_", " ")):
            iid = iid or by_name.get(key(cand))
        if iid is None:
            unmatched.append(f.name); continue
        desc = section(text, headings) or text.strip()[:2000]
        values = values_in(desc)
        recs.append({"id": f"desc-{iid}", "kind": "description", "src": src, "loc": f"{f.name}: {headings[0]}",
                     "extraction": "text", "provenance": "primary", "about": {P.schema["subject"]: iid},
                     "value": {"keys": find_targets(desc, names), "values": values, "text_fp": lit.sha8(lit.norm(desc)),
                               "file": str(f)}})
    return recs, unmatched


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="vendor_pages.py")
    ap.add_argument("--root", default=".")
    ap.add_argument("--dir", help="default [vendor].dir")
    ap.add_argument("--src", help="default [vendor].src")
    a = ap.parse_args(argv)
    P = lit.Project(a.root)
    recs, unmatched = read_pages(P, a.dir or config(P)["dir"], a.src or config(P)["src"])
    (P.root / "pool/records").mkdir(parents=True, exist_ok=True)
    (P.root / "pool/records/descriptions.yaml").write_text(yaml.safe_dump(recs, allow_unicode=True, sort_keys=False,
                                                                          width=110), encoding="utf-8")
    print(f"{len(recs)} descriptions; files not matched to an item: {unmatched or '-'}")
    return 0
