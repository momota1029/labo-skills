# -*- coding: utf-8 -*-
"""Adapter: causal relations between proteins from SIGNOR (SIGnaling Network Open Resource, signor.uniroma2.it).

SIGNOR curates, from the literature, causal relations: entity A (a protein, a complex, a chemical) raises or lowers the activity or
quantity of entity B or of a phenotype (proliferation, differentiation, apoptosis, ...), with the mechanism (phosphorylation, binding,
ubiquitination, transcriptional regulation, ...), the residue, the species and the PubMed ID of the paper it was curated from.
The latest release is one tab-separated file (about 20 MB, all species); it is fetched once into the project's cache and read
from there. The data licence is the one the site gives in its dataset description (Attribution-ShareAlike 4.0 International); the
source card says what could and could not be confirmed. A relation is a record of kind `relation` (database, `provenance: cited`,
`origin.ref` the PMIDs): it says what the database holds and which papers it rests on, not that this survey checked them.

    python3 <skill>/scripts/lit.py --root <project> relations-fetch [--taxid 9606] [--genes SYMBOL ...]
"""
import csv
import io
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

BASE = "https://signor.uniroma2.it"
EFFECT_TYPE = [                       # (substring of EFFECT, edge type of the diagrams)
    ("form complex", "binds"), ("up-regulates", "activates"), ("down-regulates", "inhibits"),
]
MECH_TYPE = {"phosphorylation": "phosphorylates", "dephosphorylation": "dephosphorylates", "ubiquitination": "ubiquitinates",
             "polyubiquitination": "ubiquitinates", "cleavage": "cleaves"}


def release_url(F):
    """The newest `releases/<Mon><Year>_release.txt` the downloads page names."""
    page = F.get(f"{BASE}/downloads.php")
    found = sorted(set(re.findall(r'/releases/((?:Jan|Apr|Jul|Oct)(\d{4})_release\.txt)', page)), key=lambda x: (x[1], ["Jan", "Apr", "Jul", "Oct"].index(x[0][:3])))
    if not found:
        raise LookupError("no release file named on the SIGNOR downloads page")
    return f"{BASE}/releases/{found[-1][0]}", found[-1][0]


def rows(F):
    """(release name, [row dicts]) of the newest release, from the cache when it is there."""
    url, name = release_url(F)
    text = F.get(url)
    return name, list(csv.DictReader(io.StringIO(text), delimiter="\t"))


def edge_type(row):
    mech = (row.get("MECHANISM") or "").strip()
    eff = (row.get("EFFECT") or "").strip()
    if mech in MECH_TYPE and eff.startswith(("up-regulates", "down-regulates")):
        return MECH_TYPE[mech] if eff.startswith("up") else "inhibits"
    for sub, t in EFFECT_TYPE:
        if eff.startswith(sub):
            return t
    return None


def select(all_rows, genes, taxids=("9606",), phenotypes=True):
    """Relations between proteins/families of `genes` (and from them to phenotypes), for the species given."""
    gs = {g.upper() for g in genes}
    out = []
    for r in all_rows:
        if r.get("TAX_ID") not in taxids and r.get("TAX_ID") not in ("-1", ""):
            continue
        a = (r.get("ENTITYA") or "").upper()
        b = (r.get("ENTITYB") or "").upper()
        if r.get("TYPEA") != "protein" or a not in gs:
            continue
        if r.get("TYPEB") == "protein" and b in gs or (phenotypes and r.get("TYPEB") == "phenotype"):
            t = edge_type(r)
            if t:
                out.append(r)
    return out
