# -*- coding: utf-8 -*-
"""Which pathways each gene of the project belongs to, from several open sources at once — wide first, deeper later.

  reactome      Reactome, every level of the pathway hierarchy (NCBI2Reactome_All_Levels.txt; CC0), in the project's species
  wikipathways  WikiPathways GMT of the species (CC0)
  go-bp         Gene Ontology biological process, the direct annotations of the species' GAF (CC BY 4.0); term names from go-basic.obo
  signor        SIGNOR pathways (getPathwayData relations; CC BY-SA 4.0): a gene is in a pathway when a relation of it names the gene

Each source's file is fetched once into the project's cache. The memberships are written as records of kind `pathway-sets`
(`pool/records/pathway-sets-<source>.yaml`): one record a gene and a source, the pathways as `{id, name}`. They say what the source
holds; nothing is inferred. Genes are matched through the gene layer (`pool/genes.yaml`): the species' Entrez ID or symbol.

    lit.py pathway-sets [--source reactome wikipathways go-bp signor]
"""
import csv
import gzip
import io
import re

import yaml

import lit

SPECIES = {"Mus musculus": {"reactome": "Mus musculus", "wp": "Mus_musculus", "gaf": "mgi"},
           "Homo sapiens": {"reactome": "Homo sapiens", "wp": "Homo_sapiens", "gaf": "goa_human"}}
CARD = {"reactome": "src-reactome-sets", "wikipathways": "src-wikipathways", "go-bp": "src-gene-ontology", "signor": "src-signor-pathways"}
# each source card's `release` must say the release the records name (`lit.py check`: STALE-SOURCE)
SOURCES = tuple(CARD)


def _genes(P):
    """[(key as the project writes it, species symbol, entrez)] from the gene layer."""
    import genes as G
    out = []
    for k, v in G.load(P).items():
        m = v.get("mouse") or {}
        out.append((k, m.get("symbol") or k, str(m.get("entrez") or "")))
    return out


def reactome(F, sp, genes):
    text = F.get("https://reactome.org/download/current/NCBI2Reactome_All_Levels.txt")
    want = {e: k for k, _s, e in genes if e}
    out = {}
    for line in text.splitlines():
        c = line.split("\t")
        if len(c) >= 6 and c[5] == SPECIES[sp]["reactome"] and c[0] in want:
            out.setdefault(want[c[0]], {})[c[1]] = c[3]
    return out, "Reactome current (NCBI2Reactome_All_Levels.txt)"


def wikipathways(F, sp, genes):
    idx = F.get("https://data.wikipathways.org/current/gmt/")
    names = sorted(set(re.findall(r"wikipathways-\d+-gmt-" + SPECIES[sp]["wp"] + r"\.gmt", idx)))
    if not names:
        raise LookupError("no WikiPathways GMT for " + sp)
    text = F.get("https://data.wikipathways.org/current/gmt/" + names[-1])
    want = {e: k for k, _s, e in genes if e}
    out = {}
    for line in text.splitlines():
        c = line.split("\t")
        if len(c) < 3:
            continue
        head = c[0].split("%")
        pid, name = (head[2] if len(head) > 2 else c[0]), head[0]
        for e in c[2:]:
            if e in want:
                out.setdefault(want[e], {})[pid] = name
    return out, names[-1]


def go_bp(F, sp, genes):
    gaf = gzip.decompress(F.get(f"https://current.geneontology.org/annotations/{SPECIES[sp]['gaf']}.gaf.gz", binary=True)).decode("utf-8", "replace")
    want = {s.upper(): k for k, s, _e in genes}
    terms = {}
    for line in gaf.splitlines():
        if line.startswith("!"):
            continue
        c = line.split("\t")
        if len(c) > 8 and c[8] == "P" and "NOT" not in c[3] and c[2].upper() in want:
            terms.setdefault(want[c[2].upper()], set()).add(c[4])
    obo = F.get("https://current.geneontology.org/ontology/go-basic.obo")
    name = dict(re.findall(r"\[Term\]\nid: (GO:\d+)\nname: ([^\n]+)", obo))
    out = {g: {t: name.get(t, t) for t in ts} for g, ts in terms.items()}
    rel = re.search(r"data-version: (\S+)", obo)
    return out, "GO " + (rel.group(1) if rel else "current")


def signor(F, sp, genes):
    text = F.get("https://signor.uniroma2.it/getPathwayData.php?relations")
    want = {k.upper(): k for k, _s, _e in genes}
    out = {}
    for r in csv.DictReader(io.StringIO(text), delimiter="\t"):
        for ent in (r.get("entitya"), r.get("entityb")):
            k = want.get((ent or "").upper())
            if k and r.get("pathway_id"):
                out.setdefault(k, {})[r["pathway_id"]] = r.get("pathway_name") or r["pathway_id"]
    return out, "SIGNOR pathways (getPathwayData relations)"


FETCH = {"reactome": reactome, "wikipathways": wikipathways, "go-bp": go_bp, "signor": signor}


def fetch(P, sources=SOURCES, offline=False):
    from adapters.http import Fetcher
    F = Fetcher(P.path("cache", "cache"), offline=offline, delay=0.4)
    sp = (P.cfg.get("genes") or {}).get("organism") or "Mus musculus"
    genes = _genes(P)
    done = {}
    for src in sources:
        sets, release = FETCH[src](F, sp, genes)
        recs = [{"id": f"pws-{src}-{g.lower()}", "kind": "pathway-sets", "src": CARD[src], "src_release": release,
                 "loc": f"{release}: {g}", "extraction": "database", "provenance": "database",
                 "about": {P.schema.get("key_role", "target"): g}, "source": src,
                 "value": [{"id": k, "name": v} for k, v in sorted(m.items())]} for g, m in sorted(sets.items())]
        (P.root / f"pool/records/pathway-sets-{src}.yaml").write_text(
            f"# Pathway memberships of the project's genes from {src} ({release}). Made by `lit.py pathway-sets`.\n"
            + yaml.safe_dump(recs, allow_unicode=True, sort_keys=False, width=140), encoding="utf-8")
        done[src] = (len(recs), sum(len(r["value"]) for r in recs), release)
        if src == "reactome":                          # the hierarchy too: where a kind and a region sit (map_ground)
            try:
                import map_ground
                map_ground.tree(P, offline=offline)
            except Exception:                          # noqa: BLE001  the memberships stand without it
                pass
    return done


