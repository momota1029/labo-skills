# -*- coding: utf-8 -*-
"""What a statement says against what its records show, checked by the machine before any reviewer
reads it. The errors an independent review found most often are of a few kinds that need no reading
of the paper: a sentence in the point or the note that no cited record carries, a record the text names
but the claim does not cite, a stronger word than the records allow, a result of the opposite direction
under the same key that the claim does not list, two records that are one work counted twice, and a
project-declared non-target system left unnamed. Each is a warning with the words that caused
it, and for a missing fact the records in the pool that do carry it. Nothing here reads a source."""
import re
from collections import defaultdict

SECTIONS = ("文", "Statement", "要点", "Point", "注", "Note")

# A name a reader would look up: letters with a digit or a capital inside (AB1234, KIN1/2, Gene1, X0126).
NAME = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[-/][A-Za-z0-9]+)*")
QTY = re.compile(r"(\d+(?:\.\d+)?)\s*(µM|μM|uM|nM|mM|pM|µg/ml|μg/ml|ug/ml|ng/ml|mg/kg|mg/ml|%|kPa)")
GENERIC = {"dna", "rna", "mrna", "sirna", "shrna", "mirna", "pcr", "rt-pcr", "qpcr", "ko", "wt", "cko", "kd", "oe",
           "dko", "atp", "gdp", "gtp", "ph", "dmso", "pbs", "fbs", "igg", "kda", "sd", "sem", "no", "ns", "or",
           "and", "the", "of", "in", "vs", "ci", "mm", "um", "nm", "pi", "id", "cdna", "chip", "qrt-pcr", "m6a", "cds", "lncrna", "creer", "creert2", "crispr"}

COMMON = 25   # a name carried by more records than this is a term of the field, not a finding of a paper

# Words that say more than "went down / went up": need a loss-and-rescue pair or a record deeper than an abstract.
STRONG = ("必要", "必須", "を介して", "によって決まる", "依存", "直接", "止め", "阻止", "証明", "示している", "原因",
          "決定する", "唯一", "のみ", "だけが", "に限", "独立")


def norm(s):
    return re.sub(r"[\s_\-–−·]+", "", str(s).lower().replace("µ", "u").replace("μ", "u"))


def names_in(text):
    out = set()
    for m in NAME.finditer(text):
        t = m.group(0)
        if len(t) < 3 or not (re.search(r"[0-9]", t) or re.search(r"[A-Z]", t[1:]) or t.isupper()):
            continue
        n = norm(t)
        if n not in GENERIC and n.strip("0123456789") not in GENERIC:
            out.add(n)
    return out


def quantities_in(text):
    return {(m.group(1), norm(m.group(2))) for m in QTY.finditer(text)}


def without_ids(P, text):
    """The text with the ids of records taken out: a record named by id is for TEXT-RECORD, not a finding."""
    return re.sub(r"\[\[[^\]]*\]\]|[A-Za-z0-9][A-Za-z0-9_.-]{5,}",
                  lambda m: " " if m.group(0).strip("[]") in P.records or m.group(0).strip("[]") in P.claims else m.group(0), text)


def body_of(P, cid):
    """The sentences a reader takes as the claim's words, by section."""
    c = P.claims[cid]
    return {k: str(v) for k, v in c.secs.items() if k in SECTIONS}


def record_blob(P, rid):
    import yaml
    r = P.records.get(rid)
    return norm(yaml.safe_dump(r, allow_unicode=True)) if r else ""


class Pool:
    """Indexes built once over the records, for the pool-wide lookups."""

    def __init__(self, P):
        self.P = P
        self.blob = {rid: record_blob(P, rid) for rid in P.records}
        self.by_key = defaultdict(list)
        for rid, r in P.records.items():
            try:
                self.by_key[P.key_of(r)].append(rid)
            except Exception:   # noqa: BLE001  a record without a key is not compared
                pass
        self.title = defaultdict(list)
        for sid, s in P.sources.items():
            t = norm(re.sub(r"[^\w\s]", "", str(s.get("title") or "")))
            if len(t) > 20:
                self.title[t].append(sid)

    def carrying(self, token, limit=3):
        """Records of the pool whose text carries `token` (normalised)."""
        hit = [rid for rid, b in self.blob.items() if token in b]
        return hit[:limit], len(hit)


