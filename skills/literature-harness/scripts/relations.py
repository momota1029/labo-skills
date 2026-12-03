# -*- coding: utf-8 -*-
"""Relations between targets that the literature already holds, as records, so that the lines of a map that run from a target
onward rest on something other than a guess.

The lines of a map have different footings, and the harness keeps them apart:
  - a drug on its target: the user's own table (given, not argued);
  - a target onward (kinase -> substrate, receptor -> pathway): what curated databases hold from the literature — here SIGNOR,
    one record per relation with the papers it rests on (`pool/records/relations-signor.yaml`, kind `relation`);
  - what a drug does to the subject of the survey: the survey's own statements;
  - nothing found: no line (a line is not made up to fill a gap).
`fetch` reads the genes the project names (nodes of the maps, genes of the list's classes, the marker panel), selects the relations
among them and from them to phenotypes, and writes them. `by_pair` is what a map reads.
"""
import yaml

import lit

SRC = "src-signor"
FILE = "pool/records/relations-signor.yaml"


def fetch(P, genes=None, taxid="9606", offline=False):
    from adapters import signor as S
    from adapters.http import Fetcher
    import genes as G
    F = Fetcher(P.path("cache", "cache"), offline=offline, delay=0.4)
    release, all_rows = S.rows(F)
    want = sorted(set(genes) if genes else set(G.collect(P)))
    sel = S.select(all_rows, want, (taxid,))
    recs, seen = [], set()
    for r in sel:
        sid = r.get("SIGNOR_ID")
        if not sid or sid in seen:
            continue
        seen.add(sid)
        t = S.edge_type(r)
        pm = [x for x in (r.get("PMID") or "").replace(";", ",").split(",") if x.strip().isdigit()]
        val = {"to": r["ENTITYB"], "to_type": r["TYPEB"], "type": t, "effect": r["EFFECT"], "mechanism": r["MECHANISM"] or None,
               "residue": r["RESIDUE"] or None, "taxid": r["TAX_ID"] or None, "signor_id": sid,
               "score": float(r["SCORE"]) if (r.get("SCORE") or "").replace(".", "", 1).isdigit() else None}
        recs.append({"id": f"rel-{sid.lower()}", "kind": "relation", "src": SRC, "src_release": release, "loc": f"{sid} ({release})",
                     "extraction": "database", "provenance": "cited", "origin": {"ref": ("PMID:" + ",".join(pm)) if pm else "SIGNOR curation"},
                     "about": {P.schema.get("key_role", "target"): r["ENTITYA"]}, "value": {k: v for k, v in val.items() if v}})
    (P.root / FILE).write_text("# Causal relations between the project's genes, from SIGNOR (" + release + "). Made by `lit.py relations-fetch`.\n"
                               + yaml.safe_dump(recs, allow_unicode=True, sort_keys=False, width=140), encoding="utf-8")
    return release, len(recs), len(want)


def by_pair(P):
    """{(gene A, gene B or phenotype): [record]} from the records of kind relation."""
    out = {}
    for rid, r in P.records.items():
        if r.get("kind") != "relation":
            continue
        a = (r.get("about") or {}).get(P.schema.get("key_role", "target"))
        b = (r.get("value") or {}).get("to")
        if a and b:
            out.setdefault((a, b), []).append(r)
    return out
