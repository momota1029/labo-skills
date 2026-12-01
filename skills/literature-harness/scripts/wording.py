# -*- coding: utf-8 -*-
"""How this field writes, and whether we write like it.

A project may keep a corpus of prose by the community it writes for — openly licensed, read once,
stored outside every Git — and a **言い方の表** (`pool/wording.yaml`) derived from it: words and
frames the field uses, and the words of ours it never uses, each with the counts that say so.
`report` proposes entries by comparing our own reading text with the corpus; a person decides what
goes into the table. `check` then warns where we used a word the table tells us to avoid.

Nothing of the corpus is copied into the project: the table holds counts, one locator and our own
short reason. The corpus itself is never redistributed."""
import re
from collections import Counter
from pathlib import Path

# Content-ish words without a morphological analyser: runs of kanji, runs of katakana, ASCII words.
TOKEN = re.compile(r"[一-鿿]{2,}|[ァ-ヶー]{2,}|[A-Za-z][A-Za-z0-9/+-]{1,}")
# Frames: a verb ending reached through a particle, which is what "how it is said" mostly means.
FRAME = re.compile(r"(?:を|が|に|は|で)(?:[一-鿿ァ-ヶー]{1,8})(?:する|した|される|された|し|せる)")


def tokens(text):
    return TOKEN.findall(str(text or ""))


def frames(text):
    return FRAME.findall(str(text or ""))


def corpus_dir(P):
    led = ledger(P)
    d = led.get("dir")
    if not d:
        return None
    p = Path(d)
    return p if p.is_absolute() else (P.root / p)


def ledger(P):
    import lit
    path = (P.cfg.get("reader") or {}).get("wording", "pool/wording.yaml")
    return lit.load_yaml(P.root / path, {}) or {}


def corpus_counts(d):
    """Counted once over every file of the corpus: words, frames, and how many files there are."""
    words, frs, n, chars = Counter(), Counter(), 0, 0
    for f in sorted(Path(d).glob("*.txt")):
        t = f.read_text(encoding="utf-8")
        t = "\n".join(l for l in t.splitlines() if not l.startswith("#"))
        words.update(tokens(t)); frs.update(frames(t)); n += 1; chars += len(t)
    return words, frs, n, chars


def our_reading(P):
    """Everything we would put in front of a reader in our own voice, by id: the statements, their
    points and notes, the prose of every 言いたいこと, and the explanations of the terms."""
    import lit
    out = {}
    for cid, c in P.claims.items():
        out[cid] = "\n".join(str(v) for v in c.secs.values())
    for tid, t in P.terms.items():
        out[tid] = "\n".join(str(v) for v in t.secs.values())
    for sid, c in P.sections.items():
        sec = lit._section(sid, c.fm, True, c.secs.get("注") or "")
        txt = "\n\n".join([str(i.get("text") or "") for i in sec["read"] if i.get("text")] + [sec["note"]])
        if txt.strip():
            out[sid] = lit.shown_text(txt)
    for pid, pt in P.points.items():
        out[pid] = lit.shown_text("\n".join(str(v) for v in pt.secs.values()))
        for s in lit.point_sections(P, pt):
            if s["card"]:
                continue
            txt = "\n\n".join(str(i.get("text") or "") for i in s["read"] if i.get("text"))
            if txt.strip():
                out[f"{pid}/{s['id']}"] = lit.shown_text(txt)
    for name, rt in P.routes.items():
        for sec in rt.get("sections") or []:
            g = lit.glue_of(sec)
            if g.strip():
                out[f"{name}/{sec.get('id')}"] = lit.shown_text(g)
    return out


def ours_counts(P):
    words, frs, where = Counter(), Counter(), {}
    for i, t in our_reading(P).items():
        for w in tokens(t):
            words[w] += 1
            where.setdefault(w, i)
        frs.update(frames(t))
    return words, frs, where


def report(P, limit=40, min_ours=2):
    """Two lists: words we lean on that the corpus never uses, and the field's frames we never use."""
    d = corpus_dir(P)
    if d is None or not d.exists():
        return None
    cw, cf, n, chars = corpus_counts(d)
    ow, of, where = ours_counts(P)
    led = ledger(P)
    done = {str(r.get("word")) for r in (led.get("avoid") or []) if isinstance(r, dict)}
    unknown = [(w, c, where[w]) for w, c in ow.most_common()
               if c >= min_ours and cw[w] == 0 and w not in done and len(w) >= 2]
    theirs = [(f, c) for f, c in cf.most_common(limit * 3) if of[f] == 0][:limit]
    return {"files": n, "chars": chars, "words": len(cw), "unknown": unknown[:limit], "theirs": theirs,
            "corpus": cw, "ours": ow}


def check_wording(P, E):
    """The table says a word of ours is not how the field writes: say so, with what to use instead."""
    led = ledger(P)
    if not led:
        return
    for src in led.get("corpus") or []:
        miss = [k for k in ("title", "url", "license", "terms_url", "checked") if not src.get(k)]
        if miss:
            E.append(("ERR", "WORDING-CORPUS", str(src.get("id") or "?"),
                      "資料の " + "・".join(miss) + " がない"))
    rows = [r for r in (led.get("avoid") or []) if isinstance(r, dict) and r.get("word")]
    if not rows:
        return
    texts = our_reading(P)
    for r in rows:
        w, to = str(r["word"]), r.get("instead")
        for i, t in texts.items():
            if w in t:
                E.append(("WARN", "WORDING", i,
                          f"「{w}」は分野の言い方ではない" + (f"（「{to}」）" if to else "")
                          + (f"：{r['why']}" if r.get("why") else "")))
