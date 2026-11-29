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

VALUE_RE = re.compile(r"\b(IC50|IC₅₀|Ki|Kd|EC50|EC₅₀)\s*(?:values?\s*)?(?:of|=|~|≈|:)?\s*(?:are\s*)?([\d.]+)\s*(?:-|–|to)?\s*([\d.]+)?\s*(pM|nM|µM|μM|uM|mM)",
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
    names = {}

    def add(name, keys):
        if name:
            names.setdefault(key(name), set()).update(keys)
    for hs in P.highlights.values():
        for g in hs.get("groups") or []:
            if isinstance(g, dict):
                ks = lit.keys_of(g)
                for k in ks:
                    add(k, [k])
                if ks:
                    for n in [g.get("label")] + list(g.get("aliases") or []):
                        add(n, ks)
    for r in P.records.values():
        v = r.get("value") if isinstance(r.get("value"), dict) else {}
        k = (r.get("about") or {}).get(P.schema.get("key_role", "target"))
        if k and v.get("name"):
            add(v["name"], [k])
        if k:
            add(k, [k])
    for n, ks in ((P.cfg.get("vendor") or {}).get("names") or {}).items():
        add(n, ks if isinstance(ks, list) else [ks])
    return names


def find_targets(text, names):
    """Keys whose names occur in the text as whole words (longest names first)."""
    found, spans = [], []
    words = re.findall(r"[A-Za-z0-9α-ωΑ-Ω][A-Za-z0-9α-ωΑ-Ω\-/]*", text)
    # try windows of up to 4 words, longest first
    for size in (4, 3, 2, 1):
        for i in range(len(words) - size + 1):
            if any(i < e and i + size > s for s, e in spans):
                continue
            k = key(" ".join(words[i:i + size]))
            if k in names:
                spans.append((i, i + size))
                for g in sorted(names[k]):
                    if g not in found:
                        found.append(g)
    return found


def read_pages(P, folder, src):
    headings = (P.cfg.get("vendor") or {}).get("sections") or ["Biological Activity", "Description"]
    names = vocabulary(P)
    by_name = {key(it.get("name")): it["id"] for it in P.items or [] if isinstance(it, dict)}
    by_name.update({key(re.sub(r"\s+(hydrochloride|dihydrochloride|mesylate|maleate|citrate|malate|succinate|"
                               r"camsylate|trifluoroacetate|acetate)$", "", it.get("name") or "", flags=re.I)): it["id"]
                    for it in P.items or [] if isinstance(it, dict)})
    recs, unmatched = [], []
    for f in sorted(Path(folder).iterdir()):
        if f.suffix.lower() not in (".html", ".htm", ".txt"):
            continue
        title, text = page_text(f)
        iid = None
        for cand in (title.split("|")[0], f.stem.replace("_", " ")):
            iid = iid or by_name.get(key(cand))
        if iid is None:
            unmatched.append(f.name); continue
        desc = section(text, headings) or text.strip()[:2000]
        values = [{"measure": m.group(1).replace("₅₀", "50"), "value": float(m.group(2)),
                   "upper": float(m.group(3)) if m.group(3) else None, "unit": m.group(4).replace("μ", "µ").replace("uM", "µM")}
                  for m in VALUE_RE.finditer(desc)]
        recs.append({"id": f"desc-{iid}", "kind": "description", "src": src, "loc": f"{f.name}: {headings[0]}",
                     "extraction": "text", "provenance": "primary", "about": {P.schema["subject"]: iid},
                     "value": {"keys": find_targets(desc, names), "values": values, "text_fp": lit.sha8(lit.norm(desc)),
                               "file": str(f)}})
    return recs, unmatched


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="vendor_pages.py")
    ap.add_argument("--root", default=".")
    ap.add_argument("--dir", required=True)
    ap.add_argument("--src", required=True)
    a = ap.parse_args(argv)
    P = lit.Project(a.root)
    recs, unmatched = read_pages(P, a.dir, a.src)
    (P.root / "pool/records").mkdir(parents=True, exist_ok=True)
    (P.root / "pool/records/descriptions.yaml").write_text(yaml.safe_dump(recs, allow_unicode=True, sort_keys=False,
                                                                          width=110), encoding="utf-8")
    print(f"{len(recs)} descriptions; files not matched to an item: {unmatched or '-'}")
    return 0