def memberships(P, source):
    """{gene: {pathway id: name}} of one source, from the records."""
    out = {}
    for r in P.records.values():
        if r.get("kind") == "pathway-sets" and r.get("source") == source:
            g = (r.get("about") or {}).get(P.schema.get("key_role", "target"))
            out[g] = {x["id"]: x["name"] for x in r.get("value") or []}
    return out


# ------------------------------------------------------------------ the whole membership of chosen pathways (for what to watch)
def _entrez_symbols(F, ids):
    """{entrez: symbol} through NCBI Gene esummary, 200 IDs a request."""
    from adapters import pubmed as PM
    from adapters.http import q
    out = {}
    ids = sorted(set(ids))
    for i in range(0, len(ids), 200):
        d = F.json(f"{PM.EUTILS}/esummary.fcgi?{q({'db': 'gene', 'id': ','.join(ids[i:i + 200]), 'retmode': 'json', 'tool': PM.TOOL})}")
        for k, v in (d.get("result") or {}).items():
            if k != "uids" and isinstance(v, dict) and v.get("name"):
                out[k] = v["name"]
    return out


def members(P, keys, offline=False):
    """{"<source>:<pathway id>": [symbols]} — every gene of each chosen pathway, from the cached source files (Entrez IDs are named
    through NCBI Gene). Written to pool/pathway-members.yaml by `lit.py pathway-sets --members`."""
    from adapters.http import Fetcher
    F = Fetcher(P.path("cache", "cache"), offline=offline, delay=0.4)
    sp = (P.cfg.get("genes") or {}).get("organism") or "Mus musculus"
    want = {}
    for k in keys:
        src, _, pid = k.partition(":")
        want.setdefault(src, set()).add(pid)
    out, entrez = {}, {}
    if "reactome" in want:
        for line in F.get("https://reactome.org/download/current/NCBI2Reactome_All_Levels.txt").splitlines():
            c = line.split("\t")
            if len(c) >= 6 and c[5] == SPECIES[sp]["reactome"] and c[1] in want["reactome"]:
                entrez.setdefault("reactome:" + c[1], set()).add(c[0])
    if "wikipathways" in want:
        idx = F.get("https://data.wikipathways.org/current/gmt/")
        name = sorted(set(re.findall(r"wikipathways-\d+-gmt-" + SPECIES[sp]["wp"] + r"\.gmt", idx)))[-1]
        for line in F.get("https://data.wikipathways.org/current/gmt/" + name).splitlines():
            c = line.split("\t")
            head = c[0].split("%")
            if len(head) > 2 and head[2] in want["wikipathways"]:
                entrez.setdefault("wikipathways:" + head[2], set()).update(c[2:])
    if entrez:
        sym = _entrez_symbols(F, set().union(*entrez.values()))
        for k, ids in entrez.items():
            out[k] = sorted({sym[i] for i in ids if i in sym})
    if "go-bp" in want:
        gaf = gzip.decompress(F.get(f"https://current.geneontology.org/annotations/{SPECIES[sp]['gaf']}.gaf.gz", binary=True)).decode("utf-8", "replace")
        for line in gaf.splitlines():
            c = line.split("\t")
            if len(c) > 8 and c[8] == "P" and "NOT" not in c[3] and c[4] in want["go-bp"]:
                out.setdefault("go-bp:" + c[4], set()).add(c[2])
        out.update({k: sorted(v) for k, v in out.items() if k.startswith("go-bp:")})
    if "signor" in want:
        for r in csv.DictReader(io.StringIO(F.get("https://signor.uniroma2.it/getPathwayData.php?relations")), delimiter="\t"):
            if r.get("pathway_id") in want["signor"]:
                for ent, typ in ((r.get("entitya"), r.get("typea")), (r.get("entityb"), r.get("typeb"))):
                    if typ == "protein" and ent:
                        out.setdefault("signor:" + r["pathway_id"], set()).add(ent)
        out.update({k: sorted(v) for k, v in out.items() if k.startswith("signor:")})
    (P.root / "pool/pathway-members.yaml").write_text(
        "# Every gene of the pathways shown on the clusters page, from the cached source files. Made by `lit.py pathway-sets --members`.\n"
        + yaml.safe_dump({k: sorted(v) for k, v in out.items()}, allow_unicode=True, sort_keys=True, width=140), encoding="utf-8")
    return out


def transcription_targets(P, offline=False):
    """{regulator: [(target, effect)]} of SIGNOR's transcriptional regulations (protein -> protein), from the cached release."""
    from adapters import signor as S
    from adapters.http import Fetcher
    F = Fetcher(P.path("cache", "cache"), offline=offline, delay=0.4)
    _rel, rows = S.rows(F)
    out = {}
    for r in rows:
        if r.get("MECHANISM") == "transcriptional regulation" and r.get("TYPEA") == "protein" and r.get("TYPEB") == "protein":
            eff = "up" if (r.get("EFFECT") or "").startswith("up") else "down" if (r.get("EFFECT") or "").startswith("down") else "?"
            out.setdefault(r["ENTITYA"].upper(), []).append((r["ENTITYB"], eff))
    return out