def check_grounding(P, E):
    pool = Pool(P)
    context_role = P.schema["context"]
    non_target = {
        norm(name) for name in (P.cfg.get("grounding") or {}).get("non_target_systems", [])
    }
    for cid, c in P.claims.items():
        if c.kind != "claim":
            continue
        sup, ag, nu = list(c.get("supports", [])), list(c.get("against", [])), list(c.get("null", []))
        cited = set(sup) | set(ag) | set(nu) | set(c.get("context", []) or [])
        body = body_of(P, cid)
        text = "\n".join(body.values())

        # 1. a record the text names that the claim does not cite
        named = sorted({t for t in re.findall(r"[A-Za-z0-9][A-Za-z0-9_.-]{2,}", text) if t in P.records} - cited)
        if named:
            E.append(("WARN", "TEXT-RECORD", cid, f"the text names {', '.join(named[:4])}, which the claim does not cite"))

        # 2. a name or an amount in the text that no cited record carries
        have = "".join(pool.blob.get(r, "") for r in cited)
        have += norm(str(c.get("scope") or ""))
        for sec, t in body.items():
            t = without_ids(P, t)
            gone = sorted(n for n in names_in(t) if n not in have)
            # an amount is carried when its number and its unit are both in the records (0.04 with %, 10 with uM)
            qty = sorted(n + u for n, u in quantities_in(t) if not (norm(n) in have and u in have))
            if gone or qty:
                shown = [q + " (an amount no cited record gives)" for q in qty[:3]]
                for g in gone[:6]:
                    rids, n = pool.carrying(g)
                    if n > COMMON:      # a term the whole pool uses (a term of the field) is not a result of its own
                        continue
                    shown.append(g + (f" (in {', '.join(rids)}{' …' if n > len(rids) else ''})" if rids else " (in no record)"))
                if shown:
                    E.append(("WARN", "UNGROUNDED", f"{cid}", f"## {sec}: not in the cited records: " + "; ".join(shown)))

        # 3. a stronger word than the records allow
        strong = [w for w in STRONG if w in body.get("文", "") + body.get("要点", "")]
        if strong and sup:
            depth = [P.depth((P.records.get(r) or {}).get("src")) for r in sup if r in P.records]
            if depth and all(d in ("bib", "abstract", "skim") for d in depth):
                E.append(("WARN", "STRONG-SHALLOW", cid, f"{'、'.join(strong[:3])}: every supporting record is read only as an abstract"))
            elif len(sup) == 1 and any(w in strong for w in ("必要", "必須", "を介して", "直接", "証明", "唯一")):
                E.append(("WARN", "STRONG-SINGLE", cid, f"{'、'.join(strong[:3])} on a single record"))

        # 4. the opposite direction under the same key, not listed
        seen = defaultdict(set)
        for r in sup:
            rec = P.records.get(r) or {}
            if rec.get("direction") in ("up", "down"):
                try:
                    seen[P.key_of(rec)].add(rec["direction"])
                except Exception:   # noqa: BLE001
                    pass
        flip = {"up": "down", "down": "up"}
        miss = []
        for k, ds in seen.items():
            for rid in pool.by_key.get(k, []):
                if rid in cited:
                    continue
                if (P.records[rid].get("direction") in flip) and flip[P.records[rid]["direction"]] in ds and P.records[rid]["direction"] not in ds:
                    miss.append(rid)
        if miss:
            E.append(("WARN", "AGAINST-MISSING", cid, f"opposite direction under the same key, not listed: {', '.join(sorted(miss)[:4])}"))

        # 5. one work counted twice
        srcs = defaultdict(set)
        for r in sup:
            s = (P.records.get(r) or {}).get("src")
            if s:
                srcs[s].add(r)
        for t, ids in pool.title.items():
            both = [s for s in ids if s in srcs]
            if len(both) > 1:
                E.append(("WARN", "SAME-WORK", cid, f"{', '.join(both)} are one work (the same title) counted as separate support"))

        # 6. a non-target system the sentence does not name
        said = norm(" ".join(body.get(section, "") for section in ("文", "Statement", "要点", "Point")))
        for r in sup:
            sysname = str(((P.records.get(r) or {}).get("about") or {}).get(context_role) or "")
            if norm(sysname) in non_target and norm(sysname) not in said:
                E.append(("WARN", "SYSTEM-UNNAMED", cid, f"{r}: system {sysname!r} is not the target system and the sentence does not name it"))
                break
