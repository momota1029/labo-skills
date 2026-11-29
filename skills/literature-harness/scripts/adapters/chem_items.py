# -*- coding: utf-8 -*-
"""Adapter: resolve the items of a list of compound names to ChEMBL (CC BY-SA 3.0).

For each item ChEMBL's molecule search is asked once with the name (salt or solvate words dropped), and
a returned molecule counts only when its preferred name or a synonym equals the name or a variant exactly,
ignoring case, spaces and hyphens. One parent compound gives `ids.chembl`, the name that matched and the
mechanisms ChEMBL lists; several parents or none leave the item `unresolved`
with the reason and candidates, never a guess. Items that resolve to the same parent are marked
`same_as` the first of them. Nothing but the names is sent.

    python3 <skill>/scripts/resolve_items.py --root <project> [--offline] [--src SRC]
"""
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lit  # noqa: E402
from adapters.http import Fetcher, q  # noqa: E402

CHEMBL = "https://www.ebi.ac.uk/chembl/api/data"
SALT_WORDS = ("hydrochloride", "dihydrochloride", "trihydrochloride", "hydrobromide", "mesylate", "dimesylate",
              "maleate", "citrate", "malate", "succinate", "camsylate", "trifluoroacetate", "acetate", "tosylate",
              "sulfate", "fumarate", "tartrate", "phosphate", "hydrate", "monohydrate", "dihydrate", "sodium salt",
              "potassium salt", "salt")


def base_name(name):
    s = re.sub(r",\s*(sodium|potassium)\s+salt\s*$", "", name.strip(), flags=re.I)
    changed = True
    while changed:
        changed = False
        for w in SALT_WORDS:
            m = re.match(rf"^(.*\S)\s+{re.escape(w)}$", s, flags=re.I)
            if m:
                s, changed = m.group(1), True
    return s


def variants(name):
    out = []
    for v in (name, base_name(name)):
        for x in (v, v.replace(" ", "-"), v.replace(" ", ""), re.sub(r"\s*-\s*", " ", v)):
            x = x.strip()
            if x and x not in out:
                out.append(x)
    b = base_name(name)
    if re.match(r"^sodium\s+", b, flags=re.I):
        out.append(re.sub(r"^sodium\s+", "", b, flags=re.I))
    return out


def key(s):
    return re.sub(r"[\s\-‐–]+", "", str(s)).lower()


def names_of(m):
    out = [m.get("pref_name")] + [s.get("molecule_synonym") for s in m.get("molecule_synonyms") or []]
    return [x for x in out if x]


def lookup(F, query, wanted):
    """Molecules from one search whose preferred name or a synonym equals a wanted name (by key)."""
    data = F.json(f"{CHEMBL}/molecule/search.json?{q({'q': query, 'limit': 25})}")
    hits = []
    for m in data.get("molecules") or []:
        matched = [n for n in names_of(m) if key(n) in wanted]
        if matched:
            hits.append((m, matched[0]))
    return hits


def parent_of(m):
    return ((m.get("molecule_hierarchy") or {}).get("parent_chembl_id")) or m.get("molecule_chembl_id")


def mechanisms(F, chembl_id):
    data = F.json(f"{CHEMBL}/mechanism.json?{q({'molecule_chembl_id': chembl_id, 'limit': 50})}")
    out = []
    for r in data.get("mechanisms") or []:
        row = {"target": r.get("target_chembl_id"), "action": r.get("action_type"), "what": r.get("mechanism_of_action")}
        if row not in out:
            out.append(row)
    return out


def lookup_exact(F, v):
    """Exact preferred name or synonym (slow on the server; the thorough pass)."""
    for field in ("pref_name__iexact", "molecule_synonyms__molecule_synonym__iexact"):
        mols = F.json(f"{CHEMBL}/molecule.json?{q({field: v, 'limit': 20})}").get("molecules") or []
        if mols:
            return [(m, v) for m in mols]
    return []


def target_genes(F, tid):
    """Gene symbols of a ChEMBL target's components (a protein family or complex has several)."""
    d = F.json(f"{CHEMBL}/target/{tid}.json")
    genes = []
    for c in d.get("target_components") or []:
        for s in c.get("target_component_synonyms") or []:
            if s.get("syn_type") == "GENE_SYMBOL" and s.get("component_synonym") not in genes:
                genes.append(s["component_synonym"])
                break
    return {"genes": genes, "organism": d.get("organism"), "type": d.get("target_type")}


