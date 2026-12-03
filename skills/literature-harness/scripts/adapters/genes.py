# -*- coding: utf-8 -*-
"""Adapter: gene records from NCBI Gene (E-utilities, db=gene), for the species of the project (mouse by default).

A symbol is looked up by its official symbol (an alias match is kept but marked); the record keeps the symbol, the
Entrez ID, the official name, aliases, the chromosome and band, and the RefSeq summary text (NCBI's text, public
information; the terms are on the NCBI policies page and are the ones of the PubMed card). Nothing is guessed: a symbol
that finds no gene, or finds only an alias, says so. The client sends a generic `tool` name and no address; three requests a
second at most.

    python3 <skill>/scripts/lit.py --root <project> genes-fetch [SYMBOL ...]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adapters.http import q  # noqa: E402
from adapters import pubmed as PM  # noqa: E402

ORGANISM = "Mus musculus"


def lookup(F, symbol, organism=ORGANISM):
    """The gene record of a symbol in a species: {symbol, entrez, name, aliases, chromosome, band, summary, match} or
    {"missing": reason}."""
    term = f'"{symbol}"[Gene Name] AND "{organism}"[Organism]'
    d = F.json(f"{PM.EUTILS}/esearch.fcgi?{q({'db': 'gene', 'term': term, 'retmax': 5, 'retmode': 'json', 'tool': PM.TOOL})}")
    ids = (d.get("esearchresult") or {}).get("idlist") or []
    if not ids:
        return {"missing": f"no {organism} gene found for the name {symbol!r} in NCBI Gene"}
    s = F.json(f"{PM.EUTILS}/esummary.fcgi?{q({'db': 'gene', 'id': ','.join(ids), 'retmode': 'json', 'tool': PM.TOOL})}")
    res = s.get("result") or {}
    recs = [res[i] for i in ids if i in res]
    low = symbol.lower()
    exact = [r for r in recs if str(r.get("name") or "").lower() == low]
    if exact:
        r, match = exact[0], "symbol"
    else:                                     # only by an alias: take it only when exactly one gene carries that alias
        alias = [r for r in recs if low in [a.strip().lower() for a in str(r.get("otheraliases") or "").split(",")]]
        if len(alias) != 1:
            return {"missing": f"no official symbol {symbol!r} in {organism}; "
                               + (f"{len(alias)} genes carry it as an alias" if alias else "the hits do not carry it as an alias either")
                               + " (state the official symbol in pool/target-genes.yaml)"}
        r, match = alias[0], "alias"
    aliases = [a.strip() for a in str(r.get("otheraliases") or "").split(",") if a.strip()]
    return {"symbol": r.get("name"), "entrez": str(r.get("uid")), "name": r.get("description"), "aliases": aliases,
            "chromosome": r.get("chromosome"), "band": r.get("maplocation"), "summary": (r.get("summary") or "").strip() or None,
            "match": match, "hits": len(recs)}
