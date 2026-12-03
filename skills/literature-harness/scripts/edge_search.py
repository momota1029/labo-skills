# -*- coding: utf-8 -*-
"""One search for each edge of a diagram: the names of its two ends together with the project's context, written into
the search ledger so that every hit is screened and every decision has a reason. A diagram's dashed edges are the ones
nobody has read papers for; this finds the papers to read, edge by edge, and the ledger says which edge each search
serves (`edges: [{diagram, edge}]`) so that the page can show how many papers an edge has and which edges nobody found any
for. The names of an end are the node's `names` (synonyms, protein and gene names) and its `genes`; an end with neither is
not searched and is reported. The context is `[edge_search].context` of harness.toml, a PubMed expression for what the
project is about; `cap` is how many hits a search keeps. Searches that exist are kept unless `again`.

    lit.py edge-search --diagram ID [--edge ID ...] [--all] [--again] [--dry] [--oa] [--no-context]

`--oa` searches PMC's open-access subset (every hit has a licence that can be read; ledger ids end in `-oa`); `--no-context` leaves
the project's context out, for an edge of general biology whose papers need not be about the project's subject.
"""
import re
import sys
from pathlib import Path

import yaml

import lit


def names_of(dg, nid):
    n = (dg.get("nodes") or {}).get(nid) or {}
    out = []
    for x in list(n.get("names") or []) + list(n.get("genes") or []):
        x = str(x).strip()
        if x and x.lower() not in {o.lower() for o in out}:
            out.append(x)
    return out


def phrase(names):
    return "(" + " OR ".join(f'"{x}"[tiab]' for x in names) + ")"


def term(dg, edge, context):
    a, b = names_of(dg, edge["from"]), names_of(dg, edge["to"])
    if not a or not b:
        return None
    return f"{phrase(a)} AND {phrase(b)}" + (f" AND ({context})" if context else "")


def sid_of(did, eid, oa=False, general=False):
    return "e-" + re.sub(r"[^a-z0-9]+", "-", f"{did}-{eid}".lower()).strip("-") + ("-oa" if oa else "") + ("-gen" if general else "")


def run(P, did, only=(), every=False, again=False, dry=False, oa=False, no_context=False):
    from adapters import pubmed as PM
    from adapters.http import Fetcher
    dg = P.diagrams.get(did)
    if dg is None:
        raise SystemExit(f"{did}: no such diagram ({', '.join(P.diagrams)})")
    cfg = P.cfg.get("edge_search") or {}
    context, cap = ("" if no_context else cfg.get("context") or ""), int(cfg.get("cap") or 60)
    F = None if dry else Fetcher(P.path("cache", "cache"), delay=0.4)
    done, skipped = [], []
    for e in dg.get("edges") or []:
        if only and e["id"] not in only:
            continue
        if e.get("claim") and not every and not only:
            continue                               # an edge a statement already stands on
        t = term(dg, e, context)
        sid = sid_of(did, e["id"], oa, no_context)
        if t is None:
            skipped.append((e["id"], "an end has no names or genes"))
            continue
        if sid in P.searches and not again:
            skipped.append((e["id"], "already searched"))
            continue
        if dry:
            print(f"{sid}: {t}")
            continue
        led = PM.ledger(P, sid, t, F.today, terms="src-pmc" if oa else "src-pubmed", cap=cap, F=F, oa=oa)
        f = P.root / "search" / f"{sid}.yaml"
        d = yaml.safe_load(f.read_text(encoding="utf-8"))
        d["edges"] = [{"diagram": did, "edge": e["id"]}]
        f.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
        done.append((e["id"], led["reported_total"], led["count"]))
        print(f"{sid}: {led['reported_total']} reported, {led['count']} kept", flush=True)
    for eid, why in skipped:
        print(f"  skipped {eid}: {why}")
    return done


def edge_papers(P):
    """{(diagram, edge): [hit ids]} from the ledger: the papers searched for each edge, by what was decided."""
    out = {}
    for sid, s in P.searches.items():
        for ed in s.get("edges") or []:
            inc = [h for h, d in (s.get("decisions") or {}).items() if isinstance(d, dict) and d.get("decision") == "include"]
            out[(ed["diagram"], ed["edge"])] = {"search": sid, "found": len(s.get("hits") or {}),
                                                "screened": len(s.get("decisions") or {}), "included": inc}
    return out