def add_target_genes(F, items):
    """Fill mechanisms[].genes (and organism) for resolved items; a failing lookup leaves the gap visible."""
    cache = {}
    for it in items:
        for m in it.get("mechanisms") or []:
            tid = m.get("target")
            if not tid or m.get("genes"):
                continue
            if tid not in cache:
                try:
                    cache[tid] = target_genes(F, tid)
                except Exception as e:   # noqa: BLE001
                    cache[tid] = {"error": f"{type(e).__name__}"}
            info = cache[tid]
            if info.get("genes"):
                m["genes"], m["organism"] = info["genes"], info.get("organism")
            elif info.get("error"):
                m["genes_error"] = info["error"]
    return items


def activity_targets(F, chembl_id, min_p=6.0, within=1.0, max_targets=6, cap=1000):
    """Main human single-protein targets from measured activities: median pChEMBL per target, kept when
    at least min_p and within `within` log units of the strongest; the number of documents is kept."""
    rows = F.json(f"{CHEMBL}/activity.json?{q({'molecule_chembl_id': chembl_id, 'pchembl_value__gte': min_p, 'limit': cap, 'only': 'target_chembl_id,pchembl_value,document_chembl_id,target_organism'})}").get("activities") or []
    by = {}
    for r in rows:
        if r.get("target_organism") != "Homo sapiens" or not r.get("pchembl_value"):
            continue
        d = by.setdefault(r["target_chembl_id"], {"p": [], "docs": set()})
        d["p"].append(float(r["pchembl_value"]))
        d["docs"].add(r.get("document_chembl_id"))
    stats = []
    for tid, d in by.items():
        ps = sorted(d["p"])
        med = ps[len(ps) // 2] if len(ps) % 2 else (ps[len(ps) // 2 - 1] + ps[len(ps) // 2]) / 2
        stats.append({"target": tid, "median_p": round(med, 2), "n": len(ps), "docs": len(d["docs"])})
    if not stats:
        return []
    best = max(s["median_p"] for s in stats)
    keep = sorted([s for s in stats if s["median_p"] >= best - within], key=lambda s: (-s["median_p"], -s["docs"]))
    return keep[:max_targets]


def add_activity_targets(F, items, **kw):
    """Fill activity_targets[] (with genes of single-protein targets) for resolved items."""
    cache = {}
    for it in items:
        cid = (it.get("ids") or {}).get("chembl")
        if not cid or it.get("same_as") or it.get("activity_targets") is not None:
            continue
        try:
            tg = activity_targets(F, cid, **kw)
        except Exception as e:   # noqa: BLE001
            it["activity_error"] = type(e).__name__
            continue
        for s in tg:
            if s["target"] not in cache:
                try:
                    cache[s["target"]] = target_genes(F, s["target"])
                except Exception:   # noqa: BLE001
                    cache[s["target"]] = {}
            info = cache[s["target"]]
            if info.get("type") == "SINGLE PROTEIN":
                s["genes"] = info.get("genes") or []
        it["activity_targets"] = [s for s in tg if s.get("genes")]
    return items


def mechanism_records(items, src="src-chembl", release=None):
    """One database record per item and target gene: the item acts on the gene (ChEMBL mechanism)."""
    recs = []
    for it in items:
        if it.get("same_as"):
            continue
        cid = (it.get("ids") or {}).get("chembl")
        for m in it.get("mechanisms") or []:
            for g in m.get("genes") or []:
                rid = f"mech-{it['id']}-{g}"
                if any(r["id"] == rid for r in recs):
                    continue
                r = {"id": rid, "kind": "mechanism", "src": src, "loc": f"ChEMBL mechanism {cid} → {m.get('target')}",
                     "extraction": "database", "provenance": "database",
                     "about": {"intervention": it["id"], "target": g},
                     "value": {"action": m.get("action"), "what": m.get("what"), "target_chembl": m.get("target"),
                               "organism": m.get("organism")}}
                if release:
                    r["src_release"] = release
                recs.append(r)
        for s in it.get("activity_targets") or []:
            for g in s.get("genes") or []:
                rid = f"act-{it['id']}-{g}"
                if any(r["id"] == rid for r in recs) or any(r["id"] == f"mech-{it['id']}-{g}" for r in recs):
                    continue
                r = {"id": rid, "kind": "target-activity", "src": src,
                     "loc": f"ChEMBL activities of {cid} on {s['target']} (pChEMBL ≥ 6)", "extraction": "database",
                     "provenance": "cited", "origin": {"ref": f"{s['docs']} documents in ChEMBL"},
                     "about": {"intervention": it["id"], "target": g},
                     "value": s["median_p"], "unit": "p", "n": {"measurements": s["n"], "documents": s["docs"]}}
                if release:
                    r["src_release"] = release
                recs.append(r)
    return recs


def resolve(F, name, thorough=False):
    tried = variants(name)
    wanted = {key(v) for v in tried}
    queries = []
    for qy in (base_name(name), name):
        if qy not in queries:
            queries.append(qy)
    passes = [lambda qy=qy: lookup(F, qy, wanted) for qy in queries]
    if thorough:
        passes += [lambda v=v: lookup_exact(F, v) for v in tried]
    for run in passes:
        hits = run()
        if not hits:
            continue
        parents = sorted({parent_of(m) for m, _ in hits})
        if len(parents) == 1:
            own = [m for m, _ in hits if m.get("molecule_chembl_id") == parents[0]]
            return {"ids": {"chembl": parents[0]}, "matched": hits[0][1],
                    "pref_name": (own[0] if own else hits[0][0]).get("pref_name")}
        return {"unresolved": f"several ChEMBL parents carry the name '{hits[0][1]}'", "candidates": parents}
    how = "exact name and synonym lookups and the molecule search" if thorough else "the molecule search"
    return {"unresolved": f"no ChEMBL molecule carries these names ({how}): " + "; ".join(tried)}


def resolve_items(F, items, src=None, with_mechanisms=True, thorough=False):
    first_of = {}
    for it in items:
        if not isinstance(it, dict) or it.get("ids"):
            if isinstance(it, dict) and (it.get("ids") or {}).get("chembl"):
                first_of.setdefault(it["ids"]["chembl"], it["id"])
            continue
        try:
            got = resolve(F, it["name"], thorough)
        except Exception as e:   # noqa: BLE001  a server error leaves this item unresolved, not the run
            got = {"unresolved": f"lookup failed ({type(e).__name__}: {str(e)[:80]}); run again"}
        it.pop("unresolved", None); it.pop("candidates", None)
        it.update(got)
        it.setdefault("type", "compound")
        if src:
            it["resolved_by"] = src
        cid = (it.get("ids") or {}).get("chembl")
        if cid:
            if cid in first_of and first_of[cid] != it["id"]:
                it["same_as"] = first_of[cid]
            else:
                first_of[cid] = it["id"]
                if with_mechanisms:
                    try:
                        it["mechanisms"] = mechanisms(F, cid)
                    except Exception:   # noqa: BLE001
                        it.pop("mechanisms", None)
    return items


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="resolve_items.py")
    ap.add_argument("--root", default=".")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--src", help="source card of the database (for example src-chembl)")
    ap.add_argument("--thorough", action="store_true", help="also exact name and synonym lookups (slow)")
    ap.add_argument("--targets", action="store_true", help="add target genes and write pool/records/mechanisms.yaml")
    a = ap.parse_args(argv)
    P = lit.Project(a.root)
    F = Fetcher(P.path("cache", "cache"), offline=a.offline, delay=(P.cfg.get("fetch") or {}).get("delay", 0.3))
    items = [dict(i) for i in P.items or []]
    if a.thorough:   # the slow pass only for items still unresolved, and retry failed lookups
        for i in items:
            if str(i.get("unresolved", "")).startswith("lookup failed"):
                i.pop("unresolved")
    items = resolve_items(F, items, src=a.src, thorough=a.thorough)
    if a.targets:
        items = add_target_genes(F, items)
        items = add_activity_targets(F, items)
        src = P.sources.get(a.src or "src-chembl")
        recs = mechanism_records(items, a.src or "src-chembl", str(src.get("release")) if src is not None else None)
        (P.root / "pool/records").mkdir(parents=True, exist_ok=True)
        (P.root / "pool/records/mechanisms.yaml").write_text(
            yaml.safe_dump(recs, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
        print(f"{len(recs)} mechanism records")
    (P.root / "pool/items.yaml").write_text(yaml.safe_dump(items, allow_unicode=True, sort_keys=False, width=110),
                                            encoding="utf-8")
    ok = sum(1 for i in items if (i.get("ids") or {}).get("chembl"))
    print(f"{ok} of {len(items)} resolved; {sum(1 for i in items if i.get('same_as'))} same as another item")
    return 0
