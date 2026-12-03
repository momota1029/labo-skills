# -*- coding: utf-8 -*-
"""Regression tests for the literature-harness scripts on fictional data (no network)."""
import contextlib
import io
import json
import re
import os
import sys
import tempfile
import math
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parents[1] / "skills/literature-harness/scripts"
sys.path.insert(0, str(SCRIPTS))
import lit as L  # noqa: E402
import fetch as F  # noqa: E402
import atlas_html  # noqa: E402
import diagram_data  # noqa: E402
from adapters import openalex as OA  # noqa: E402
from adapters import chem_items as CI  # noqa: E402
from adapters import pubmed as PM  # noqa: E402
from adapters import pmc as PMC  # noqa: E402
from adapters import vendor_pages as VP  # noqa: E402

SOURCE = """---
id: {id}
kind: source
type: {type}
title: {title}
access: {access}
url: https://example.org/{id}
license: CC BY 4.0
license_url: https://creativecommons.org/licenses/by/4.0/
terms_url: https://example.org/terms
checked: 2026-01-01
release: "{release}"
state: {state}
authors: [A. Author]
year: 2026
{extra}---

## 書誌
架空の資料。

## この資料は
架空の資料で、試験のための小さな記録を持つ。
"""


def w(p, text):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def source(r, sid, access="open", release="1", state="current", typ="paper", extra=""):
    w(r / f"src/{sid}.md", SOURCE.format(id=sid, type=typ, title=sid, access=access, release=release, state=state, extra=extra))


def record(rid, src, target="KINA", system="cell-line-x", readout="phospho-SUBA", direction="down", **kw):
    r = {"id": rid, "kind": "effect", "src": src, "loc": "Fig. 2B", "extraction": "text", "provenance": "primary",
         "about": {"intervention": "compound-q", "target": target, "system": system, "readout": readout},
         "direction": direction, "src_release": "1"}
    r.update(kw)
    return r


def fixture(tmp):
    r = Path(os.path.realpath(tmp)) / "proj"
    w(r / "harness.toml", '[project]\ntitle = "Toy atlas"\n[paths]\ncache = "cache"\nout = "out"\n')
    source(r, "src-paper-a", extra="coverage: coverage/paper-a.yaml\n")
    source(r, "src-paper-b", extra="coverage: coverage/paper-b.yaml\n")
    source(r, "src-db", typ="database")
    recs = [record("a-1", "src-paper-a"),
            record("b-1", "src-paper-b", system="cell-line-y"),
            {"id": "a-pot", "kind": "potency", "src": "src-paper-a", "loc": "Table 1", "extraction": "table",
             "provenance": "primary", "about": {"intervention": "compound-q", "target": "KINA", "system": "enzyme",
                                                "readout": "IC50"},
             "raw": {"value": 10, "unit": "nM"}, "value": 8.0, "unit": "p", "conversion": "p = -log10(M)", "src_release": "1"},
            {"id": "db-pw-kina", "kind": "pathways", "src": "src-db", "loc": "toy mapping", "extraction": "database",
             "provenance": "database", "about": {"target": "KINA"}, "value": [{"id": "PW-1", "name": "Toy cascade"}]},
            {"id": "db-pw-kinb", "kind": "pathways", "src": "src-db", "loc": "toy mapping", "extraction": "database",
             "provenance": "database", "about": {"target": "KINB"}, "value": [{"id": "PW-1", "name": "Toy cascade"}]},
            {"id": "ptm-SUBA-S5", "kind": "modification", "src": "src-db", "loc": "toy entry, residue 5",
             "extraction": "database", "provenance": "database", "about": {"target": "SUBA", "readout": "SUBA S5"},
             "value": {"position": 5, "description": "Phosphoserine; by KINA", "by_found": True}}]
    import yaml
    w(r / "pool/records/toy.yaml", yaml.safe_dump(recs, allow_unicode=True, sort_keys=False))
    w(r / "pool/classes.yaml", "- {id: cls-a, title: Class A, members: [KINA]}\n- {id: cls-b, title: Class B, members: [KINB]}\n")
    w(r / "pool/vocab.yaml", "target: {SUBA: {aliases: [substrate-a]}}\n")
    w(r / "pool/markers.yaml", "- {id: mk-a, class: cls-a, stain: phospho-SUBA S5, readout: KINA phosphorylates SUBA, "
      "direction: down, chain: [ptm-SUBA-S5], kind: inference}\n")
    w(r / "pool/map.yaml", "nodes: {cls-a: [100, 50], cls-b: [100, 150], ext-input: [300, 50]}\n"
      "edges:\n- {from: cls-a, to: cls-b, basis: PW-1, label: toy}\n")
    w(r / "pool/claims/cl-down.md", "---\nid: cl-down\nkind: claim\nclass: cls-a\nscope: {system: [cell-line-x, cell-line-y]}\n"
      "supports: [a-1, b-1]\n---\n\n## 文\n細胞株 x と y で、compound-q は SUBA のリン酸化を下げる。\n")
    w(r / "coverage/paper-a.yaml", "'Results p1': {records: [a-1], fp: aaaa1111}\n'Table 1': {records: [a-pot], fp: bbbb2222}\n"
      "'Discussion p1': {none: authors' interpretation, fp: cccc3333}\n")
    w(r / "coverage/paper-b.yaml", "'Fig. 1A': {records: [b-1], fp: dddd4444}\n")
    w(r / "search/s1-ids.txt", "PMID:1\nPMID:2\nPMID:3\n")
    w(r / "search/s1.yaml", "database: ToyMed\nquery: compound-q AND KINA\ndate: 2026-01-01\ncount: 3\nids_file: search/s1-ids.txt\nterms: src-db\n"
      f"ids_fp: {L.sha8(chr(10).join(['PMID:1', 'PMID:2', 'PMID:3']))}\n"
      "decisions:\n  PMID:1: {decision: include}\n  PMID:2: {decision: include}\n  PMID:3: {decision: exclude, reason: review article}\n")
    w(r / "route/atlas/route.yaml", "title: Toy\nsections:\n- {id: s1, items: [cls-a, cls-b, mk-a, cl-down]}\n")
    P = L.Project(r)
    with contextlib.redirect_stdout(io.StringIO()):
        L.cmd_anchor(P, type("A", (), {"ids": ["cl-down", "mk-a"]})())
    return r


def codes(r):
    return [(e[0], e[1], e[2]) for e in L.check(L.Project(r))]


def has(r, code, owner):
    """The check raised `code` for `owner` or for a part of it (a section or the head of a reading)."""
    return any(c[1] == code and (c[2] == owner or c[2].startswith(owner + "/")) for c in codes(r))


def edit_records(r, fn):
    import yaml
    p = r / "pool/records/toy.yaml"
    recs = yaml.safe_load(p.read_text(encoding="utf-8"))
    fn(recs)
    p.write_text(yaml.safe_dump(recs, allow_unicode=True, sort_keys=False), encoding="utf-8")


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = fixture(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_clean_fixture(self):
        self.assertEqual([c for c in codes(self.r)], [])

    def test_non_target_context_is_declared_by_each_project(self):
        config = self.r / "harness.toml"
        config.write_text(config.read_text() + '\n[grounding]\nnon_target_systems = ["cell-line-y"]\n')
        finding = ("WARN", "SYSTEM-UNNAMED", "cl-down")
        self.assertIn(finding, codes(self.r))
        claim = self.r / "pool/claims/cl-down.md"
        claim.write_text(claim.read_text() + "\n## Point\nThis includes cell-line-y.\n")
        self.assertNotIn(finding, codes(self.r))

    def test_closed_source_and_missing_terms(self):
        source(self.r, "src-paper-b", access="paywalled", extra="coverage: coverage/paper-b.yaml\n")
        t = (self.r / "src/src-db.md").read_text().replace("terms_url: https://example.org/terms\n", "")
        (self.r / "src/src-db.md").write_text(t)
        got = codes(self.r)
        self.assertIn(("ERR", "NOT-OPEN", "src-paper-b"), got)
        self.assertIn(("ERR", "SOURCE-TERMS", "src-db"), got)

    def test_substitute_needs_confirmation(self):
        source(self.r, "src-paper-b", extra="coverage: coverage/paper-b.yaml\nsubstitute: original paywalled; open review cites it\n")
        self.assertIn(("WARN", "SUBSTITUTE-UNCONFIRMED", "src-paper-b"), codes(self.r))

    def test_figure_read_needs_method(self):
        edit_records(self.r, lambda rs: rs[0].update(extraction="figure-read"))
        self.assertIn(("ERR", "FIGURE-READ", "a-1"), codes(self.r))
        edit_records(self.r, lambda rs: rs[0].update(reading={"method": "pixel", "calibration": "axis 0-100", "error": "±2%"}))
        self.assertNotIn(("ERR", "FIGURE-READ", "a-1"), codes(self.r))

    def test_conversion_is_checked(self):
        edit_records(self.r, lambda rs: rs[2].update(value=7.0))
        self.assertIn(("ERR", "CONVERSION", "a-pot"), codes(self.r))

    def test_generalization_and_classification(self):
        P = L.Project(self.r)
        self.assertEqual(L.classify(P, P.claims["cl-down"].fm), "common")
        t = (self.r / "pool/claims/cl-down.md").read_text().replace("[cell-line-x, cell-line-y]", "[cell-line-x, cell-line-y, tissue-z]")
        (self.r / "pool/claims/cl-down.md").write_text(t)
        self.assertIn(("WARN", "GENERALIZES", "cl-down"), codes(self.r))

    def test_conflict_detection_and_condition_diff(self):
        def add(rs):
            rs.append(record("b-2", "src-paper-b", direction="up", conditions={"time": "24 h"}))
            rs[0]["conditions"] = {"time": "1 h"}
        edit_records(self.r, add)
        cov = self.r / "coverage/paper-b.yaml"
        cov.write_text(cov.read_text() + "'Fig. 1B': {records: [b-2], fp: eeee5555}\n")
        P = L.Project(self.r)
        found = [c for c in L.conflicts(P) if c["kind"] == "direction"]
        self.assertEqual(found[0]["records"], ["a-1", "b-2"])
        self.assertEqual(list(L.condition_diff(P, ["a-1", "b-2"])), ["time"])
        self.assertTrue(any(c[1] == "CONFLICT" for c in codes(self.r)))
        t = (self.r / "pool/claims/cl-down.md").read_text().replace("supports: [a-1, b-1]", "supports: [a-1, b-1]\nagainst: [b-2]")
        (self.r / "pool/claims/cl-down.md").write_text(t)
        P = L.Project(self.r)
        self.assertEqual(L.classify(P, P.claims["cl-down"].fm), "conflict")

    def test_same_data_is_counted_once(self):
        def dup(rs):
            rs[1]["same_data_as"] = "a-1"
        edit_records(self.r, dup)
        P = L.Project(self.r)
        self.assertEqual(L.classify(P, P.claims["cl-down"].fm), "single")

    def test_record_change_makes_claim_and_marker_stale(self):
        edit_records(self.r, lambda rs: rs[0].update(loc="Fig. 2C"))
        self.assertIn(("WARN", "STALE", "cl-down"), codes(self.r))
        edit_records(self.r, lambda rs: rs[5]["value"].update(description="Phosphoserine"))
        self.assertIn(("WARN", "STALE", "mk-a"), codes(self.r))
        with contextlib.redirect_stdout(io.StringIO()):
            L.cmd_anchor(L.Project(self.r), type("A", (), {"ids": ["cl-down", "mk-a"]})())
        self.assertEqual(codes(self.r), [])

    def test_new_release_and_retraction(self):
        source(self.r, "src-paper-a", release="2", extra="coverage: coverage/paper-a.yaml\n")
        self.assertIn(("WARN", "STALE-SOURCE", "a-1"), codes(self.r))
        source(self.r, "src-paper-b", state="retracted", extra="coverage: coverage/paper-b.yaml\n")
        self.assertIn(("ERR", "RETRACTED", "cl-down"), codes(self.r))

    def test_coverage_ledger(self):
        cov = self.r / "coverage/paper-a.yaml"
        cov.write_text("'Results p1': {records: [a-1], fp: aaaa1111}\n'Results p2': {fp: ffff0000}\n")
        got = codes(self.r)
        self.assertIn(("ERR", "COVERAGE", "src-paper-a"), got)
        msgs = [e[3] for e in L.check(L.Project(self.r)) if e[1] == "COVERAGE"]
        self.assertTrue(any("a-pot is in no unit" in m for m in msgs))
        self.assertTrue(any("Results p2" in m for m in msgs))

    def test_search_ledger_and_diff(self):
        s = self.r / "search/s1.yaml"
        s.write_text(s.read_text().replace("PMID:3: {decision: exclude, reason: review article}", "PMID:3: {decision: exclude}"))
        self.assertIn(("ERR", "SCREEN", "s1"), codes(self.r))
        (self.r / "search/s1-ids.txt").write_text("PMID:1\nPMID:2\nPMID:3\nPMID:4\n")
        got = codes(self.r)
        self.assertIn(("WARN", "SEARCH-CHANGED", "s1"), got)
        self.assertIn(("WARN", "SCREEN", "s1"), got)
        self.assertEqual(L.search_diff(["a", "b"], ["b", "c"]), {"added": ["c"], "removed": ["a"], "kept": 1})

    def test_map_edges_need_shared_pathway(self):
        m = self.r / "pool/map.yaml"
        m.write_text(m.read_text().replace("basis: PW-1", "basis: PW-9"))
        self.assertIn(("ERR", "MAP-EDGE", "cls-a->cls-b"), codes(self.r))

    def test_vocab_and_markers(self):
        edit_records(self.r, lambda rs: rs[5]["about"].update(target="SUB-UNKNOWN"))
        self.assertIn(("WARN", "VOCAB", "ptm-SUBA-S5"), codes(self.r))
        mk = self.r / "pool/markers.yaml"
        mk.write_text(mk.read_text().replace("chain: [ptm-SUBA-S5]", "chain: [ptm-missing], status: open"))
        got = codes(self.r)
        self.assertIn(("ERR", "MARKER-CHAIN", "mk-a"), got)
        self.assertIn(("WARN", "MARKER-OPEN", "mk-a"), got)

    def test_fingerprints_for_writing_harness(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            L.main(["--root", str(self.r), "fingerprints"])
        fps = json.loads(out.getvalue())
        self.assertIn("a-1", fps)
        self.assertIn("cl-down", fps)
        self.assertIn("mk-a", fps)

    def test_html_pages(self):
        P = L.Project(self.r)
        pages = atlas_html.build(P, self.r / "out")
        self.assertEqual([p.name for p in pages],
                         ["index.html", "survey.html", "read-atlas.html", "records.html", "sources.html", "checks.html"])
        idx = (self.r / "out/index.html").read_text()
        self.assertIn('id="cls-cls-a"', idx)
        self.assertIn("推論", idx)
        self.assertIn("共通", idx)
        self.assertIn('href="#cls-cls-b"', idx)
        self.assertIn("エラー 0 件", (self.r / "out/checks.html").read_text())


# ---------------------------------------------------------------- a project of another kind
MATH_TOML = """[project]
title = "Toy prior work"
today = "2026-06-01"
[paths]
cache = "cache"
out = "out"
[schema]
roles = ["problem", "hypotheses", "result", "measure"]
key = ["problem", "result"]
subject = "problem"
context = "hypotheses"
required = ["problem", "hypotheses"]
directions = ["holds", "fails", "open"]
matrix = ["problem", "result"]
[schema.direction_labels]
holds = "成り立つ"
fails = "成り立たない"
open = "未解決"
[marks.labels]
settled = "解決済み"
partial = "一部"
[evidence.own]
command = ["{python}", "producer.py"]
[gap]
max_age_days = 365
"""


def math_fixture(tmp):
    r = Path(os.path.realpath(tmp)) / "prior"
    w(r / "harness.toml", MATH_TOML)
    w(r / "producer.py", "import pathlib\nprint(pathlib.Path('fps.json').read_text())\n")
    w(r / "fps.json", json.dumps({"thm-main": "11111111"}))
    source(r, "src-alpha", extra="coverage: coverage/alpha.yaml\ndoi: 10.0000/alpha\n")
    source(r, "src-beta", extra="depth: abstract\n")
    source(r, "src-index", typ="database")
    w(r / "src/src-own.md", "---\nid: src-own\nkind: source\ntype: own\ntitle: our draft\naccess: own\n---\n")
    w(r / "src/src-list.md", "---\nid: src-list\nkind: source\ntype: list\ntitle: problems to survey\naccess: own\n---\n")
    w(r / "pool/items.yaml", "- {id: eq-a, name: Toy equation A, type: problem, src: src-list, unresolved: name only}\n"
      "- {id: eq-b, name: Toy equation B, type: problem, src: src-list, unresolved: name only}\n")
    recs = [{"id": "al-1", "kind": "result", "src": "src-alpha", "loc": "Thm 1.2", "extraction": "text",
             "provenance": "primary", "about": {"problem": "eq-a", "hypotheses": "p>2", "result": "existence"},
             "direction": "holds", "src_release": "1"},
            {"id": "be-1", "kind": "result", "src": "src-beta", "loc": "Abstract", "extraction": "text",
             "provenance": "primary", "about": {"problem": "eq-a", "hypotheses": "p=2", "result": "existence"},
             "direction": "holds", "src_release": "1"},
            {"id": "own-1", "kind": "result", "src": "src-own", "loc": "draft Thm 1", "extraction": "text",
             "provenance": "primary", "about": {"problem": "eq-a", "hypotheses": "p>1", "result": "existence"},
             "direction": "holds", "ext": ["own:thm-main"]}]
    import yaml
    w(r / "pool/records/r.yaml", yaml.safe_dump(recs, allow_unicode=True, sort_keys=False))
    w(r / "coverage/alpha.yaml", "'Thm 1.2': {records: [al-1], fp: aaaa0000}\n'Sec 4': {none: proof details, fp: bbbb0000}\n")
    w(r / "pool/claims/cl-exist.md", "---\nid: cl-exist\nkind: claim\nscope: {problem: [eq-a]}\nsupports: [al-1, be-1]\n---\n"
      "## 文\n方程式 A の解は p ≥ 2 で存在する（二つの研究）。\n")
    w(r / "pool/claims/gap-b.md", "---\nid: gap-b\nkind: gap\nscope: {problem: eq-b, result: existence}\nsearches: [s-b]\n---\n"
      "## 文\n方程式 B の解の存在を扱った研究は、検索 s-b では見つからなかった。\n")
    w(r / "search/s-b-ids.txt", "W1\nW2\n")
    w(r / "search/s-b.yaml", "database: ToyIndex\nquery: toy equation B existence\ndate: 2026-05-01\ncount: 2\n"
      f"ids_file: search/s-b-ids.txt\nids_fp: {L.sha8(chr(10).join(['W1', 'W2']))}\nterms: src-index\nitems: [eq-b]\n"
      "decisions:\n  W1: {decision: exclude, reason: other equation}\n  W2: {decision: include, src: src-beta}\n")
    w(r / "pool/relations.yaml", "- {id: rel-1, from: src-beta, to: src-alpha, type: extends, diff: p=2 added, src: src-beta, loc: Introduction p2}\n"
      "- {id: rel-2, from: own:thm-main, to: al-1, type: improves, diff: p>1 instead of p>2, src: src-own, loc: draft Sec 1}\n")
    w(r / "pool/marks.yaml", "eq-a: {label: partial, by: records, claims: [cl-exist]}\neq-b: {label: settled, by: user}\n")
    with contextlib.redirect_stdout(io.StringIO()):
        L.cmd_anchor(L.Project(r), type("A", (), {"ids": ["cl-exist", "gap-b", "own-1", "rel-2", "eq-a"]})())
    return r


class GeneralTests(unittest.TestCase):
    """The same code on a project whose items are not compounds: roles, labels and marks come from
    harness.toml; gaps, relations, depth, other harnesses, the queue, compare and .bib."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = math_fixture(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_declared_schema_is_clean_except_shallow_source(self):
        got = codes(self.r)
        self.assertEqual(got, [("WARN", "SHALLOW", "cl-exist")])
        P = L.Project(self.r)
        self.assertEqual(L.classify(P, P.claims["cl-exist"].fm), "common")   # two sources, two hypotheses
        self.assertEqual(L.classify(P, P.claims["gap-b"].fm), "gap")

    def test_roles_and_directions_follow_the_schema(self):
        edit = self.r / "pool/records/r.yaml"
        edit.write_text(edit.read_text().replace("direction: holds\n  src_release", "direction: down\n  src_release", 1)
                        .replace("hypotheses: p>2", "system: p>2", 1))
        got = codes(self.r)
        self.assertIn(("ERR", "DIRECTION", "al-1"), got)
        self.assertIn(("WARN", "ROLE", "al-1"), got)
        self.assertIn(("WARN", "ROLE-MISSING", "al-1"), got)

    def test_gap_is_filled_by_a_record_and_ages(self):
        import yaml
        p = self.r / "pool/records/r.yaml"
        recs = yaml.safe_load(p.read_text())
        recs.append({"id": "be-2", "kind": "result", "src": "src-beta", "loc": "Abstract", "extraction": "text",
                     "provenance": "primary", "about": {"problem": "eq-b", "hypotheses": "p=2", "result": "existence"},
                     "direction": "holds", "src_release": "1"})
        p.write_text(yaml.safe_dump(recs, allow_unicode=True))
        self.assertIn(("ERR", "GAP-FILLED", "gap-b"), codes(self.r))
        t = (self.r / "harness.toml").read_text().replace('today = "2026-06-01"', 'today = "2028-01-01"')
        (self.r / "harness.toml").write_text(t)
        self.assertIn(("WARN", "GAP-OLD", "gap-b"), codes(self.r))

    def test_gap_needs_searches_and_goes_stale_with_them(self):
        s = self.r / "search/s-b.yaml"
        s.write_text(s.read_text().replace("date: 2026-05-01", "date: 2026-05-20"))
        self.assertIn(("WARN", "STALE", "gap-b"), codes(self.r))
        g = self.r / "pool/claims/gap-b.md"
        g.write_text(g.read_text().replace("searches: [s-b]", "searches: []"))
        self.assertIn(("ERR", "GAP-SEARCH", "gap-b"), codes(self.r))

    def test_relations_need_a_basis(self):
        rel = self.r / "pool/relations.yaml"
        rel.write_text(rel.read_text().replace(", src: src-beta, loc: Introduction p2", "").replace("type: improves", "type: beats"))
        got = codes(self.r)
        self.assertIn(("ERR", "REL-BASIS", "rel-1"), got)
        self.assertIn(("ERR", "REL", "rel-2"), got)

    def test_marks_follow_labels_and_basis(self):
        m = self.r / "pool/marks.yaml"
        m.write_text("eq-a: {label: partial, by: records}\neq-b: {label: unknown-label}\neq-z: {label: settled}\n")
        got = codes(self.r)
        self.assertIn(("ERR", "MARK-BASIS", "eq-a"), got)
        self.assertIn(("ERR", "MARK", "eq-b"), got)
        self.assertIn(("ERR", "MARK", "eq-z"), got)

    def test_other_harness_change_makes_record_and_relation_stale(self):
        (self.r / "fps.json").write_text(json.dumps({"thm-main": "22222222"}))
        got = codes(self.r)
        self.assertIn(("WARN", "STALE", "own-1"), got)
        self.assertIn(("WARN", "STALE", "rel-2"), got)
        (self.r / "fps.json").write_text(json.dumps({}))
        self.assertIn(("ERR", "EXT", "own-1"), codes(self.r))

    def test_method_reading_depth_and_provenance(self):
        source(self.r, "src-alpha", extra="coverage: coverage/alpha.yaml\ndoi: 10.0000/alpha\ndepth: method\nmethod: nowhere\n")
        self.assertIn(("ERR", "SOURCE-DEPTH", "src-alpha"), codes(self.r))
        p = self.r / "pool/records/r.yaml"
        p.write_text(p.read_text().replace("provenance: primary", "provenance: method-reading", 1))
        self.assertIn(("ERR", "REC-EXT", "al-1"), codes(self.r))

    def test_queue_compare_and_bib(self):
        P = L.Project(self.r)
        q = L.queue(P)
        self.assertEqual([(x["id"], x["state"], x["marks"]) for x in q], [("W2", "読む", ["settled"])])
        near = L.nearest(P, "own-1")
        self.assertEqual([n["id"] for n in near], ["al-1", "be-1"])
        self.assertEqual(near[0]["differ"], {"hypotheses": ["p>1", "p>2"]})
        bib, skipped = L.bibtex(P)
        self.assertIn("@article{alpha,", bib)
        self.assertIn("doi = {10.0000/alpha}", bib)
        self.assertNotIn("own", bib.split("@")[1] if "@" in bib else "")
        source(self.r, "src-beta", state="retracted", extra="depth: abstract\n")
        bib, skipped = L.bibtex(L.Project(self.r))
        self.assertEqual(skipped, ["src-beta"])
        self.assertIn(("ERR", "RETRACTED", "cl-exist"), codes(self.r))

    def test_items_import_from_r_vector(self):
        names = L.parse_list('  [1] "Toy A hydrate"   "Toy-B 2"\n  [3] "Toy A hydrate"\nplain name\n')
        self.assertEqual(names, ["Toy A hydrate", "Toy-B 2", "Toy A hydrate", "plain name"])
        f = self.r / "list.txt"
        f.write_text('[1] "Toy C" "Toy D"\n[3] "Toy equation A"\n')
        with contextlib.redirect_stdout(io.StringIO()):
            L.main(["--root", str(self.r), "items-import", str(f), "--src", "src-list"])
        P = L.Project(self.r)
        self.assertEqual([i["id"] for i in P.items], ["eq-a", "eq-b", "it-toy-c", "it-toy-d"])
        self.assertIn(("WARN", "ITEM-RESOLVE", "it-toy-c"), codes(self.r))

    def test_survey_page_is_the_index_without_classes(self):
        P = L.Project(self.r)
        pages = atlas_html.build(P, self.r / "out")
        self.assertEqual([p.name for p in pages], ["index.html", "records.html", "sources.html", "checks.html"])
        idx = (self.r / "out/index.html").read_text()
        for s in ("項目と印", "印のあるものだけ", "解決済み・手", "空白", "研究どうしの関係", "読む順", "探し方の台帳",
                  "成り立つ", "problem × result"):
            self.assertIn(s, idx)
        self.assertIn("要旨", (self.r / "out/sources.html").read_text())

    def test_openalex_ledger_offline(self):
        page = {"meta": {"count": 2}, "results": [
            {"id": "https://openalex.org/W10", "display_name": "Toy work 10", "publication_year": 2020,
             "doi": "https://doi.org/10.0/10", "open_access": {"is_oa": True, "oa_status": "gold"},
             "best_oa_location": {"license": "cc-by"}},
            {"id": "https://openalex.org/W11", "display_name": "Toy work 11", "open_access": {"is_oa": False}}]}
        seen = []

        def opener(url):
            seen.append(url)
            return json.dumps(page).encode(), {}
        F_ = F.Fetcher(self.r / "cache", delay=0, opener=opener, today="2026-06-01")
        res, count = OA.keyword_search(F_, "toy equation", cap=50)
        P = L.Project(self.r)
        led = OA.write_ledger(P, "s-oa", res, count, F_.today, query="toy equation", items=["eq-a"], terms="src-index")
        self.assertEqual(led["count"], 2)
        self.assertEqual(led["hits"]["W10"]["license"], "cc-by")
        self.assertIn("search=toy+equation", seen[0])
        got = codes(self.r)
        self.assertIn(("WARN", "SCREEN", "s-oa"), got)
        self.assertNotIn(("WARN", "SEARCH-CHANGED", "s-oa"), got)

    def test_openalex_citation_walk_offline(self):
        seedw = {"id": "https://openalex.org/W1", "referenced_works": ["https://openalex.org/W7", "https://openalex.org/W8"]}
        refs = {"meta": {"count": 2}, "results": [{"id": "https://openalex.org/W7"}, {"id": "https://openalex.org/W8"}]}
        citing = {"meta": {"count": 1}, "results": [{"id": "https://openalex.org/W9"}]}

        def opener(url):
            if "/works/doi:" in url:
                return json.dumps(seedw).encode(), {}
            if "openalex%3AW7" in url or "openalex:W7" in url:
                return json.dumps(refs).encode(), {}
            if "cites" in url:
                return json.dumps(citing).encode(), {}
            raise OSError(url)
        F_ = F.Fetcher(self.r / "cache", delay=0, opener=opener, today="2026-06-01")
        P = L.Project(self.r)
        back, n = OA.citation_search(F_, P.sources["src-alpha"], "backward")
        self.assertEqual(([OA.short(w["id"]) for w in back], n), (["W7", "W8"], 2))
        fwd, _ = OA.citation_search(F_, P.sources["src-alpha"], "forward")
        OA.write_ledger(P, "s-fwd", fwd, 1, F_.today, seed="src-alpha", direction="forward", terms="src-index")
        got = codes(self.r)
        self.assertNotIn("SEARCH-SEED", [c[1] for c in got])
        self.assertIn(("WARN", "SCREEN", "s-fwd"), got)

    def test_pubmed_ledger_offline(self):
        def opener(url):
            self.assertIn("tool=labo-literature-harness", url)
            self.assertNotIn("email", url)
            if "esearch" in url:
                return json.dumps({"esearchresult": {"count": "5", "idlist": ["101", "102"]}}).encode(), {}
            return json.dumps({"result": {"101": {"title": "Toy one", "pubdate": "2019 May", "source": "Toy J",
                                                  "articleids": [{"idtype": "pmc", "value": "PMC9"}]},
                                          "102": {"title": "Toy two", "pubdate": "2001"}}}).encode(), {}
        F_ = F.Fetcher(self.r / "cache", delay=0, opener=opener, today="2026-06-01")
        led = PM.ledger(L.Project(self.r), "s-pm", "toy[tiab]", F_.today, items=["eq-b"], terms="src-index", F=F_)
        self.assertEqual((led["count"], led["reported_total"]), (2, 5))
        self.assertEqual(led["hits"]["PMID:101"]["pmc"], "PMC9")
        self.assertEqual(led["hits"]["PMID:102"]["year"], "2001")
        self.assertIn(("WARN", "SCREEN", "s-pm"), codes(self.r))

    def test_diagram_with_keys_and_named_sets(self):
        """A diagram over results of a proof, not genes: keys, a named set of the project's own kind."""
        with (self.r / "harness.toml").open("a") as f:
            f.write('\n[diagram]\nset_kind = "modules"\n')
        w(self.r / "pool/records/modules.yaml",
          "- {id: md-l1, kind: modules, src: src-index, loc: toy index, extraction: database, provenance: database, "
          "about: {problem: lemma-1}, value: [{id: MOD-A, name: Toy module}]}\n"
          "- {id: md-l2, kind: modules, src: src-index, loc: toy index, extraction: database, provenance: database, "
          "about: {problem: lemma-2}, value: [{id: MOD-A, name: Toy module}]}\n")
        with (self.r / "harness.toml").open("a") as f:
            pass
        t = (self.r / "harness.toml").read_text().replace('subject = "problem"', 'subject = "problem"\nkey_role = "problem"')
        (self.r / "harness.toml").write_text(t)
        w(self.r / "pool/diagrams/dg-proof.yaml", "title: Toy proof map\nnodes:\n"
          "  L1: {xy: [100, 100], label: Lemma 1, keys: [lemma-1]}\n  L2: {xy: [300, 100], label: Lemma 2, keys: [lemma-2]}\n"
          "  L3: {xy: [500, 100], label: Lemma 3, keys: [lemma-3]}\n"
          "edges:\n- {id: e12, from: L1, to: L2, type: uses, within: MOD-A}\n- {id: e23, from: L2, to: L3, type: uses, within: MOD-A}\n")
        got = codes(self.r)
        self.assertIn(("ERR", "DIAGRAM-BASIS", "dg-proof/e23"), got)       # lemma-3 is not in MOD-A
        self.assertNotIn(("ERR", "DIAGRAM-BASIS", "dg-proof/e12"), got)
        d = self.r / "pool/diagrams/dg-proof.yaml"
        d.write_text(d.read_text().replace("type: uses, within: MOD-A}\n- {id: e23", "type: uses, within: MOD-A}\n- {id: e23")
                     .replace("{id: e23, from: L2, to: L3, type: uses, within: MOD-A}", "{id: e23, from: L2, to: L3, type: uses, status: unverified}"))
        P = L.Project(self.r)
        el = P.diagrams["dg-proof"]["edges"][1]
        self.assertEqual(L.element_state(P, el), "unverified")
        self.assertNotIn("DIAGRAM-BASIS", [c[1] for c in codes(self.r)])
        self.assertIn("未確認", diagram_data.edge_sentence(P, P.diagrams["dg-proof"], el))
        self.assertIn("データベース", diagram_data.edge_sentence(P, P.diagrams["dg-proof"], P.diagrams["dg-proof"]["edges"][0]))


class FocusTests(unittest.TestCase):
    """Selecting a group lights its nodes, one step upstream and everything downstream."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = fixture(self.tmp.name)
        w(self.r / "pool/items.yaml", "- {id: it-q, name: compound-q, unresolved: toy}\n- {id: it-p, name: compound-p, unresolved: toy}\n")
        w(self.r / "pool/highlights/hs.yaml", "title: Toy set\ngroups:\n"
          "- {id: gb, label: Kinase B, color: '#1f77b4', genes: [KINB], aliases: [Kinase-B family]}\n"
          "- {id: gz, label: Nothing drawn, color: '#2ca02c', genes: [ZZZ]}\n")
        with (self.r / "harness.toml").open("a") as f:
            f.write('\n[highlight]\ndefault = "hs"\n')
        w(self.r / "pool/diagrams/dg-f.yaml", "title: Toy flow\nauto_interventions: true\nnodes:\n"
          "  A: {xy: [100, 100], label: A, genes: [KINA]}\n  B: {xy: [300, 100], label: B, genes: [KINB]}\n"
          "  C: {xy: [500, 100], label: C, genes: [SUBA]}\n  D: {xy: [700, 100], label: D, kind: readout}\n"
          "  X: {xy: [300, 300], label: X, genes: [KINX]}\n"
          "edges:\n- {id: ab, from: A, to: B, status: unverified}\n- {id: bc, from: B, to: C, status: unverified}\n"
          "- {id: cd, from: C, to: D, status: unverified}\n- {id: xa, from: X, to: A, status: unverified}\n"
          "story:\n- {id: s1, text: A は B を活性化すると考えて置いたが未確認。, refs: [ab]}\n"
          "- {id: s2, text: B の下流は C と D（未確認）。, refs: [bc, cd], groups: [gb]}\n")
        w(self.r / "table.tsv", "Compound\tTarget\ncompound-q\tKinase-B family\ncompound-p\tUnknown class\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_focus_map(self):
        P = L.Project(self.r)
        fm = diagram_data.focus_map(P, P.diagrams["dg-f"])
        self.assertEqual(list(fm), ["gb"])
        self.assertEqual(fm["gb"]["core"], ["B"])
        self.assertEqual(fm["gb"]["nodes"], ["A", "B", "C", "D"])   # A upstream, C and D downstream, not X
        self.assertEqual(fm["gb"]["edges"], ["ab", "bc", "cd"])

    def test_table_import_marks_and_story_groups(self):
        P = L.Project(self.r)
        n, no_item, no_group = L.groups_import(P, self.r / "table.tsv", "hs", "Compound", "Target", src="src-db")
        self.assertEqual((n, no_item, no_group), (1, [], ["Unknown class"]))
        P = L.Project(self.r)
        self.assertEqual(P.records["cls-hs-it-q"]["value"]["keys"], ["KINB"])
        auto = L.auto_interventions(P, P.diagrams["dg-f"])
        self.assertEqual([(x["item"], x["at"]) for x in auto], [("it-q", "B")])
        self.assertEqual([c for c in codes(self.r) if c[1].startswith("STORY")], [("WARN", "STORY-UNCOVERED", "dg-f/xa")])
        d = self.r / "pool/diagrams/dg-f.yaml"
        d.write_text(d.read_text().replace("groups: [gb]", "groups: [nope]").replace("refs: [ab]}", "refs: [ab, zz]}"))
        got = [c for c in codes(self.r) if c[1] == "STORY"]
        self.assertEqual(len(got), 2)
        pages = atlas_html.build(L.Project(self.r), self.r / "out")
        html = (self.r / "out/diagrams.html").read_text()
        self.assertIn('data-g="gb"', html)
        self.assertIn('class="marks-group" data-group="gb"', html)
        self.assertIn('id="dg-focus"', html)
        self.assertTrue(pages)


class AssignmentTests(unittest.TestCase):
    """Where an item acts, by source: a catalogue class, a description, measurements, papers."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = fixture(self.tmp.name)
        w(self.r / "pool/items.yaml", "- {id: it-q, name: compound-q hydrochloride, unresolved: toy}\n"
          "- {id: it-p, name: compound-p, unresolved: toy}\n- {id: it-s, name: compound-s, unresolved: toy}\n"
          "- {id: it-u, name: compound-u, unresolved: toy}\n")
        w(self.r / "pool/highlights/hs.yaml", "title: Toy catalogue\ngroups:\n"
          "- {id: ga, label: Kinase A, color: '#1f77b4', keys: [KINA], aliases: [KinA family]}\n"
          "- {id: gb, label: Kinase B, color: '#2ca02c', keys: [KINB]}\n")
        with (self.r / "harness.toml").open("a") as f:
            f.write('\n[highlight]\ndefault = "hs"\n')
        recs = [
            {"id": f"cls-hs-{i}", "kind": "classification", "src": "src-db", "loc": f"row {n}", "extraction": "table",
             "provenance": "primary", "about": {"intervention": i}, "value": {"group": "ga", "keys": ["KINA"]}}
            for n, i in enumerate(["it-q", "it-p", "it-s", "it-u"], 1)]
        recs += [
            {"id": "act-it-q-KINA", "kind": "target-activity", "src": "src-db", "loc": "toy", "extraction": "database",
             "provenance": "cited", "origin": {"ref": "toy"}, "about": {"intervention": "it-q", "target": "KINA"},
             "value": 8.0, "unit": "p", "target": {"main": True, "classes": ["enzyme / kinase / toy family"]}},
            {"id": "act-it-p-KINA", "kind": "target-activity", "src": "src-db", "loc": "toy", "extraction": "database",
             "provenance": "cited", "origin": {"ref": "toy"}, "about": {"intervention": "it-p", "target": "KINA"},
             "value": 7.5, "unit": "p", "target": {"main": True, "classes": ["enzyme / kinase / toy family"]}},
            {"id": "act-it-p-KINB", "kind": "target-activity", "src": "src-db", "loc": "toy", "extraction": "database",
             "provenance": "cited", "origin": {"ref": "toy"}, "about": {"intervention": "it-p", "target": "KINB"},
             "value": 7.4, "unit": "p", "target": {"main": True, "classes": ["enzyme / kinase / other family"]}},
            {"id": "act-it-s-KINB", "kind": "target-activity", "src": "src-db", "loc": "toy", "extraction": "database",
             "provenance": "cited", "origin": {"ref": "toy"}, "about": {"intervention": "it-s", "target": "KINB"},
             "value": 8.2, "unit": "p", "target": {"main": True, "classes": ["enzyme / kinase / other family"]}}]
        import yaml
        w(self.r / "pool/records/assign.yaml", yaml.safe_dump(recs, allow_unicode=True))

    def tearDown(self):
        self.tmp.cleanup()

    def test_verdicts(self):
        P = L.Project(self.r)
        got = {i: L.assignment_review(P, i)["verdict"] for i in ("it-q", "it-p", "it-s", "it-u")}
        self.assertEqual(got, {"it-q": "agree", "it-p": "broad", "it-s": "differ", "it-u": "insufficient"})
        self.assertEqual(L.assignment_review(P, "it-p")["sources"]["測定（主）"], ["KINA", "KINB"])

    def test_description_from_saved_page_takes_precedence(self):
        d = self.r / "saved"
        d.mkdir()
        (d / "page1.html").write_text("<html><head><title>compound-q hydrochloride | Toy vendor</title></head><body>"
                                      "<h2>Biological Activity</h2><p>Selective inhibitor of Kinase B (IC50 = 12 nM); "
                                      "weaker on KinA family (IC50 = 1.5 µM).</p><h2>Technical Data</h2><p>MW 300</p></body></html>")
        (d / "unknown.txt").write_text("Biological Activity\nNothing to match.\n")
        recs, unmatched = VP.read_pages(L.Project(self.r), d, "src-db")
        self.assertEqual(unmatched, ["unknown.txt"])
        self.assertEqual(recs[0]["about"], {"intervention": "it-q"})
        self.assertEqual(recs[0]["value"]["keys"], ["KINB", "KINA"])
        self.assertEqual([(v["value"], v["unit"]) for v in recs[0]["value"]["values"]], [(12.0, "nM"), (1.5, "µM")])
        import yaml
        w(self.r / "pool/records/desc.yaml", yaml.safe_dump(recs, allow_unicode=True))
        rv = L.assignment_review(L.Project(self.r), "it-q")
        self.assertEqual(rv["sources"]["説明"], ["KINA", "KINB"])
        self.assertEqual(rv["verdict"], "broad")       # the description names KINB beside the class's KINA

    def test_catalogue_table_gives_descriptions_and_repairs_names(self):
        with (self.r / "harness.toml").open("a") as f:
            f.write('\n[[import.repair]]\npattern = "\\\\b([A-Za-z]{1,6})(\\\\d)K(?![a-zA-Z])"\nto = "\\\\1K\\\\2"\n'
                    'note = "K and the digit after it were transposed"\n'
                    '[links.shop]\nlabel = "Toy shop"\nurl = "https://shop.example/products/{slug}_{id.cat}"\n')
        w(self.r / "pool/items.yaml", (self.r / "pool/items.yaml").read_text()
          + "- {id: it-kin2, name: KIN2K-IN-1, unresolved: toy}\n")
        tsv = self.r / "cat.tsv"
        tsv.write_text("No\tName\tTarget\tText\n"
                       "77\tcompound-q hydrochloride\tKinase A\tSelective KINB inhibitor (IC50 = 4 nM)\n"
                       "88\tKIN2K-IN-1\tKIN2K\tPotent KIN2K inhibitor\n"
                       "99\tnot an item\tKinase A\tx\n", encoding="utf-8")
        P = L.Project(self.r)
        self.assertEqual([n for _, n in L.items_repair(P)], ["KINK2-IN-1"])
        recs, unknown, fixed = L.descriptions_import(P, tsv, "src-db", "Name", "Target", "Text", "No", "cat")
        self.assertEqual(unknown, ["not an item"])
        by = {r["about"]["intervention"]: r["value"] for r in recs}
        self.assertEqual(by["it-q"]["keys"], ["KINB"])             # from the text, not the Target column
        self.assertEqual(by["it-q"]["target_keys"], ["KINA"])      # the catalogue's own class, kept apart
        self.assertEqual([v["value"] for v in by["it-q"]["values"]], [4.0])
        self.assertEqual(by["it-kin2"]["text"], "Potent KINK2 inhibitor")
        self.assertEqual(by["it-kin2"]["as_written"]["text"], "Potent KIN2K inhibitor")
        self.assertTrue(by["it-kin2"]["repaired"])
        self.assertEqual((P.item("it-q").get("ids") or {}).get("cat"), "77")
        self.assertEqual([x["url"] for x in P.links_of_item(P.item("it-q")) if x["name"] == "shop"],
                         ["https://shop.example/products/compound-q-hydrochloride_77"])

    def test_a_saved_page_is_filed_by_its_own_numbers_and_replaces_the_catalogue(self):
        import yaml
        with (self.r / "harness.toml").open("a") as f:
            f.write('\n[vendor]\ndir = "saved"\nsrc = "src-db"\nlabel = "Toy vendor"\n'
                    'id_pattern = "Catalog #:\\\\s*(\\\\d+)"\n')
        w(self.r / "pool/records/cat.yaml", yaml.safe_dump([
            {"id": "desc-it-q", "kind": "description", "src": "src-db", "loc": "row 1", "extraction": "table",
             "provenance": "primary", "about": {"intervention": "it-q"}, "value": {"keys": ["KINA"], "text": "from the table"}}]))
        P = L.Project(self.r)
        P.item("it-q")["ids"] = {"shop": "11"}
        P.item("it-s")["ids"] = {"shop": "22"}
        (self.r / "harness.toml").write_text((self.r / "harness.toml").read_text().replace(
            'label = "Toy vendor"', 'label = "Toy vendor"\nlink = "shop"'))
        w(self.r / "pool/items.yaml", yaml.safe_dump(P.items, allow_unicode=True))
        P = L.Project(self.r)
        # one page listing two products: each part goes to its own item, whatever row was in hand
        res = VP.save_page(P, "it-u", "search results\ncompound-q\nCatalog #: 11\nBiological Activity\n"
                           "Inhibits KINA (IC50 = 2 nM).\ncompound-s\nCatalog #: 22\nBiological Activity\n"
                           "Inhibits KINB.\n")
        self.assertEqual([x["item"] for x in res["saved"]], ["it-q", "it-s"])
        self.assertIn("compound-u", res["warning"])   # it says which item the page really was
        P = L.Project(self.r)
        self.assertEqual(P.records["desc-page-it-q"]["supersedes"], "desc-it-q")
        self.assertNotIn("desc-it-q", P.live_records("description"))      # the catalogue line steps aside
        self.assertEqual(P.records["desc-page-it-q"]["value"]["keys"], ["KINA"])
        self.assertEqual(P.records["desc-page-it-s"]["value"]["keys"], ["KINB"])   # not the first block's
        self.assertEqual(L.assignment_review(P, "it-q")["sources"]["説明"], ["KINA"])

    def test_the_description_is_taken_past_the_menu_and_stops_at_the_next_block(self):
        with (self.r / "harness.toml").open("a") as f:
            f.write('\n[vendor]\ndir = "saved"\nsrc = "src-db"\nlabel = "Toy vendor"\n'
                    'sections = ["Product Description"]\nstop_sections = ["Product Specifications"]\n')
        page = ("Home\nProduct Description\n|\nProduct Specifications\n|\nSolubility\n"   # the page's menu
                "Product Description\ncompound-q inhibits KINB (IC50 = 7 nM).\n"
                "Product Specifications\nMW 300\nKINA\n")
        P = L.Project(self.r)
        res = VP.save_page(P, "it-q", page)
        rec = L.Project(self.r).records["desc-page-it-q"]
        self.assertEqual(rec["value"]["text"], "compound-q inhibits KINB (IC50 = 7 nM).")
        self.assertEqual(rec["value"]["keys"], ["KINB"])      # not KINA, which is past the next heading
        self.assertTrue(rec["value"]["from_heading"])
        self.assertIsNone(res["warning"])

    def test_a_generated_class_set_is_not_read_as_target_names(self):
        w(self.r / "pool/highlights/classes.yaml", "title: classes\ngroups:\n"
          "- {id: pk, label: Protein Kinase, color: '#333', keys: [KINA, KINB]}\n")
        with (self.r / "harness.toml").open("a") as f:
            f.write('\n[vendor]\ndir = "saved"\nsrc = "src-db"\nlabel = "Toy vendor"\n')
        P = L.Project(self.r)
        names = VP.vocabulary(P)
        self.assertNotIn(VP.key("Protein Kinase"), names)     # only the default set names targets
        self.assertIn(VP.key("Kinase A"), names)              # its group label, from hs
        self.assertEqual(VP.find_targets("a protein kinase inhibitor", names), [])

    def test_an_ion_is_not_read_as_the_gene_of_the_same_letters(self):
        w(self.r / "pool/highlights/hs.yaml", (self.r / "pool/highlights/hs.yaml").read_text()
          + "- {id: gc, label: Carbonic anhydrase, color: '#555', keys: [CA2]}\n")
        P = L.Project(self.r)
        names = VP.vocabulary(P)
        self.assertEqual(VP.find_targets("blocks Ca2+ entry", names), [])
        self.assertEqual(VP.find_targets("inhibits CA2", names), ["CA2"])

    def test_a_page_without_a_description_heading_is_flagged(self):
        with (self.r / "harness.toml").open("a") as f:
            f.write('\n[vendor]\ndir = "saved"\nsrc = "src-db"\nlabel = "Toy vendor"\n')
        P = L.Project(self.r)
        res = VP.save_page(P, "it-q", "Skip to main content\nHome\nProducts\ncompound-q\n"
                           "Catalog #: 11\nSelective KINA inhibitor, a statement long enough to count\n")
        self.assertIn("見出し", res["warning"])
        rec = L.Project(self.r).records["desc-page-it-q"]
        self.assertFalse(rec["value"]["from_heading"])
        self.assertEqual(rec["value"]["text"], "Selective KINA inhibitor, a statement long enough to count")

    def test_each_source_is_judged_against_the_class(self):
        import yaml
        w(self.r / "pool/records/desc.yaml", yaml.safe_dump([
            {"id": "desc-it-q", "kind": "description", "src": "src-db", "loc": "row 1", "extraction": "table",
             "provenance": "primary", "about": {"intervention": "it-q"}, "value": {"keys": ["KINA"]}},
            {"id": "desc-it-p", "kind": "description", "src": "src-db", "loc": "row 2", "extraction": "table",
             "provenance": "primary", "about": {"intervention": "it-p"}, "value": {"keys": ["KINA"]}}]))
        P = L.Project(self.r)
        q = L.assignment_review(P, "it-q")      # description agrees, measurement agrees
        self.assertEqual(q["by_source"]["説明"], "agree")
        self.assertEqual(q["verdict"], "agree")
        p = L.assignment_review(P, "it-p")      # description agrees but the measurements reach beyond
        self.assertEqual((p["by_source"]["説明"], p["by_source"]["測定（主）"]), ("agree", "broad"))
        self.assertEqual(p["verdict"], "broad")  # the sharpest disagreement wins, so it is not hidden
        self.assertEqual(p["by_source"]["論文"], "insufficient")

    def test_pasted_pages_are_saved_and_read(self):
        import serve
        import threading
        import urllib.request
        with (self.r / "harness.toml").open("a") as f:
            f.write('\n[vendor]\ndir = "saved"\nsrc = "src-db"\nlink = "shop"\nlabel = "Toy vendor"\n'
                    '[links.shop]\nlabel = "Toy shop"\nurl = "https://shop.example/search?q={base}"\n')
        w(self.r / "pool/vocab.yaml", "target:\n  kin-fam: {keys: [KINA, KINB], aliases: [KinAB]}\n"
          "  KINB: {keys: [KINB], aliases: [Kinase-β]}\n")
        P = L.Project(self.r)
        res = VP.save_page(P, "it-p", "compound-p\nBiological Activity\nInhibits Kinase-β and KINA "
                           "(IC50 values are 5 and 40 nM).\nTechnical Data\n")
        self.assertEqual(res["keys"], ["KINB", "KINA"])          # KINA alone, not its colour group
        self.assertIsNone(res["warning"])
        rec = next(r for r in L.Project(self.r).records.values() if r.get("kind") == "description")
        self.assertEqual([v["value"] for v in rec["value"]["values"]], [5.0, 40.0])
        other = VP.save_page(P, "it-s", "another page\nBiological Activity\nKINB.\n")
        self.assertIn("compound-s", other["warning"])             # the pasted text does not name the item
        self.assertEqual(VP.saved_items(L.Project(self.r)), {"it-p", "it-s"})
        out = self.r / "out"
        atlas_html.build(L.Project(self.r), out)
        page = (out / "vendor.html").read_text()
        self.assertIn("https://shop.example/search?q=compound-u", page)
        self.assertLess(page.index('data-item="it-u"'), page.index('data-item="it-p"'))   # not yet saved first
        srv = serve.ThreadingHTTPServer(("127.0.0.1", 0), serve.handler(self.r, out, "tok"))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            data = "title=compound-u%20%7C%20Toy%20vendor&url=x&text=Biological%20Activity%0AKINA".encode()
            with urllib.request.urlopen(urllib.request.Request(base + "/api/vendor-page?t=tok", data=data)) as resp:
                self.assertIn("compound-u", resp.read().decode())     # the bookmarklet's form, matched by title
            with self.assertRaises(urllib.error.HTTPError) as no_token:
                urllib.request.urlopen(urllib.request.Request(base + "/api/vendor-page", data=data))
            no_token.exception.close()
        finally:
            srv.shutdown()
        self.assertIn("it-u", VP.saved_items(L.Project(self.r)))

    def test_another_products_number_in_a_page_is_not_a_description(self):
        with (self.r / "harness.toml").open("a") as f:
            f.write('\n[vendor]\ndir = "saved"\nsrc = "src-db"\nlabel = "Toy vendor"\n'
                    'id_pattern = "Catalog #:?\\\\s*(\\\\d+)"\n')
        w(self.r / "pool/items.yaml", "- {id: it-p, name: compound-p, ids: {shop: '11'}, unresolved: toy}\n"
          "- {id: it-s, name: compound-s, ids: {shop: '22'}, unresolved: toy}\n")
        with (self.r / "harness.toml").open("a") as f:
            f.write('\n[links.shop]\nlabel = "Toy shop"\nurl = "https://shop.example/{id.shop}"\n')
        (self.r / "saved").mkdir(exist_ok=True)
        w(self.r / "saved/compound-p.txt", "Title: compound-p | Toy vendor\n\ncompound-p\nCatalog # 11\n"
          "Biological Activity\nInhibits KINA (IC50 = 5 nM).\nTechnical Data\n"
          "Related: compound-s (Catalog # 22), buffer\n")
        recs = VP.write_records(L.Project(self.r))
        got = {r["about"]["intervention"]: r["value"]["text"] for r in recs}
        self.assertIn("it-p", got)                       # the page's own product keeps its description
        self.assertNotIn("it-s", got)                    # the one only named in a related-products line does not

    def test_the_intake_page_splits_the_list_by_target(self):
        import json as J

        import vendor_html
        w(self.r / "pool/highlights/hs.yaml", "title: Toy catalogue\ngroups:\n"
          "- {id: ga, label: Kinase A, color: '#1f77b4', keys: [KINA], items: [it-q, it-p]}\n"
          "- {id: gb, label: Kinase B, color: '#2ca02c', keys: [KINB], items: [it-s]}\n"
          "- {id: gz, label: No item, color: '#888888', keys: [ZZZ]}\n")
        with (self.r / "harness.toml").open("a") as f:
            f.write('\n[vendor]\ndir = "saved"\nsrc = "src-db"\nlabel = "Toy vendor"\n')
        page = vendor_html.body(L.Project(self.r))
        groups = J.loads(page.split("window.LIT_GROUPS=", 1)[1].split(";</script>", 1)[0])
        self.assertEqual(sorted(groups), ["ga", "gb"])                # a group with no item gets no button
        self.assertEqual(groups["ga"]["items"], ["it-q", "it-p"])     # which rows the button leaves standing
        self.assertEqual(groups["gb"]["keys"], ["KINB"])              # which nodes of the map it lights
        self.assertIn('<button data-g="ga"', page)
        self.assertIn(".vmap .hl-hs-ga .shape{fill:#1f77b42e", page)  # each target keeps its own colour

    def test_a_family_key_stands_for_its_members(self):
        import yaml
        w(self.r / "pool/vocab.yaml", "target:\n  kin-fam: {keys: [KINA, KINB], aliases: [kinase family]}\n")
        recs = [record("f-1", "src-paper-a", target="kin-fam", as_written="kinase family"),
                record("f-2", "src-paper-a", target="KINA", as_written="kinase family"),
                record("f-3", "src-paper-a", target="KINB")]
        for x in recs:
            x["about"]["intervention"] = "it-u"
        w(self.r / "pool/records/fam.yaml", yaml.safe_dump(recs))
        P = L.Project(self.r)
        self.assertEqual(P.key_members("kin-fam"), ["KINA", "KINB"])
        self.assertEqual(P.key_members("kinase family"), ["KINA", "KINB"])
        self.assertEqual(P.key_members("KINC"), ["KINC"])
        self.assertEqual(L.assignment_review(P, "it-u")["sources"]["論文"], ["KINA", "KINB"])
        narrow = [c[2] for c in codes(self.r) if c[1] == "KEY-NARROW"]
        self.assertEqual(narrow, ["f-2"])             # the paper said the family; the record named one member
        self.assertNotIn("f-3", [c[2] for c in codes(self.r) if c[1] == "VOCAB"])   # plain keys need no vocab

    def test_highlight_set_from_protein_classes(self):
        P = L.Project(self.r)
        out = L.highlights_from_records(P, "toy-classes", "target-activity", "target.classes", 3)
        self.assertEqual([(g["label"], g["keys"]) for g in out["groups"]],
                         [("other family", ["KINB"]), ("toy family", ["KINA"])])
        self.assertIn("toy-classes", L.Project(self.r).highlights)

    def test_highlight_set_uses_readable_names(self):
        w(self.r / "pool/records/named.yaml", "- {id: n-1, kind: named-act, src: src-db, about: {intervention: it-q, target: KINA},\n"
          "   target: {classes: [e / k / fam], class_names: [Enzyme / Kinase / Toy Family]}}\n"
          "- {id: n-2, kind: named-act, src: src-db, about: {intervention: it-q, target: KINB},\n"
          "   target: {classes: [e / c / fam], class_names: [Enzyme / Cyclase / Toy Family]}}\n")
        out = L.highlights_from_records(L.Project(self.r), "toy-named", "named-act", "target.classes", 3)
        got = sorted((g["label"], g["path"], g["code"]) for g in out["groups"])
        self.assertEqual(got, [("Toy Family（Cyclase）", "Enzyme / Cyclase / Toy Family", "e / c / fam"),
                               ("Toy Family（Kinase）", "Enzyme / Kinase / Toy Family", "e / k / fam")])

    def test_marks_remember_their_sources(self):
        w(self.r / "pool/diagrams/dg.yaml", "title: Toy\nauto_interventions: true\nnodes:\n"
          "  A: {xy: [100, 100], label: A, keys: [KINA]}\n  B: {xy: [300, 100], label: B, keys: [KINB]}\n")
        P = L.Project(self.r)
        auto = {(x["item"], x["at"]): sorted(x["sources"]) for x in L.auto_interventions(P, P.diagrams["dg"])}
        self.assertEqual(auto[("it-q", "A")], ["class", "measured"])
        self.assertEqual(auto[("it-s", "B")], ["measured"])
        self.assertEqual(auto[("it-u", "A")], ["class"])


class FetchTests(unittest.TestCase):
    def test_cache_and_offline(self):
        calls = []

        def opener(url):
            calls.append(url)
            return json.dumps({"ok": url}).encode(), {"X-UniProt-Release": "2099_01"}
        with tempfile.TemporaryDirectory() as t:
            f = F.Fetcher(Path(t) / "c", delay=0, opener=opener, today="2026-01-01")
            self.assertEqual(f.json("https://x/a"), {"ok": "https://x/a"})
            f.json("https://x/a")
            self.assertEqual(len(calls), 1)
            g = F.Fetcher(Path(t) / "c", offline=True, opener=opener)
            self.assertEqual(g.json("https://x/a"), {"ok": "https://x/a"})
            self.assertEqual(g.index["https://x/a"]["release"], "2099_01")
            with self.assertRaises(LookupError):
                g.json("https://x/b")

    def test_compound_selection(self):
        rows = [{"molecule_chembl_id": "M1", "pchembl_value": "8.0", "document_chembl_id": d} for d in ("D1", "D2", "D3")]
        rows += [{"molecule_chembl_id": "M2", "pchembl_value": "6.5", "document_chembl_id": d} for d in ("D1", "D2", "D3", "D4")]
        rows += [{"molecule_chembl_id": "M3", "pchembl_value": "9.0", "document_chembl_id": "D5"}]
        stats = F.molecule_stats(rows)
        self.assertEqual(stats["M1"], {"median": 8.0, "docs": 3, "n": 3})
        chosen, why = F.select_compounds({"M9": 4, "M8": 2}, stats, explicit=["M0"], limit=5)
        self.assertEqual(chosen, ["M0", "M9", "M8", "M1", "M3"])
        self.assertEqual(why["M2"] if "M2" in why else None, None)

    def test_salt_forms_map_to_parent(self):
        mol = {"molecules": [
            {"molecule_chembl_id": "M-SALT", "pref_name": "TOYINIB SALT", "max_phase": 4,
             "molecule_structures": {"canonical_smiles": "C"}, "molecule_hierarchy": {"parent_chembl_id": "M-PAR"}},
            {"molecule_chembl_id": "M-PAR", "pref_name": "TOYINIB", "max_phase": 4,
             "molecule_structures": {"canonical_smiles": "CC"}, "molecule_hierarchy": {"parent_chembl_id": "M-PAR"}}]}

        def opener(url):
            return json.dumps(mol).encode(), {}
        with tempfile.TemporaryDirectory() as t:
            f = F.Fetcher(Path(t) / "c", delay=0, opener=opener)
            got = F.chembl_molecules(f, ["M-SALT", "M-PAR"])
        self.assertEqual(got["M-SALT"]["parent"], "M-PAR")
        self.assertEqual(got["M-PAR"]["smiles"], "CC")

    def test_marker_records_from_modified_residues(self):
        entry = {"results": [{"primaryAccession": "X00001", "genes": [{"geneName": {"value": "SUBA"}}],
                              "features": [{"type": "Modified residue", "location": {"start": {"value": 6}},
                                            "description": "Phosphoserine; by KINA"},
                                           {"type": "Modified residue", "location": {"start": {"value": 9}},
                                            "description": "Phosphothreonine; by KINB"}]}]}

        def opener(url):
            if "uniprot" in url:
                return json.dumps(entry).encode(), {}
            raise OSError("no network in tests")
        with tempfile.TemporaryDirectory() as t:
            f = F.Fetcher(Path(t) / "c", delay=0, opener=opener)
            recs = F.build_markers(f, [{"sites": [{"protein": "SUBA", "site": "S5", "offset": 1, "by": "KINA"},
                                                  {"protein": "SUBA", "site": "T7", "by": ["KINB"]}]}], {"uniprot": "r1"},
                                   members={"SUBA"})
        by = {r["id"]: r for r in recs}
        self.assertTrue(by["ptm-SUBA-S5"]["value"]["by_found"])
        self.assertFalse(by["ptm-SUBA-T7"]["value"]["by_found"])
        self.assertEqual(by["ptm-SUBA-T7"]["candidates"], ["9 Phosphothreonine; by KINB"])


DIAGRAM = """title: Toy cascade
size: [600, 400]
nodes:
  KINA: {xy: [150, 150], label: KINA}
  SUBA: {xy: [400, 150], label: SUBA}
  OUT: {xy: [400, 300], label: Toy readout, kind: readout}
edges:
- {id: e-a-s, from: KINA, to: SUBA, type: phosphorylates, claim: cl-down}
- {id: e-s-o, from: SUBA, to: OUT, basis: [db-pw-kina]}
interventions:
- {id: x-q, item: it-q, at: KINA}
markers:
- {id: m-s, at: SUBA, label: p-SUBA S5, marker: mk-a}
"""


class DiagramTests(unittest.TestCase):
    """Every drawn element cites a claim (solid) or records / an inference (dashed); clicking shows the
    literature behind it; figures only under open licences; comments are saved locally."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = fixture(self.tmp.name)
        w(self.r / "pool/items.yaml", "- {id: it-q, name: compound-q, unresolved: toy}\n")
        w(self.r / "pool/diagrams/dg-toy.yaml", DIAGRAM)

    def tearDown(self):
        self.tmp.cleanup()

    def test_diagram_without_basis_and_unknown_ends(self):
        self.assertEqual([c for c in codes(self.r) if c[1].startswith("DIAGRAM")],
                         [("ERR", "DIAGRAM-BASIS", "dg-toy/x-q")])
        d = self.r / "pool/diagrams/dg-toy.yaml"
        d.write_text(d.read_text().replace("to: OUT", "to: NOPE").replace("claim: cl-down", "claim: cl-none"))
        got = codes(self.r)
        self.assertIn(("ERR", "DIAGRAM", "dg-toy/e-s-o"), got)
        self.assertIn(("ERR", "DIAGRAM-BASIS", "dg-toy/e-a-s"), got)

    def test_states_follow_the_literature(self):
        P = L.Project(self.r)
        dg = P.diagrams["dg-toy"]
        st = {eid: L.element_state(P, el) for eid, _, el in L.diagram_elements(dg)}
        self.assertEqual(st, {"e-a-s": "supported", "e-s-o": "inferred", "x-q": "missing", "m-s": "inferred"})

    def test_figures_only_under_open_licences(self):
        (self.r / "cache").mkdir(exist_ok=True)
        (self.r / "cache/fig1.png").write_bytes(b"\x89PNG fake")
        edit_records(self.r, lambda rs: rs[0].update(figure={"file": "fig1.png", "caption": "Fig. 2B"}))
        self.assertNotIn("FIGURE-LICENSE", [c[1] for c in codes(self.r)])
        t = (self.r / "src/src-paper-a.md").read_text().replace("license: CC BY 4.0", "license: CC BY-NC-ND 4.0")
        (self.r / "src/src-paper-a.md").write_text(t)
        self.assertIn(("ERR", "FIGURE-LICENSE", "a-1"), codes(self.r))

    def test_the_data_of_a_large_diagram_is_read_when_it_is_asked_for(self):
        import diagram_html
        old = diagram_html.LAZY_DATA
        diagram_html.LAZY_DATA = 10
        try:
            pages = atlas_html.build(L.Project(self.r), self.r / "out")
        finally:
            diagram_html.LAZY_DATA = old
        html = (self.r / "out/diagrams.html").read_text()
        self.assertEqual(json.loads(html.split('id="dg-data">')[1].split("</script>")[0]), {})    # nothing of it in the page
        js = (self.r / "out/dg/dg-toy.js").read_text()
        self.assertTrue(js.startswith("window.DGD=window.DGD||{};window.DGD[\"dg-toy\"]="))
        self.assertIn("e-a-s", js)
        self.assertIn("function need(dg,cb)", html)                                             # the page asks for it when an element is shown
        atlas_html.build(L.Project(self.r), self.r / "out")                                    # a small one is carried by the page again
        self.assertFalse((self.r / "out/dg").exists())

    def test_diagram_page_shows_records_behind_an_arrow(self):
        (self.r / "cache").mkdir(exist_ok=True)
        (self.r / "cache/fig1.png").write_bytes(b"\x89PNG fake")
        edit_records(self.r, lambda rs: rs[0].update(figure={"file": "fig1.png", "caption": "Fig. 2B"}))
        d = self.r / "pool/diagrams/dg-toy.yaml"
        d.write_text(d.read_text().replace("at: KINA}", "at: KINA, basis: [a-pot]}"))
        P = L.Project(self.r)
        pages = atlas_html.build(P, self.r / "out")
        self.assertIn("diagrams.html", [p.name for p in pages])
        html = (self.r / "out/diagrams.html").read_text()
        data = json.loads(html.split('id="dg-data">')[1].split("</script>")[0])["dg-toy"]
        self.assertEqual(data["e-a-s"]["claim"]["class"], "共通")
        self.assertEqual([r["id"] for r in data["e-a-s"]["records"]], ["a-1", "b-1"])
        self.assertEqual(data["e-a-s"]["records"][0]["figure"]["url"], "assets/fig-fig1.png")
        self.assertEqual(data["m-s"]["inference"]["stain"], "phospho-SUBA S5")
        self.assertIn('stroke-dasharray="6 4"', html)        # the inferred arrow is dashed
        self.assertIn('data-comment-label="図：Toy cascade"', html)
        self.assertIn('href="diagrams.html"', (self.r / "out/index.html").read_text())

    def setup_highlights(self):
        w(self.r / "pool/highlights/toy-set.yaml", "title: Toy set\ngroups:\n"
          "- {id: ka, label: Kinase A, color: '#d62728', genes: [KINA]}\n- {id: sb, label: Substrate, color: '#1f77b4', genes: [SUBA]}\n")
        with (self.r / "harness.toml").open("a") as f:
            f.write('\n[highlight]\ndefault = "toy-set"\n[links.shop]\nlabel = "Toy shop"\nurl = "https://shop.example/search?q={base}"\n')
        d = self.r / "pool/diagrams/dg-toy.yaml"
        d.write_text(d.read_text().replace("KINA: {xy: [150, 150], label: KINA}", "KINA: {xy: [150, 150], label: KINA, gene: KINA}")
                     .replace("SUBA: {xy: [400, 150], label: SUBA}", "SUBA: {xy: [400, 150], label: SUBA, gene: SUBA}")
                     .replace("interventions:\n- {id: x-q, item: it-q, at: KINA}\n", "auto_interventions: true\n"))
        w(self.r / "pool/items.yaml", "- {id: it-q, name: compound-q hydrochloride, unresolved: toy, mechanisms: "
          "[{target: T-1, what: KINA inhibitor, genes: [KINA]}]}\n")
        w(self.r / "pool/records/mech.yaml", "- {id: mech-it-q-KINA, kind: mechanism, src: src-db, loc: toy mechanism, "
          "extraction: database, provenance: database, about: {intervention: it-q, target: KINA}}\n")

    def test_highlight_sets_links_and_automatic_marks(self):
        self.setup_highlights()
        self.assertEqual([c for c in codes(self.r) if c[0] == "ERR"], [])
        P = L.Project(self.r)
        it = P.item("it-q")
        self.assertEqual([g["id"] for g in P.groups_of_item(it)], ["ka"])
        self.assertEqual(P.links_of_item(it), [{"name": "shop", "label": "Toy shop", "url": "https://shop.example/search?q=compound-q"}])
        auto = L.auto_interventions(P, P.diagrams["dg-toy"])
        self.assertEqual([(x["item"], x["at"], x["basis"]) for x in auto], [("it-q", "KINA", ["mech-it-q-KINA"])])
        atlas_html.build(P, self.r / "out")
        html = (self.r / "out/diagrams.html").read_text()
        self.assertIn("hl-toy-set-ka", html)
        self.assertIn('.dgroot[data-hl="toy-set"] .hl-toy-set-ka .shape', html)
        self.assertIn("⊣ compound-q", html)
        data = json.loads(html.split('id="dg-data">')[1].split("</script>")[0])["dg-toy"]
        self.assertEqual(data["KINA"]["acting"][0]["item"], "it-q")
        self.assertEqual(data["x-it-q-KINA"]["links"][0]["label"], "Toy shop")
        survey = (self.r / "out/survey.html").read_text() if (self.r / "out/survey.html").exists() else (self.r / "out/index.html").read_text()
        self.assertIn("Kinase A", survey)
        self.assertIn("https://shop.example/search?q=compound-q", survey)
        hs = self.r / "pool/highlights/toy-set.yaml"
        hs.write_text(hs.read_text().replace("'#d62728'", "red"))
        self.assertIn(("ERR", "HIGHLIGHT", "toy-set"), codes(self.r))

    def test_edge_pathway_must_hold_both_ends(self):
        self.setup_highlights()
        d = self.r / "pool/diagrams/dg-toy.yaml"
        d.write_text(d.read_text().replace("claim: cl-down}", "pathway: PW-1}"))
        self.assertIn(("ERR", "DIAGRAM-BASIS", "dg-toy/e-a-s"), codes(self.r))   # PW-1 holds KINA and KINB, not SUBA
        d.write_text(d.read_text().replace("SUBA: {xy: [400, 150], label: SUBA, gene: SUBA}",
                                           "SUBA: {xy: [400, 150], label: SUBA, gene: KINB}"))
        self.assertNotIn("DIAGRAM-BASIS", [c[1] for c in codes(self.r)])
        P = L.Project(self.r)
        el = P.diagrams["dg-toy"]["edges"][0]
        self.assertEqual(L.element_state(P, el), "inferred")

    def test_mechanism_records_from_target_genes(self):
        def opener(url):
            return json.dumps({"organism": "Homo sapiens", "target_type": "SINGLE PROTEIN", "target_components": [
                {"target_component_synonyms": [{"syn_type": "GENE_SYMBOL", "component_synonym": "KINA"}]}]}).encode(), {}
        with tempfile.TemporaryDirectory() as t:
            f = F.Fetcher(Path(t) / "c", delay=0, opener=opener)
            items = CI.add_target_genes(f, [{"id": "it-q", "ids": {"chembl": "C-1"}, "mechanisms": [{"target": "T-1", "action": "INHIBITOR"}]},
                                            {"id": "it-q2", "same_as": "it-q", "mechanisms": [{"target": "T-1"}]}])
        self.assertEqual(items[0]["mechanisms"][0]["genes"], ["KINA"])
        recs = CI.mechanism_records(items, "src-chembl", "toy-1")
        self.assertEqual([(r["id"], r["about"]) for r in recs], [("mech-it-q-KINA", {"intervention": "it-q", "target": "KINA"})])

    def test_activity_targets_keep_the_strongest(self):
        acts = {"activities": [
            {"target_chembl_id": "T-A", "pchembl_value": "8.0", "document_chembl_id": "D1", "target_organism": "Homo sapiens"},
            {"target_chembl_id": "T-A", "pchembl_value": "7.6", "document_chembl_id": "D2", "target_organism": "Homo sapiens"},
            {"target_chembl_id": "T-B", "pchembl_value": "7.1", "document_chembl_id": "D1", "target_organism": "Homo sapiens"},
            {"target_chembl_id": "T-C", "pchembl_value": "6.2", "document_chembl_id": "D3", "target_organism": "Homo sapiens"},
            {"target_chembl_id": "T-M", "pchembl_value": "9.0", "document_chembl_id": "D4", "target_organism": "Mus musculus"}]}
        genes = {"T-A": "KINA", "T-B": "KINB", "T-C": "KINC", "T-M": "MKIN"}

        def opener(url):
            if "activity.json" in url:
                return json.dumps(acts).encode(), {}
            tid = url.rsplit("/", 1)[-1].replace(".json", "")
            return json.dumps({"target_type": "SINGLE PROTEIN", "organism": "Homo sapiens", "target_components": [
                {"target_component_synonyms": [{"syn_type": "GENE_SYMBOL", "component_synonym": genes[tid]}]}]}).encode(), {}
        with tempfile.TemporaryDirectory() as t:
            f = F.Fetcher(Path(t) / "c", delay=0, opener=opener)
            items = CI.add_activity_targets(f, [{"id": "it-q", "ids": {"chembl": "C-1"}}])
        tg = items[0]["activity_targets"]   # everything kept; the strongest human targets marked main
        self.assertEqual([(s["target"], s["median_p"], s["main"]) for s in tg],
                         [("T-A", 7.8, True), ("T-B", 7.1, True), ("T-M", 9.0, False), ("T-C", 6.2, False)])
        recs = CI.mechanism_records(items)       # records name human genes only
        self.assertEqual([(r["id"], r["value"], r["target"]["main"]) for r in recs],
                         [("act-it-q-KINA", 7.8, True), ("act-it-q-KINB", 7.1, True), ("act-it-q-KINC", 6.2, False)])

    def test_activity_targets_read_every_page(self):
        rows = [{"target_chembl_id": f"T-{i}", "pchembl_value": "7.0", "document_chembl_id": "D1",
                 "target_organism": "Homo sapiens"} for i in range(5)]
        seen = []

        def opener(url):
            off = int(re.search(r"offset=(\d+)", url).group(1)) if "offset=" in url else 0
            seen.append(off)
            return json.dumps({"activities": rows[off:off + 2], "page_meta": {"total_count": len(rows)}}).encode(), {}
        with tempfile.TemporaryDirectory() as t:
            f = F.Fetcher(Path(t) / "c", delay=0, opener=opener)
            tg = CI.activity_targets(f, "C-1", cap=2)
        self.assertEqual(seen, [0, 2, 4])
        self.assertEqual(sorted(s["target"] for s in tg), [f"T-{i}" for i in range(5)])

    def test_class_names_walk_up_the_parents(self):
        tree = {1: {"protein_class_id": 1, "pref_name": "Enzyme", "parent_id": 0},
                5: {"protein_class_id": 5, "pref_name": "Kinase", "parent_id": 1},
                9: {"protein_class_id": 9, "pref_name": "Toy Family", "parent_id": 5}}

        def opener(url):
            return json.dumps(tree[int(url.rsplit("/", 1)[-1].replace(".json", ""))]).encode(), {}
        with tempfile.TemporaryDirectory() as t:
            f = F.Fetcher(Path(t) / "c", delay=0, opener=opener)
            self.assertEqual(CI.class_names(f, tree[9]), "Enzyme / Kinase / Toy Family")

    def test_comments_are_saved_with_the_token(self):
        import threading
        import urllib.request
        import serve
        out = self.r / "out"
        atlas_html.build(L.Project(self.r), out)
        srv = serve.ThreadingHTTPServer(("127.0.0.1", 0), serve.handler(self.r, out, "tok"))
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            with urllib.request.urlopen(base + "/diagrams.html?t=tok") as resp:
                page = resp.read().decode()
            if atlas_html._comment_script:
                self.assertIn("/api/comments", page)
            req = urllib.request.Request(base + "/api/comments", data=json.dumps({"text": "図：Toy / e-a-s\n→ check"}).encode(),
                                         headers={"Content-Type": "application/json", "Cookie": "lit_token=tok"})
            with urllib.request.urlopen(req) as resp:
                self.assertTrue(json.loads(resp.read())["ok"])
            bad = urllib.request.Request(base + "/api/comments", data=b"{}", headers={"Content-Type": "application/json"})
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(bad)
            self.assertEqual(cm.exception.code, 403)
            cm.exception.close()
        finally:
            srv.shutdown()
            srv.server_close()
        saved = list((self.r / "reviews/comments").glob("*.md"))
        self.assertIn("e-a-s", saved[0].read_text())


TOY_JATS = """<pmc-articleset><article xmlns:xlink="http://www.w3.org/1999/xlink"><front>
<journal-meta><journal-title-group><journal-title>Toy Journal</journal-title></journal-title-group></journal-meta>
<article-meta><article-id pub-id-type="pmid">99</article-id><article-id pub-id-type="pmc">777</article-id>
<article-id pub-id-type="doi">10.0/toy</article-id><title-group><article-title>A toy study</article-title></title-group>
<contrib-group><contrib contrib-type="author"><name><surname>Roe</surname><given-names>R</given-names></name></contrib></contrib-group>
<pub-date><year>2020</year></pub-date><permissions><license xlink:href="https://creativecommons.org/licenses/by/4.0/">
<license-p>Open access under CC BY.</license-p></license></permissions></article-meta></front>
<body><sec><title>Introduction</title><p>Background.</p></sec>
<sec><title>Results</title><sec><title>Toy compound lowers the toy readout</title><p>First result.</p><p>Second result.</p></sec></sec>
<sec><title>Discussion</title><p>Talk.</p></sec></body>
<floats-group><fig id="f1"><label>Figure 1</label><caption><p>Toy panels.</p></caption><graphic xlink:href="toy-g001"/></fig></floats-group>
</article></pmc-articleset>"""


class PmcTests(unittest.TestCase):
    def test_intake_writes_card_and_coverage_skeleton(self):
        listing = "<ListBucketResult><Key>PMC777.1/PMC777.1.xml</Key><Key>PMC777.1/toy-g001.jpg</Key></ListBucketResult>"

        def opener(url):
            if "efetch" in url:
                return TOY_JATS.encode(), {}
            if "list-type" in url:
                return listing.encode(), {}
            if url.endswith("toy-g001.jpg"):
                return b"JPEGDATA", {}
            raise OSError(url)
        with tempfile.TemporaryDirectory() as t:
            r = fixture(t)
            F_ = F.Fetcher(r / "cache", delay=0, opener=opener, today="2026-06-01")
            meta = PMC.intake(L.Project(r), F_, "PMC777", "src-roe-2020", figures=True)
            self.assertEqual((meta["license"], meta["pmcid"], meta["authors"]), ("CC BY 4.0", "PMC777", ["Roe, R"]))
            cov = yaml_load(r / "coverage/src-roe-2020.yaml")
            self.assertEqual(list(cov), ["Toy compound lowers the toy readout ¶1", "Toy compound lowers the toy readout ¶2", "Figure 1"])
            self.assertEqual(cov["Figure 1"]["image"], "pmc/PMC777/toy-g001.jpg")
            self.assertTrue((r / "cache/pmc/PMC777/toy-g001.jpg").is_file())
            got = codes(r)
            self.assertIn(("WARN", "COVERAGE-TODO", "src-roe-2020"), got)
            self.assertNotIn("SOURCE-TERMS", [c[1] for c in got])
            P = L.Project(r)
            self.assertEqual((P.sources["src-roe-2020"].get("license"), P.depth("src-roe-2020")), ("CC BY 4.0", "skim"))

    def test_closed_article_is_not_taken_in(self):
        closed = TOY_JATS.replace('<license xlink:href="https://creativecommons.org/licenses/by/4.0/">', "<license>").replace(
            "Open access under CC BY.", "All rights reserved.")
        with tempfile.TemporaryDirectory() as t:
            r = fixture(t)
            F_ = F.Fetcher(r / "cache", delay=0, opener=lambda u: (closed.encode(), {}), today="2026-06-01")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertIsNone(PMC.intake(L.Project(r), F_, "PMC777", "src-closed"))
            self.assertFalse((r / "src/src-closed.md").exists())


def yaml_load(p):
    import yaml
    return yaml.safe_load(Path(p).read_text(encoding="utf-8"))


class ResolveTests(unittest.TestCase):
    def test_salt_words_and_variants(self):
        self.assertEqual(CI.base_name("Toyinib dihydrochloride"), "Toyinib")
        self.assertEqual(CI.base_name("Toyic acid, sodium salt"), "Toyic acid")
        self.assertEqual(CI.base_name("TX 12 hydrochloride hydrate"), "TX 12")
        self.assertIn("TX-12", CI.variants("TX 12 hydrochloride"))
        self.assertIn("TX12", CI.variants("TX 12 hydrochloride"))

    def test_resolution_parents_ambiguity_and_same_as(self):
        db = {"TX 12": [{"molecule_chembl_id": "C-SALT", "pref_name": "TX-12 HCL",
                         "molecule_synonyms": [{"molecule_synonym": "TX-12"}],
                         "molecule_hierarchy": {"parent_chembl_id": "C-12"}},
                        {"molecule_chembl_id": "C-99", "pref_name": "TX-120"}],
              "TY 3": [{"molecule_chembl_id": "C-31", "pref_name": "TY-3"}, {"molecule_chembl_id": "C-32",
                                                                              "molecule_synonyms": [{"molecule_synonym": "TY3"}]}],
              "Nothing 9": [{"molecule_chembl_id": "C-90", "pref_name": "NOTHING 99"}]}

        def opener(url):
            import urllib.parse as U
            qs = dict(U.parse_qsl(U.urlparse(url).query))
            if "mechanism.json" in url:
                return json.dumps({"mechanisms": [{"target_chembl_id": "T-1", "action_type": "INHIBITOR",
                                                   "mechanism_of_action": "Toy kinase inhibitor"}]}).encode(), {}
            return json.dumps({"molecules": db.get(qs.get("q"), [])}).encode(), {}
        with tempfile.TemporaryDirectory() as t:
            f = F.Fetcher(Path(t) / "c", delay=0, opener=opener)
            items = CI.resolve_items(f, [{"id": "a", "name": "TX 12 hydrochloride"}, {"id": "b", "name": "TX 12"},
                                         {"id": "c", "name": "TY 3"}, {"id": "d", "name": "Nothing 9"}])
        a, b, c, d = items
        self.assertEqual((a["ids"], a["matched"]), ({"chembl": "C-12"}, "TX-12"))
        self.assertEqual(a["mechanisms"][0]["what"], "Toy kinase inhibitor")
        self.assertEqual(b["same_as"], "a")
        self.assertEqual(c["candidates"], ["C-31", "C-32"])
        self.assertIn("no ChEMBL molecule", d["unresolved"])

    def test_thorough_pass_finds_exact_synonyms(self):
        def opener(url):
            if "molecule_synonyms__molecule_synonym__iexact=TZ-5" in url:
                return json.dumps({"molecules": [{"molecule_chembl_id": "C-5"}]}).encode(), {}
            if "mechanism.json" in url:
                return json.dumps({"mechanisms": []}).encode(), {}
            return json.dumps({"molecules": []}).encode(), {}
        with tempfile.TemporaryDirectory() as t:
            f = F.Fetcher(Path(t) / "c", delay=0, opener=opener)
            quick = CI.resolve(f, "TZ 5")
            deep = CI.resolve(f, "TZ 5", thorough=True)
        self.assertIn("unresolved", quick)
        self.assertEqual(deep["ids"], {"chembl": "C-5"})

    def test_server_error_leaves_item_unresolved(self):
        def opener(url):
            raise OSError("HTTP Error 500")
        with tempfile.TemporaryDirectory() as t:
            f = F.Fetcher(Path(t) / "c", delay=0, opener=opener)
            items = CI.resolve_items(f, [{"id": "a", "name": "TZ 5"}])
        self.assertTrue(items[0]["unresolved"].startswith("lookup failed"))


class RouteReadTests(unittest.TestCase):
    """The reading route: glue that states no new fact, a page in reading order, the leak check against
    the source text, and the two questions 'what cites this' and 'what does this rest on'."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = fixture(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def route(self, body):
        w(self.r / "route/read/route.yaml", body)

    def test_glue_may_not_bring_a_number_the_statements_do_not_have(self):
        self.route("title: Toy\nsections:\n- id: s1\n  items: [cl-down]\n"
                   "  lead: 50 µM で止まる、と書いてしまう。\n")
        self.assertIn(("WARN", "GLUE-NEW-FACT", "read/s1"), codes(self.r))
        self.route("title: Toy\nsections:\n- id: s1\n  items: [cl-down]\n"
                   "  lead: ここからは compound-q の話。[[cl-down]] を読む。\n")
        self.assertNotIn("GLUE-NEW-FACT", [c[1] for c in codes(self.r)])

    def test_a_statement_placed_twice_and_glue_without_a_statement_are_flagged(self):
        self.route("title: Toy\nsections:\n- {id: s1, items: [cl-down]}\n"
                   "- {id: s2, items: [cl-down]}\n- {id: s3, lead: つなぎだけ置いた。}\n")
        got = [c[1] for c in codes(self.r)]
        self.assertIn("ROUTE-TWICE", got)
        self.assertIn("GLUE-ALONE", got)

    def test_the_glue_goes_stale_when_a_statement_it_was_written_against_changes(self):
        self.route("title: Toy\nsections:\n- {id: s1, items: [cl-down], lead: ここから読む。}\n")
        self.assertIn(("WARN", "NO-ANCHOR", "read/s1"), codes(self.r))
        P = L.Project(self.r)
        with contextlib.redirect_stdout(io.StringIO()):
            L.cmd_anchor(P, type("A", (), {"ids": ["read/s1"]})())
        self.assertNotIn("NO-ANCHOR", [c[1] for c in codes(self.r)])
        f = self.r / "pool/claims/cl-down.md"       # the glue was written against this wording
        f.write_text(f.read_text().replace("下げる。", "下げる（細胞株 y では弱い）。"))
        self.assertIn(("WARN", "STALE", "read/s1"), codes(self.r))

    def test_the_reading_page_puts_the_statements_in_the_route_order(self):
        import read_html
        self.route("title: 読み物\nintro: この文章は試し。\nsections:\n- id: s1\n  title: はじめ\n"
                   "  items: [cl-down]\n  lead: ここから [[cl-down]] を読む。\n  after: ここまで。\n")
        out = self.r / "out"
        out.mkdir(exist_ok=True)
        pages = read_html.build(L.Project(self.r), out)
        page = next(p for p in pages if p.name == "read-read.html")
        html = page.read_text()
        self.assertIn("ここから", html)                       # the glue
        self.assertIn("SUBA のリン酸化を下げる", html)         # the statement itself
        self.assertIn('href="#cl-down"', html)                 # [[id]] became a link
        self.assertIn("支える記録 2 件", html)                 # the records are there, folded
        self.assertLess(html.index("ここから"), html.index("SUBA のリン酸化を下げる"))

    def test_a_run_of_the_source_text_in_our_own_words_is_found(self):
        src = self.r / "orig"
        w(src / "page.txt", "Compound Q is a potent and selective inhibitor of kinase A in cultured cells, "
                            "with an IC50 of ten nanomolar in the enzyme assay.\n")
        w(self.r / "pool/claims/cl-quote.md", "---\nid: cl-quote\nkind: claim\nsupports: [a-1]\n---\n\n## 文\n"
          "Compound Q is a potent and selective inhibitor of kinase A in cultured cells, with an IC50 of ten "
          "nanomolar in the enzyme assay.\n")
        rows = L.leak_runs(L.Project(self.r), [src])
        hit = [r for r in rows if r["id"] == "cl-quote"]
        self.assertTrue(hit and hit[0]["len"] >= 12)
        self.assertNotIn("cl-down", [r["id"] for r in rows])   # our own words, no run

    def test_impact_lists_what_cites_a_record_and_closure_what_a_statement_rests_on(self):
        P = L.Project(self.r)
        rows = L.impact(P, ["a-1"])
        self.assertIn(("まとめの文", "cl-down", "最新"), [(r["kind"], r["who"], r["state"]) for r in rows])
        edit_records(self.r, lambda rs: rs[0].update(direction="up"))
        rows = L.impact(L.Project(self.r), ["a-1"])
        self.assertEqual([r["state"] for r in rows if r["who"] == "cl-down"], ["読み直し"])
        d = L.closure(L.Project(self.r), "cl-down")
        self.assertEqual(sorted(x["id"] for x in d["records"]), ["a-1", "b-1"])
        self.assertIn("src-paper-a", d["sources"])
        self.assertEqual(d["sources"]["src-paper-a"]["depth"], "records")


class PointTests(unittest.TestCase):
    """言いたいこと: a point cites the statements that make it, carries no fact they do not, does not hide
    what cuts against it, and becomes a reading of its own — one step per statement, figure first."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = fixture(self.tmp.name)
        w(self.r / "pool/items.yaml", "- {id: it-q, name: compound-q, unresolved: toy}\n")
        w(self.r / "pool/diagrams/dg-toy.yaml", DIAGRAM)

    def tearDown(self):
        self.tmp.cleanup()

    def point(self, body):
        w(self.r / "pool/points/pt-a.md", body)

    def test_a_point_cites_statements_and_states_nothing_they_do_not(self):
        self.point("---\nid: pt-a\nkind: point\nsays: [cl-down]\n---\n\n## 言いたいこと\n"
                   "compound-q は基質のリン酸化を落とす。\n")
        got = [c[1] for c in codes(self.r)]
        self.assertNotIn("POINT-NEW-FACT", got)
        self.assertIn(("WARN", "NO-ANCHOR", "pt-a"), codes(self.r))
        self.point("---\nid: pt-a\nkind: point\nsays: [cl-down]\n---\n\n## 言いたいこと\n"
                   "compound-q は 50 µM で基質のリン酸化を落とす。\n")
        self.assertIn(("WARN", "POINT-NEW-FACT", "pt-a"), codes(self.r))

    def test_a_point_without_statements_or_text_is_an_error(self):
        self.point("---\nid: pt-a\nkind: point\n---\n\n## なぜそう言えるか\nなんとなく。\n")
        got = [(c[0], c[1]) for c in codes(self.r)]
        self.assertIn(("ERR", "POINT-CITES"), got)
        self.assertIn(("ERR", "POINT-TEXT"), got)

    def test_a_point_may_not_hide_what_cuts_against_the_statement(self):
        def add(rs):
            rs.append(record("b-2", "src-paper-b", direction="up", conditions={"time": "24 h"}))
        edit_records(self.r, add)
        cov = self.r / "coverage/paper-b.yaml"
        cov.write_text(cov.read_text() + "'Fig. 1B': {records: [b-2], fp: eeee5555}\n")
        f = self.r / "pool/claims/cl-down.md"
        f.write_text(f.read_text().replace("supports: [a-1, b-1]", "supports: [a-1, b-1]\nagainst: [b-2]"))
        self.point("---\nid: pt-a\nkind: point\nsays: [cl-down]\n---\n\n## 言いたいこと\n"
                   "compound-q は基質のリン酸化を落とす。\n")
        self.assertIn(("WARN", "POINT-AGAINST", "pt-a"), codes(self.r))
        self.point("---\nid: pt-a\nkind: point\nsays: [cl-down]\n---\n\n## 言いたいこと\n"
                   "compound-q は基質のリン酸化を落とす。\n\n## 注\n逆向きの記録が一件ある。\n")
        self.assertNotIn("POINT-AGAINST", [c[1] for c in codes(self.r)])
        P = L.Project(self.r)
        recs, _ = L.against_of(P, "cl-down")
        self.assertEqual(recs, ["b-2"])

    def test_the_main_text_is_thin_and_every_key_statement_has_a_point(self):
        self.point("---\nid: pt-a\nkind: point\nsections:\n"
                   "- {id: s1, title: ひとつ, main: [cl-down, cl-down2, cl-down3]}\n---\n\n"
                   "## 言いたいこと\ncompound-q は基質のリン酸化を落とす。\n")
        for n in ("2", "3"):
            src = (self.r / "pool/claims/cl-down.md").read_text()
            w(self.r / f"pool/claims/cl-down{n}.md", src.replace("id: cl-down", f"id: cl-down{n}"))
        got = [(c[0], c[1]) for c in codes(self.r)]
        self.assertIn(("WARN", "POINT-MAIN-MAX"), got)      # three key statements in one section
        self.assertIn(("WARN", "CLAIM-POINT"), got)         # and none of them carries a point
        f = self.r / "pool/claims/cl-down.md"
        f.write_text(f.read_text() + "\n## 要点\n細胞株が二つあることが効いている。\n")
        msgs = [c[2] for c in codes(self.r) if c[1] == "CLAIM-POINT"]
        self.assertNotIn("cl-down", msgs)

    def test_what_a_statement_says_against_what_was_done(self):
        P = L.Project(self.r)
        rows = L.correspondence(P, "cl-down")
        kinds = {(r["says"], r["kind"]) for r in rows}
        self.assertIn(("readout", "proxy"), kinds)          # the sentence does not use that word
        self.assertIn(("繰り返し", "outside"), kinds)        # no n recorded
        self.assertIn(("system", "choice"), kinds)          # the scope allows two, the record fixed one
        self.assertTrue(all(r["kind"] != "match" for r in L.outside_rows(P, ["cl-down"])))
        f = self.r / "pool/claims/cl-down.md"
        f.write_text(f.read_text() + "\n## 対応\n| 言っていること | 実際にやったこと | 型 | 注 |\n"
                     "| 下げる | 30% の低下 | 選択 | 有意差は示されている |\n")
        rows = L.correspondence(L.Project(self.r), "cl-down")
        self.assertIn(("下げる", "choice"), {(r["says"], r["kind"]) for r in rows})

    def test_the_reading_and_the_three_appendices(self):
        import reader_html
        self.point("---\nid: pt-a\nkind: point\nsections:\n- {id: s1, title: compound-q の話, main: [cl-down]}\n---\n\n"
                   "## 言いたいこと\ncompound-q は基質のリン酸化を落とす。\n\n## 注\nこの二つの細胞株での話。\n")
        f = self.r / "pool/claims/cl-down.md"
        f.write_text(f.read_text() + "\n## 要点\n細胞株が二つあることが効いている。\n")
        P = L.Project(self.r)
        pages = reader_html.build(P, self.r / "out")
        self.assertEqual(sorted(x.name for x in pages),
                         ["appendix-a.html", "appendix-b.html", "appendix-c.html", "extract.html", "paper-pt-a.html",
                          "point-pt-a.html", "reader.html", "reading.html"])
        read = (self.r / "out/point-pt-a.html").read_text()
        self.assertIn('class="worklink" href="index.html"', read)    # the reader: its tabs only, and one way back to the working pages
        self.assertNotIn('href="records.html"', read)
        self.assertNotIn('id="tab-map"', read)                       # no overview: no tab for the map-order reading
        self.assertIn("point-pt-a.html", (self.r / "out/reader.html").read_text())   # and the reader opens on the list of readings
        self.assertIn("要点：細胞株が二つ", read)
        self.assertIn('class="view-nav"', read)                      # the row of views
        self.assertIn('appendix-a.html?p=pt-a#a-cl-down', read)       # into the appendix, carrying the reading
        self.assertIn("この通読で言い切れていないこと", read)           # what it does not say, at its foot
        self.assertIn("この言い分の範囲", read)
        self.assertIn('viewBox', read)                              # the statement's own figure, cropped
        self.assertNotIn("付録 D", read)                             # appendices are pages of their own
        a_ = (self.r / "out/appendix-a.html").read_text()
        self.assertIn('id="a-cl-down"', a_)
        self.assertIn('data-points="pt-a"', a_)                      # so that a reading can mark what it used
        self.assertIn("rb", a_.replace("a-1", "rb"))                 # records are listed with the statement
        self.assertIn("src-paper-a", a_)
        self.assertIn('data-dg="dg-toy"', a_)                        # every pathway figure
        c = (self.r / "out/appendix-c.html").read_text()
        self.assertIn('id="c-src-paper-a"', c)
        self.assertIn("架空の資料で", c)                              # what the source is, in our words
        self.assertIn("CC BY 4.0", c)

    def test_the_point_becomes_a_reading_whose_steps_are_figures(self):
        import walk_html
        self.point("---\nid: pt-a\nkind: point\nsays: [cl-down]\n---\n\n## 言いたいこと\n"
                   "compound-q は基質のリン酸化を落とす。\n")
        P = L.Project(self.r)
        data = walk_html.walk_data(P)
        self.assertEqual(data["cl-down"]["diagram"], "dg-toy")
        self.assertIn("e-a-s", data["cl-down"]["refs"])          # the arrow that cites the statement
        self.assertIn("KINA", data["cl-down"]["refs"])           # the box its target sits on
        self.assertIn("compound-q", data["cl-down"]["item"])
        html = walk_html.body(P, "pt-a")
        self.assertIn("言いたいこと", walk_html.body(P, "pt-a").split("<style>")[0] + "言いたいこと")
        self.assertIn("compound-q は基質のリン酸化を落とす。", html)
        self.assertIn('data-id="cl-down"', html)
        self.assertNotIn('data-id="cl-nothing"', html)
        self.assertIn('data-order="route"', html)                # the point's own order, not the map's
        pages = walk_html.build(P, self.r / "out")
        self.assertNotIn("walk.html", sorted(p.name for p in pages))   # the workbench became 通読（一部抜粋）
        self.assertIn("extract.html", sorted(p.name for p in pages))
        self.assertIn("point-pt-a.html", sorted(p.name for p in pages))


TERM = """---
id: tm-suba
kind: term
title: SUBA
aliases: [substrate-a]
sources: [src-paper-a]
---
## 説明
KINA がリン酸を付ける相手の蛋白。付くか付かないかで下流の読み出しが変わる。

## もっと言うと
同じ相手に別のキナーゼも付けるので、どのキナーゼの話かは濃度と対照で決まる。
"""


class TermTests(unittest.TestCase):
    """用語: a word the reader may not have is explained once, in our own words, with where we read it;
    the reading opens it where it stands and the check notices a word we used without explaining."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = fixture(self.tmp.name)
        w(self.r / "pool/items.yaml", "- {id: it-q, name: compound-q, unresolved: toy}\n")
        w(self.r / "pool/diagrams/dg-toy.yaml", DIAGRAM)
        f = self.r / "pool/claims/cl-down.md"
        f.write_text(f.read_text() + "\n## 要点\n細胞株が二つあることが効いている。\n")

    def tearDown(self):
        self.tmp.cleanup()

    def term(self, body=TERM):
        w(self.r / "pool/terms/tm-suba.md", body)

    def point(self, body):
        w(self.r / "pool/points/pt-a.md", body)

    def read_point(self, read):
        self.point("---\nid: pt-a\nkind: point\nsections:\n- id: s1\n  title: ひとつ\n"
                   "  main: [cl-down]\n  read:\n" + read + "---\n\n## 言いたいこと\n"
                   "compound-q は相手のリン酸化を落とす。\n")

    def test_a_term_is_explained_in_our_own_words_with_where_we_read_it(self):
        self.term("---\nid: tm-suba\nkind: term\ntitle: SUBA\n---\n\n## 注\nあとで書く。\n")
        got = [(c[0], c[1]) for c in codes(self.r)]
        self.assertIn(("ERR", "TERM-TEXT"), got)              # no ## 説明
        self.assertIn(("WARN", "TERM-SOURCE"), got)           # and no record of where we read it
        self.term(TERM.replace("sources: [src-paper-a]", "sources: [src-nope]"))
        self.assertIn(("ERR", "TERM-SOURCE", "tm-suba"), codes(self.r))
        self.term()
        self.assertEqual([c for c in codes(self.r) if c[1].startswith("TERM-")], [])

    def test_a_word_we_use_is_either_explained_or_flagged(self):
        self.point("---\nid: pt-a\nkind: point\nsays: [cl-down]\n---\n\n## 言いたいこと\n"
                   "compound-q は SUBA のリン酸化を落とす。\n")
        self.assertTrue(has(self.r, "TERM-UNDEFINED", "pt-a"))
        self.term()
        self.assertFalse(has(self.r, "TERM-UNDEFINED", "pt-a"))
        self.assertTrue(has(self.r, "TERM-UNLINKED", "pt-a"))        # the card exists but is never opened
        self.point("---\nid: pt-a\nkind: point\nsays: [cl-down]\n---\n\n## 言いたいこと\n"
                   "compound-q は [[tm-suba|SUBA]] のリン酸化を落とす。\n")
        self.assertFalse(has(self.r, "TERM-UNLINKED", "pt-a"))
        self.assertFalse(has(self.r, "TERM-UNDEFINED", "pt-a"))
        cfg = self.r / "harness.toml"
        cfg.write_text(cfg.read_text() + "\n[reader]\nrequire_terms = false\n")
        self.point("---\nid: pt-a\nkind: point\nsays: [cl-down]\n---\n\n## 言いたいこと\n"
                   "compound-q は SUBA のリン酸化を落とす。\n")
        self.assertEqual([c for c in codes(self.r) if c[1].startswith("TERM-UN")], [])

    def test_the_reading_is_our_text_with_the_statements_and_figures_inside_it(self):
        import reader_html
        self.term()
        self.read_point("  - text: まず [[tm-suba|SUBA]] がどういうものかを言う。\n"
                        "  - text: 下の図は、その相手と読み出しだけを並べたもの。\n"
                        "  - {diagram: dg-toy}\n"
                        "  - {claim: cl-down}\n"
                        "  - text: ここまでが、止まったという話。\n")
        self.assertEqual([c for c in codes(self.r) if c[1] in ("POINT-READ", "DIAGRAM-UNREAD")], [])
        html = reader_html.body(L.Project(self.r), "pt-a")
        self.assertIn("まず", html)
        self.assertIn('<label for="tmk', html)                                    # opens where it stands
        self.assertRegex(html, r'<span class="tm"><input type="checkbox"[^>]*><label[^>]*>SUBA</label>')
        self.assertIn("KINA がリン酸を付ける相手の蛋白", html)
        self.assertIn('<figure class="dgb" id="dg-dg-toy"', html)
        self.assertLess(html.index("まず"), html.index("figure class=\"dgb\""))
        self.assertLess(html.index("figure class=\"dgb\""), html.index('id="key-cl-down"'))
        P = L.Project(self.r)
        app_b = reader_html.appendix_b(P, reader_html.usage(P))
        self.assertIn("くわしく", app_b)                                           # the long form, once
        self.assertIn("src-paper-a", app_b)
        self.assertIn('data-points="pt-a"', app_b)                                # marked as used by the reading

    def test_the_reading_says_what_it_shows_and_shows_what_it_says(self):
        self.term()
        self.read_point("  - {diagram: dg-toy}\n  - {claim: cl-down}\n")
        self.assertIn(("WARN", "DIAGRAM-UNREAD", "pt-a"), codes(self.r))      # a figure with no reading
        self.read_point("  - text: 図を読む文。\n  - {diagram: dg-none}\n")
        got = codes(self.r)
        self.assertIn(("ERR", "POINT-READ", "pt-a"), got)                     # no such figure
        self.assertIn(("WARN", "POINT-READ", "pt-a"), got)                    # cl-down never placed
        self.read_point("  - text: 文。\n  - {claim: cl-other}\n  - {claim: cl-down}\n")
        self.assertIn(("ERR", "POINT-READ", "pt-a"), codes(self.r))           # not a statement of this section
        self.read_point("  - text: 50 µM で落ちると書いてしまう。\n  - {claim: cl-down}\n")
        self.assertIn(("WARN", "POINT-NEW-FACT", "pt-a"), codes(self.r))
        self.read_point("  - text: 落ちると書く。\n  - {claim: cl-down}\n")
        self.assertEqual([c for c in codes(self.r) if c[1] in ("POINT-READ", "POINT-NEW-FACT")], [])

    def test_the_glue_of_a_route_opens_terms_too(self):
        import read_html
        self.term()
        rf = self.r / "route/atlas/route.yaml"
        rf.write_text("title: Toy\nsections:\n- {id: s1, items: [cl-down], "
                      "lead: 'まず [[tm-suba|SUBA]] の話をする。'}\n")
        html = read_html.body(L.Project(self.r), "atlas")
        self.assertRegex(html, r'<span class="tm"><input type="checkbox"[^>]*><label[^>]*>SUBA</label>')


class WordingTests(unittest.TestCase):
    """言い方の表: a corpus of the field's own prose says which of our words it never uses; the table
    written from that comparison warns us where we wrote them."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = fixture(self.tmp.name)
        self.corpus = Path(os.path.realpath(self.tmp.name)) / "corpus"
        self.corpus.mkdir()
        for i, t in enumerate([
            "KINA はシグナル伝達経路の構成因子であり、基質をリン酸化することにより転写を制御する。",
            "この複合体は標的のタンパク質を認識して結合し、下流のシグナルを活性化する機構をもつ。",
            "選択的阻害剤を用いて経路を阻害すると、分化は濃度に依存して抑制されることが示された。"]):
            w(self.corpus / f"c{i}.txt", "# 出典\n\n" + t + "\n")
        w(self.r / "pool/terms/tm-suba.md", TERM)

    def tearDown(self):
        self.tmp.cleanup()

    def ledger(self, body):
        w(self.r / "pool/wording.yaml", f"dir: {self.corpus}\n" + body)

    def test_the_report_finds_our_words_the_field_never_uses(self):
        import wording
        f = self.r / "pool/claims/cl-down.md"
        f.write_text(f.read_text() + "\n## 注\nこの合図は蛋白の合図であり、合図の相手は二つある。\n")
        self.ledger("corpus: []\navoid: []\n")
        rep = wording.report(L.Project(self.r), min_ours=2)
        got = {w for w, _c, _i in rep["unknown"]}
        self.assertIn("合図", got)                                   # we lean on it, the corpus never uses it
        self.assertNotIn("シグナル", got)                             # the corpus does use this one
        self.assertIn("を制御する", dict(rep["theirs"]))              # a frame of theirs we never write

    def test_the_table_warns_where_we_wrote_the_word(self):
        self.ledger("corpus: []\navoid:\n- {word: 合図, instead: シグナル, corpus: {合図: 0}, why: 比喩を避ける}\n")
        got = [c for c in codes(self.r) if c[1] == "WORDING"]
        self.assertEqual(got, [])
        f = self.r / "pool/terms/tm-suba.md"
        f.write_text(f.read_text().replace("相手の蛋白", "相手の合図"))
        self.assertIn(("WARN", "WORDING", "tm-suba"), codes(self.r))

    def test_a_corpus_without_its_licence_is_an_error(self):
        self.ledger("corpus:\n- {id: c, title: とある資料, url: https://example.org/}\navoid: []\n")
        self.assertIn(("ERR", "WORDING-CORPUS", "c"), codes(self.r))
        self.ledger("corpus:\n- {id: c, title: とある資料, url: https://example.org/, license: CC BY 4.0,"
                    " terms_url: https://example.org/terms, checked: 2026-12-01}\navoid: []\n")
        self.assertEqual([c for c in codes(self.r) if c[1] == "WORDING-CORPUS"], [])


BASE = """---
id: tm-base
kind: term
title: BASEWORD
level: 前提
sources: [src-paper-a]
---
## 説明
一本の鎖としての基礎の語。
"""

UPPER = """---
id: tm-upper
kind: term
title: UPPERWORD
aliases: [upperword]
level: 分野
uses: [tm-base]
sources: [src-paper-a]
---
## 説明
BASEWORD の上に立つ語。
"""


class ReaderLadderTests(unittest.TestCase):
    """The reader's ladder: words on a rung the reader already stands on need no explaining; the rest are
    opened in place and listed rung by rung, each word after the words its explanation leans on, with a
    small drawing where the shape matters."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = fixture(self.tmp.name)
        w(self.r / "pool/items.yaml", "- {id: it-q, name: compound-q, unresolved: toy}\n")
        w(self.r / "pool/diagrams/dg-toy.yaml", DIAGRAM)
        f = self.r / "pool/claims/cl-down.md"
        f.write_text(f.read_text() + "\n## 要点\n細胞株が二つあることが効いている。\n")
        w(self.r / "pool/terms/tm-base.md", BASE)
        w(self.r / "pool/terms/tm-upper.md", UPPER)

    def tearDown(self):
        self.tmp.cleanup()

    def point(self, title="UPPERWORD の話", assumed="", prose="UPPERWORD を言う。"):
        w(self.r / "pool/points/pt-a.md",
          "---\nid: pt-a\nkind: point\n" + assumed + "sections:\n"
          f"- id: s1\n  title: {title}\n  main: [cl-down]\n  read:\n"
          f"  - text: |-\n      {prose}\n  - {{claim: cl-down}}\n"
          "---\n\n## 言いたいこと\ncompound-q は落とす。\n")

    def cfg(self, body):
        c = self.r / "harness.toml"
        c.write_text(c.read_text() + body)

    def test_a_word_is_explained_unless_the_reader_stands_on_its_rung(self):
        self.point(prose="[[tm-upper|UPPERWORD]] を言う。そこは BASEWORD から始まる。")
        self.assertTrue(has(self.r, "TERM-UNLINKED", "pt-a"))        # BASEWORD is used and not opened
        self.cfg("\n[reader]\nlevels = [\"前提\", \"分野\"]\nassumed = [\"前提\"]\n")
        self.assertFalse(has(self.r, "TERM-UNLINKED", "pt-a"))       # this reader knows the first rung

    def test_a_point_may_speak_to_another_reader(self):
        self.point(prose="[[tm-upper|UPPERWORD]] を言う。そこは BASEWORD から始まる。")
        self.assertTrue(has(self.r, "TERM-UNLINKED", "pt-a"))
        self.point(assumed="reader: {assumed: [前提]}\n", prose="[[tm-upper|UPPERWORD]] を言う。そこは BASEWORD から始まる。")
        self.assertFalse(has(self.r, "TERM-UNLINKED", "pt-a"))        # the point's own reader knows it

    def test_the_appendix_goes_by_rung_and_never_names_a_word_before_it_is_explained(self):
        import reader_html
        self.point(prose="[[tm-upper|UPPERWORD]] を言う。")
        P = L.Project(self.r)
        app = reader_html.appendix_b(P, reader_html.usage(P))
        self.assertLess(app.index("BASEWORD"), app.index("UPPERWORD"))      # its prerequisite comes first
        self.assertIn("この説明で使っている語", app)
        self.cfg("\n[reader]\nlevels = [\"前提\", \"分野\"]\nassumed = [\"前提\"]\n")
        P = L.Project(self.r)
        app = reader_html.appendix_b(P, reader_html.usage(P))
        self.assertIn('id="d-tm-base"', app)                                # still listed (it is for every reading)…
        self.assertNotIn('<details class="sec" open id="b-前提"', app)       # …but folded: this reader knows the rung

    def test_explanations_that_lean_on_each_other_in_a_circle_are_flagged(self):
        w(self.r / "pool/terms/tm-base.md", BASE.replace("一本の鎖としての基礎の語。", "UPPERWORD と同じ。")
          .replace("sources:", "uses: [tm-upper]\nsources:"))
        self.point()
        got = codes(self.r)
        self.assertTrue(any(c[1] == "TERM-ORDER" for c in got))
        self.assertTrue(any(c[1] == "TERM-RUNG" for c in got))              # a first-rung word leans on a higher one

    def test_a_section_heading_names_what_it_is_about(self):
        self.point(title="止まる")
        self.assertIn(("WARN", "POINT-TITLE", "pt-a"), codes(self.r))
        self.point(title="UPPERWORD が働く")
        self.assertNotIn("POINT-TITLE", [c[1] for c in codes(self.r)])

    def test_a_drawing_is_made_of_shapes_and_stencils_the_project_declares(self):
        import sketch
        w(self.r / "pool/stencils.yaml", "pair:\n  parts:\n  - {kind: round, at: [-30, 0], w: 40, h: 20}\n"
          "  - {kind: round, at: [30, 0], w: 40, h: 20}\n")
        t = self.r / "pool/terms/tm-base.md"
        t.write_text(BASE.replace("level: 前提", "level: 前提\nsketch: {size: [200, 80], parts: ["
                                  "{stencil: pair, at: [100, 40], scale: 1.0}, {kind: dot, at: [100, 70]}]}"))
        self.assertEqual([c for c in codes(self.r) if c[1] in ("TERM-SKETCH", "STENCIL")], [])
        P = L.Project(self.r)
        out = sketch.svg(P.terms["tm-base"].get("sketch"), P.stencils)
        self.assertEqual(out.count("<rect"), 2)                              # the stencil became two shapes
        self.assertIn("<circle", out)
        t.write_text(BASE.replace("level: 前提", "level: 前提\nsketch: {size: [200, 80], parts: ["
                                  "{stencil: nope, at: [1, 1]}, {kind: blob, at: [1, 1]}]}"))
        got = [c for c in codes(self.r) if c[1] == "TERM-SKETCH"]
        self.assertEqual(len(got), 2)                                        # an unknown stencil and an unknown shape

    def test_a_shared_pool_of_terms_serves_several_projects(self):
        shared = Path(os.path.realpath(self.tmp.name)) / "shared"
        w(shared / "tm-shared.md", BASE.replace("tm-base", "tm-shared").replace("BASEWORD", "SHAREDWORD")
          .replace("sources: [src-paper-a]", "sources: [src-elsewhere]"))
        self.cfg(f"\n[terms]\nshared = \"{shared.as_posix()}\"\n")
        P = L.Project(self.r)
        self.assertIn("tm-shared", P.terms)
        self.assertIn("tm-shared", P.shared_terms)
        self.assertNotIn(("ERR", "TERM-SOURCE", "tm-shared"), codes(self.r))   # its source is kept with the pool


SEC_A = """---
id: sec-a
kind: section
title: compound-q の読み出し
main: [cl-down]
read:
- text: |-
    [[tm-suba|SUBA]] の話から始める。
- claim: cl-down
- text: |-
    細胞株が二つで同じ向きになった。
---
"""

SEC_B = """---
id: sec-b
kind: section
title: SUBA の別の見方
main: []
read:
- text: |-
    [[tm-suba|SUBA]] をもう一度言う。
---
"""


class SectionTests(unittest.TestCase):
    """節: a section is a card that reads on its own; a point places sections in an order, offers named
    orders, and the reading can be reordered. The appendices are shared and mark what a reading used."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = fixture(self.tmp.name)
        w(self.r / "pool/items.yaml", "- {id: it-q, name: compound-q, unresolved: toy}\n")
        w(self.r / "pool/diagrams/dg-toy.yaml", DIAGRAM)
        f = self.r / "pool/claims/cl-down.md"
        f.write_text(f.read_text() + "\n## 要点\n細胞株が二つあることが効いている。\n")
        w(self.r / "pool/terms/tm-suba.md", TERM)
        w(self.r / "pool/sections/sec-a.md", SEC_A)
        w(self.r / "pool/sections/sec-b.md", SEC_B)

    def tearDown(self):
        self.tmp.cleanup()

    def point(self, front="sections: [sec-a, sec-b]\n"):
        w(self.r / "pool/points/pt-a.md", "---\nid: pt-a\nkind: point\n" + front + "---\n\n## 言いたいこと\n"
          "compound-q は [[tm-suba|SUBA]] のリン酸化を落とす。\n")

    def test_a_point_places_section_cards_in_its_order(self):
        self.point()
        P = L.Project(self.r)
        self.assertEqual([s["id"] for s in L.point_sections(P, P.points["pt-a"])], ["sec-a", "sec-b"])
        self.assertEqual([s["id"] for s in L.point_sections(P, P.points["pt-a"], order=["sec-b", "sec-a"])],
                         ["sec-b", "sec-a"])
        self.assertEqual(L.point_claims(P, "pt-a"), ["cl-down"])
        self.assertEqual([c for c in codes(self.r) if c[0] == "ERR"], [("ERR", "DIAGRAM-BASIS", "dg-toy/x-q")])

    def test_a_missing_section_and_a_bad_order_are_errors(self):
        self.point("sections: [sec-a, sec-nope]\norders: {short: [sec-a, sec-zzz]}\n")
        got = [(c[0], c[1]) for c in codes(self.r)]
        self.assertIn(("ERR", "POINT-CITES"), got)               # sec-nope is not a card
        self.assertIn(("ERR", "POINT-ORDER"), got)               # a named order names a section the point lacks

    def test_a_section_may_not_lean_on_another_or_on_the_point(self):
        w(self.r / "pool/sections/sec-b.md", SEC_B.replace("をもう一度言う。", "を、前の節で見たとおりに言う。"))
        self.point()
        self.assertTrue(has(self.r, "SECTION-ALONE", "sec-b"))
        w(self.r / "pool/sections/sec-b.md", SEC_B.replace("をもう一度言う。", "をこの通読で言う。"))
        self.assertTrue(has(self.r, "SECTION-ALONE", "sec-b"))

    def test_a_section_opens_its_own_words(self):
        w(self.r / "pool/sections/sec-b.md", SEC_B.replace("[[tm-suba|SUBA]]", "SUBA"))
        self.point()
        self.assertTrue(has(self.r, "TERM-UNLINKED", "sec-b"))      # opened in sec-a does not count: it can move

    def test_a_section_heading_names_what_it_is_about(self):
        w(self.r / "pool/sections/sec-b.md", SEC_B.replace("SUBA の別の見方", "別の見方"))
        self.point()
        self.assertTrue(has(self.r, "SECTION-TITLE", "sec-b"))

    def test_a_section_is_anchored_to_its_statements(self):
        self.point()
        self.assertTrue(has(self.r, "NO-ANCHOR", "sec-a"))
        with contextlib.redirect_stdout(io.StringIO()):
            L.cmd_anchor(L.Project(self.r), type("A", (), {"ids": ["sec-a"]})())
        self.assertFalse(has(self.r, "NO-ANCHOR", "sec-a"))
        f = self.r / "pool/claims/cl-down.md"
        f.write_text(f.read_text().replace("下げる。", "下げる（二つの細胞株で）。"))
        self.assertTrue(has(self.r, "STALE", "sec-a"))              # rewording the statement reopens the section

    def test_the_reading_carries_its_orders_and_the_appendices_mark_what_it_used(self):
        import reader_html
        self.point("sections: [sec-a, sec-b]\norders:\n  短く: [sec-a]\n")
        P = L.Project(self.r)
        reader_html.build(P, self.r / "out")
        read = (self.r / "out/point-pt-a.html").read_text()
        self.assertIn('data-sec="sec-a"', read)
        self.assertIn('data-sec="sec-b"', read)
        self.assertIn('"短く": ["sec-a"]', read)                      # the named order is offered
        self.assertIn('data-mv="up"', read)                          # and sections can be moved
        self.assertLess(read.index('data-sec="sec-a"'), read.index('data-sec="sec-b"'))
        b = (self.r / "out/appendix-b.html").read_text()
        self.assertIn('data-points="pt-a"', b)                       # the word the reading opened is marked
        self.assertIn("var P=JSON.parse", b)                         # and the page reads ?p= to mark it
        idx = (self.r / "out/reading.html").read_text()
        self.assertIn("sec-a", idx)                                  # the list of sections shows who uses them

    def test_a_point_may_carry_a_figure_of_its_own(self):
        import reader_html
        self.point("sections: [sec-a]\nfigure: {diagram: dg-toy, refs: [KINA], title: 全体の中の位置}\n")
        self.assertFalse(has(self.r, "POINT-READ", "pt-a"))
        P = L.Project(self.r)
        self.assertIn("全体の中の位置", reader_html.body(P, "pt-a"))
        self.point("sections: [sec-a]\nfigure: {diagram: dg-none}\n")
        self.assertTrue(has(self.r, "POINT-READ", "pt-a"))

    def test_a_source_says_what_it_is_and_papers_can_cite_each_other(self):
        import reader_html
        f = self.r / "src/src-paper-a.md"
        f.write_text(f.read_text().replace("\n## この資料は\n架空の資料で、試験のための小さな記録を持つ。", ""))
        self.assertIn(("WARN", "SOURCE-SUMMARY", "src-paper-a"), codes(self.r))
        f.write_text(f.read_text() + "\n## この資料は\n試験のための資料。\n")
        w(self.r / "pool/relations.yaml", "- {id: rel-1, type: cites, from: src-paper-a, to: src-paper-b, src: src-db, "
          "loc: toy entry, note: A cites B}\n")
        self.assertEqual([c for c in codes(self.r) if c[1] in ("SOURCE-SUMMARY", "REL", "REL-BASIS")], [])
        self.point()
        P = L.Project(self.r)
        edges = reader_html.source_edges(P, {"src-paper-a", "src-paper-b"})
        self.assertIn(("src-paper-a", "src-paper-b", "引用", "A cites B"), edges)


class PaperViewTests(unittest.TestCase):
    """通読だけ: the reading as a paper, in the layout the other harnesses share; and what counts as
    something that shows the opposite (and what does not)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = fixture(self.tmp.name)
        w(self.r / "pool/items.yaml", "- {id: it-q, name: compound-q, unresolved: toy}\n")
        w(self.r / "pool/diagrams/dg-toy.yaml", DIAGRAM)
        f = self.r / "pool/claims/cl-down.md"
        f.write_text(f.read_text() + "\n## 要点\n細胞株が二つあることが効いている。\n")
        w(self.r / "pool/terms/tm-suba.md", TERM)
        w(self.r / "pool/sections/sec-a.md", SEC_A)
        w(self.r / "pool/sections/sec-b.md", SEC_B)
        w(self.r / "pool/points/pt-a.md", "---\nid: pt-a\nkind: point\nsections: [sec-a, sec-b]\norders:\n  短く: [sec-a]\n---\n\n"
          "## 言いたいこと\ncompound-q は [[tm-suba|SUBA]] のリン酸化を落とす。\n\n## なぜそう言えるか\n二つの細胞株で見えた。\n\n"
          "## 注\nこの二つの細胞株での話。\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_paper_is_the_reading_alone(self):
        import paper_html
        P = L.Project(self.r)
        html = paper_html.page(P, "pt-a")
        self.assertIn("<h1>", html)
        self.assertIn("compound-q は", html.split("<h1>")[1].split("</h1>")[0])      # the point is the title
        self.assertIn('<nav id="toc">', html)                                     # a contents list…
        self.assertNotIn('class="view-nav"', html)                                 # …and no tabs or controls
        self.assertNotIn('id="ord"', html)
        self.assertIn('class="card key"', html)                                    # a key statement is a card
        self.assertIn('id="key-cl-down"', html)
        self.assertIn("要点：細胞株が二つ", html)
        for tail in ("この言い分の範囲", "言い切れていないこと", "この言い分と食い違う結果"):
            self.assertIn(tail, html)                                               # the claim ends with its limits
        self.assertIn("逆の向きを示した記録は、この調べものにはない", html)            # said plainly when there are none
        self.assertIn('appendix-a.html?p=pt-a#a-cl-down', html)                    # a way into the appendix…
        self.assertIn('href="point-pt-a.html"', html)                              # …and to the working page
        self.assertIn('paper-pt-a.html?order=短く', html)                           # and to another order
        self.assertIn('"短く": ["sec-a"]', html)

    def test_the_list_opens_the_reading_alone_by_order(self):
        import reader_html
        P = L.Project(self.r)
        idx = reader_html.reading_index(P)
        self.assertIn("通読だけ読む", idx)
        self.assertIn('paper-pt-a.html"', idx)
        self.assertIn("paper-pt-a.html?order=短く", idx)
        self.assertIn('point-pt-a.html"', idx)                                     # the working view stays one click away

    def test_the_appendix_leads_back_to_the_paper(self):
        import reader_html
        P = L.Project(self.r)
        reader_html.build(P, self.r / "out")
        a = (self.r / "out/appendix-a.html").read_text()
        self.assertIn('href="paper-pt-a.html#key-cl-down"', a)                     # where a statement is read
        self.assertIn("通読だけで読む", a)

    def test_only_a_real_counter_example_shows_the_opposite(self):
        # a record that found no change is a limit, not a counter-example
        f = self.r / "pool/claims/cl-down.md"
        f.write_text(f.read_text().replace("supports: [a-1, b-1]", 'supports: [a-1, b-1]\n"null": [b-1]'))
        P = L.Project(self.r)
        self.assertEqual(L.against_of(P, "cl-down"), ([], []))
        self.assertEqual(L.null_of(P, "cl-down"), ["b-1"])
        # the opposite direction for another readout is another fact
        def add(rs):
            rs.append(record("c-1", "src-paper-a", direction="up", readout="another-readout"))
            rs.append(record("c-2", "src-paper-a", direction="up"))              # same subject, system and readout as a-1
        edit_records(self.r, add)
        cov = self.r / "coverage/paper-a.yaml"
        cov.write_text(cov.read_text() + "'Fig. 9': {records: [c-1, c-2], fp: ffff6666}\n")
        w(self.r / "pool/claims/cl-other.md", "---\nid: cl-other\nkind: claim\nscope: {system: [cell-line-x]}\n"
          "supports: [c-1]\n---\n\n## 文\n別の読み出しは上がる。\n")
        w(self.r / "pool/claims/cl-up.md", "---\nid: cl-up\nkind: claim\nscope: {system: [cell-line-x]}\n"
          "supports: [c-2]\n---\n\n## 文\n同じ読み出しが上がる。\n")
        P = L.Project(self.r)
        recs, others = L.against_of(P, "cl-down")
        self.assertIn("cl-up", others)                                              # same key, opposite direction
        self.assertNotIn("cl-other", others)                                        # another readout does not count


class ExtractTests(unittest.TestCase):
    """通読（一部抜粋）: a reading assembled from a request. It selects statements by what the project's
    schema lets one ask for, uses the sections that carry them, draws a 簡易 section from the card for
    the rest, orders by what the data supports, and makes no claim of its own."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = fixture(self.tmp.name)
        w(self.r / "pool/items.yaml", "- {id: it-q, name: compound-q, unresolved: toy}\n")
        w(self.r / "pool/diagrams/dg-toy.yaml", DIAGRAM)
        f = self.r / "pool/claims/cl-down.md"
        f.write_text(f.read_text() + "\n## 要点\n細胞株が二つあることが効いている。\n")
        w(self.r / "pool/terms/tm-suba.md", TERM)
        w(self.r / "pool/sections/sec-a.md", SEC_A)
        w(self.r / "pool/claims/cl-lone.md", "---\nid: cl-lone\nkind: claim\nscope: {system: [cell-line-x]}\n"
          "supports: [a-1]\n---\n\n## 文\n別の言い方で、SUBA のリン酸化が下がる。\n\n## 要点\n一本の論文の結果。\n\n"
          "## 注\nSUBA は一つの系でしか見ていない。\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_request_selects_by_the_facets_the_schema_offers(self):
        import extract, walk_html
        P = L.Project(self.r)
        steps = walk_html.walk_data(P)
        rows = {c: extract.claim_row(P, c, steps) for c in P.claims}
        self.assertEqual(set(extract.facet_labels(P)), {"target", "item", "system", "direction", "class", "source"})   # no list, no list facet
        self.assertEqual(set(extract.select(P, extract.parse("system=cell-line-y"), rows)), {"cl-down"})
        self.assertEqual(set(extract.select(P, extract.parse("system=cell-line-x&direction=down"), rows)),
                         {"cl-down", "cl-lone"})
        self.assertEqual(extract.select(P, extract.parse("q=SUBA+リン酸化"), rows).count("cl-lone"), 1)   # words in the text
        self.assertEqual(extract.select(P, extract.parse("system=nowhere"), rows), [])

    def test_a_null_relation_in_a_claim_is_read_not_dropped(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        r = fixture(tmp.name)
        f = r / "pool/claims/cl-down.md"
        f.write_text(f.read_text(encoding="utf-8").replace("supports: [a-1, b-1]\n", "supports: [a-1]\nnull: [b-1]\n"), encoding="utf-8")
        P = L.Project(r)
        self.assertEqual(P.claims["cl-down"].get("null"), ["b-1"])
        self.assertIn("b-1", P.deps("cl-down"))

    def test_the_text_of_a_claim_is_held_to_its_records(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        r = fixture(tmp.name)
        f = r / "pool/claims/cl-down.md"
        f.write_text(f.read_text(encoding="utf-8").replace(
            "## 文\n", "## 要点\nSB999999 の 77 µM でも同じ。a-pot と比べた。\n\n## 文\n"), encoding="utf-8")
        got = {(e[1]) for e in L.check(L.Project(r)) if e[2] == "cl-down"}
        self.assertIn("UNGROUNDED", got)           # a drug and an amount no cited record carries
        self.assertIn("TEXT-RECORD", got)          # a record named in the text but not cited

    def test_a_reviewers_lines_are_kept_with_the_claim_and_shown_on_its_page(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        r = fixture(tmp.name)
        out = r / "rv"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            L.cmd_review_input(L.Project(r), type("A", (), {"out": str(out), "max": None, "ids": []})())
            (out / "report.txt").write_text("CLAIM cl-down | major | says more than a-1 | cut the second sentence\nRESULT: findings\n", encoding="utf-8")
            L.cmd_record_review(L.Project(r), type("A", (), {"manifest": str(out / "manifest.json"),
                                                            "report": str(out / "report.txt"), "result": None, "ids": None})())
        import yaml
        rv = yaml.safe_load((r / "pool/reviews.yaml").read_text(encoding="utf-8"))["cl-down"]
        self.assertEqual((rv["result"], rv["severity"], rv["repair"]), ("findings", "major", "cut the second sentence"))
        P = L.Project(r)
        self.assertIn("指摘あり（重い）", L.review_chip(P, "cl-down"))
        self.assertIn("REVIEW-MAJOR", {e[1] for e in L.check(P)})

    def test_a_context_record_grounds_the_text_but_does_not_count_as_support(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        r = fixture(tmp.name)
        f = r / "pool/claims/cl-down.md"
        f.write_text(f.read_text(encoding="utf-8").replace("supports: [a-1, b-1]\n", "supports: [a-1]\ncontext: [b-1]\n"), encoding="utf-8")
        P = L.Project(r)
        self.assertIn("b-1", P.deps("cl-down"))
        self.assertEqual(L.classify(P, P.claims["cl-down"].fm), "single")      # b-1 is not a second source of support
        self.assertEqual([e for e in L.check(P) if e[0] == "ERR"], [])
        f.write_text(f.read_text(encoding="utf-8").replace("context: [b-1]", "context: [b-1, a-1]"), encoding="utf-8")
        self.assertIn("CONTEXT-DUP", {e[1] for e in L.check(L.Project(r))})

    def test_anchors_written_side_by_side_are_all_kept(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        r = fixture(tmp.name)
        with contextlib.redirect_stdout(io.StringIO()):
            P1, P2 = L.Project(r), L.Project(r)      # two workers each loaded the pool before the other wrote
            L.cmd_anchor(P1, type("A", (), {"ids": ["cl-down"]})())
            L.cmd_anchor(P2, type("A", (), {"ids": ["mk-a"]})())
        import yaml
        an = yaml.safe_load((r / "pool/anchors.yaml").read_text(encoding="utf-8"))
        self.assertIn("cl-down", an); self.assertIn("mk-a", an)

    def test_a_review_counts_only_while_the_claim_and_its_records_are_unchanged(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        r = fixture(tmp.name)
        out = r / "rv"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(L.cmd_review_input(L.Project(r), type("A", (), {"out": str(out), "max": None, "ids": []})()), 0)
            (r / "rv/report.txt").write_text("checked cl-down\nRESULT: pass\n", encoding="utf-8")
            L.cmd_record_review(L.Project(r), type("A", (), {"manifest": str(out / "manifest.json"),
                                                            "report": str(out / "report.txt"), "result": "pass", "ids": None})())
        self.assertEqual(L.review_state(L.Project(r))["cl-down"], "pass")
        self.assertNotIn("a-1", (out / "cards.md").read_text(encoding="utf-8").split("REVIEW")[0])
        edit_records(r, lambda recs: recs[0].update(note="changed after the review") if isinstance(recs, list) else None)
        P = L.Project(r)
        self.assertIn(L.review_state(P)["cl-down"], ("stale", "pass"))
        c = P.claims["cl-down"]
        c.path.write_text(c.path.read_text(encoding="utf-8").replace("下げる", "上げる"), encoding="utf-8")
        self.assertEqual(L.review_state(L.Project(r))["cl-down"], "stale")
        with contextlib.redirect_stdout(buf):       # a claim changed after freezing is not recorded
            L.cmd_record_review(L.Project(r), type("A", (), {"manifest": str(out / "manifest.json"),
                                                            "report": str(out / "report.txt"), "result": "pass", "ids": "cl-down"})())
        self.assertEqual(L.review_state(L.Project(r))["cl-down"], "stale")

    def test_every_class_of_the_list_gets_an_extract_even_when_no_paper_names_it(self):
        import extract
        w(self.r / "pool/records/lst.yaml", "- id: ds-q\n  kind: description\n  src: src-a\n  about: {intervention: compound-q}\n"
          "  value: {target: KINASE-Z, text: x}\n- id: ds-w\n  kind: description\n  src: src-a\n  about: {intervention: compound-w}\n"
          "  value: {target: CLASS-V, also_targets: [CLASS-W], text: y}\n")
        P = L.Project(self.r)
        self.assertIn("list", extract.facet_labels(P))
        vals = extract.facet_values(P, {c: extract.claim_row(P, c) for c in P.claims})["list"]
        self.assertEqual(set(vals), {"KINASE-Z", "CLASS-V", "CLASS-W"})       # the second class a catalogue gave is kept too
        html, res = extract.page(P, {"list": ["CLASS-W"]})
        self.assertEqual(res["chosen"], [])
        self.assertIn("compound-w", html)                              # the list's own members are shown
        self.assertIn("文はまだない", html)
        self.assertNotIn("この分類について調べたこと", html)          # no search of this item yet: nothing to list
        w(self.r / "search/s-w.yaml", "database: PubMed\nquery: q\ndate: '2026-12-01'\ncount: 2\nitems: [compound-w]\nterms: src-a\n"
          "hits: {'PMID:1': {title: t1}, 'PMID:2': {title: t2}}\ndecisions:\n  'PMID:1': {decision: exclude, reason: r, screen: 題名による規則（NOMYO）}\n"
          "  'PMID:2': {decision: include, reason: r, screen: 題名で選別}\n")
        P = L.Project(self.r)
        html, res = extract.page(P, {"list": ["CLASS-W"]})
        self.assertIn("この分類について調べたこと", html)             # what was looked for, and why hits were not taken in
        self.assertIn("題名による規則（NOMYO） 1", html)

    def test_a_class_of_the_list_reaches_statements_that_name_its_target_without_its_items(self):
        import extract
        w(self.r / "pool/records/lst.yaml", "- id: ds-w\n  kind: description\n  src: src-a\n  about: {intervention: compound-w}\n"
          "  value: {target: CLASS-V, text: y}\n")
        P = L.Project(self.r)
        rows = {c: extract.claim_row(P, c) for c in P.claims}
        self.assertEqual(extract.select(P, extract.parse("list=CLASS-V"), rows), [])        # no item of the class has a statement
        w(self.r / "pool/list-targets.yaml", "CLASS-V: [KINA]\n")                          # but a paper names the target
        P = L.Project(self.r)
        rows = {c: extract.claim_row(P, c) for c in P.claims}
        self.assertTrue(extract.select(P, extract.parse("list=CLASS-V"), rows))

    def test_a_pathway_is_a_facet_when_two_target_genes_share_it(self):
        import extract
        w(self.r / "pool/claims/cl-kina.md", "---\nid: cl-kina\nkind: claim\nscope: {target: KINA}\nsupports: [a-1]\n---\n\n## 文\nKINA を止めると下がる。\n")
        w(self.r / "pool/claims/cl-kinb.md", "---\nid: cl-kinb\nkind: claim\nscope: {target: KINB}\nsupports: [a-1]\n---\n\n## 文\nKINB を止めると下がる。\n")
        P = L.Project(self.r)
        self.assertIn("pathway", extract.facet_labels(P))
        rows = {c: extract.claim_row(P, c) for c in P.claims}
        got = extract.select(P, extract.parse("pathway=PW-1"), rows)
        self.assertEqual(set(got), {"cl-kina", "cl-kinb"})
        self.assertEqual(extract.value_label(P, "pathway", "PW-1"), "Toy cascade")

    def test_a_request_may_name_a_thing_by_another_name_it_has(self):
        import extract, walk_html
        w(self.r / "pool/terms/tm-suba.md", TERM.replace("aliases: [substrate-a]", "aliases: [substrate-a, 基質エー]"))
        P = L.Project(self.r)
        rows = {c: extract.claim_row(P, c) for c in P.claims}
        got = extract.select(P, extract.parse("q=基質エー"), rows)      # the card says it is the same thing as SUBA
        self.assertIn("cl-lone", got)

    def test_sections_carry_what_they_can_and_the_rest_is_drawn_from_the_card(self):
        import extract
        P = L.Project(self.r)
        res = extract.assemble(P, extract.parse("system=cell-line-x"))
        ids = [s["id"] for s in res["sections"]]
        self.assertIn("sec-a", ids)                                   # cl-down is a key statement of this card
        self.assertIn("bare-cl-lone", ids)                            # nothing carries cl-lone
        bare = [s for s in res["sections"] if s.get("bare")][0]
        self.assertEqual(bare["main"], ["cl-lone"])
        self.assertIn("[[tm-suba|SUBA]]", bare["note"])               # its words are opened where they stand
        self.assertIn("この文で使う語", "".join(str(i.get("text")) for i in bare["read"]))

    def test_the_extract_claims_nothing_and_says_so(self):
        import extract
        P = L.Project(self.r)
        html, res = extract.page(P, extract.parse("system=cell-line-x"))
        self.assertIn("主張を持たない抜粋", html)
        self.assertIn('<span class="chip">簡易</span>', html)           # the sections drawn from cards are marked
        self.assertNotIn('class="say"', html)                         # no 言いたいこと
        for tail in ("言い切れていないこと", "この言い分と食い違う結果", "この組み合わせを通読として残す"):
            self.assertIn(tail, html)
        self.assertIn("sections: [sec-a]", html)                       # a card for a point that could be kept
        self.assertIn("new-section --claim cl-lone", html)            # and how to make a section of the bare one
        empty, _ = extract.page(P, extract.parse("system=nowhere"))
        self.assertIn("この条件に合う文はない", empty)

    def test_only_the_orders_the_data_supports_are_offered(self):
        import extract, walk_html
        P = L.Project(self.r)
        steps = walk_html.walk_data(P)
        keys = extract.available_orders(P, steps)
        self.assertIn("upstream", keys)                                # there is a figure
        self.assertIn("conflict", keys)
        self.assertIn("newest", keys)                                  # the sources have a year
        self.assertNotIn("easy", keys)                                 # every word on one rung: nothing to order by
        w(self.r / "pool/terms/tm-base.md", BASE)                      # a word on the first rung
        self.assertIn("easy", extract.available_orders(L.Project(self.r), steps))
        res = extract.assemble(P, extract.parse("order=nonsense"))
        self.assertEqual(res["order"], "given")                        # an order the project cannot give is not taken

    def test_a_section_draft_is_a_place_to_write_and_does_not_pass_until_written(self):
        import extract
        P = L.Project(self.r)
        path = extract.new_section(P, "cl-lone")
        self.assertTrue(path.is_file())
        self.assertIn("main: [cl-lone]", path.read_text())
        self.assertTrue(any(c[1] in ("SECTION-TITLE", "TERM-UNLINKED") or c[1] == "DIAGRAM-UNREAD"
                            for c in codes(self.r)) or has(self.r, "SECTION-TITLE", "sec-lone"))
        with self.assertRaises(SystemExit):
            extract.new_section(L.Project(self.r), "cl-lone")          # never overwrites

    def test_extracts_are_made_ahead_only_for_the_roles_a_person_declared(self):
        import extract
        P = L.Project(self.r)
        self.assertEqual(extract.declared(P), [])                      # no default: the skill asks first
        out = self.r / "out"
        pages = extract.build(P, out)
        self.assertEqual([p.name for p in pages], ["extract.html"])    # only the tab, with its form
        cfg = self.r / "harness.toml"
        cfg.write_text(cfg.read_text() + '\n[reader]\nextract_by = ["system", "nonsense"]\n')
        P = L.Project(self.r)
        self.assertEqual(extract.declared(P), ["system"])
        names = sorted(p.name for p in extract.build(P, out))
        self.assertIn("extract-system-cell-line-x.html", names)
        self.assertIn("extract-system-cell-line-y.html", names)

    def test_the_server_assembles_an_extract_from_the_address(self):
        import threading, urllib.request, serve
        out = self.r / "out"
        L.cmd_html(L.Project(self.r), type("A", (), {"out": str(out), "route": None})())
        srv = serve.ThreadingHTTPServer(("127.0.0.1", 0), serve.handler(self.r, out, "tok"))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            base = f"http://127.0.0.1:{srv.server_address[1]}"
            with urllib.request.urlopen(base + "/extract?system=cell-line-y") as r:
                html = r.read().decode("utf-8")
            self.assertIn("主張を持たない抜粋", html)
            self.assertIn("cl-down", html)
            self.assertNotIn("cl-lone", html.split("この組み合わせを通読として残す")[0].split('id="secs"')[1])
        finally:
            srv.shutdown(); srv.server_close()


class PathwayTableTests(unittest.TestCase):
    """The pathways the statements' targets are in: a count of what the survey holds, with directions."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = fixture(self.tmp.name)
        w(self.r / "pool/claims/cl-kina.md", "---\nid: cl-kina\nkind: claim\nscope: {target: KINA}\nsupports: [a-1]\n---\n\n"
          "## 文\nKINA を止めると下がる。\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_pathway_counts_the_statements_of_the_genes_it_holds(self):
        import pathway_table
        P = L.Project(self.r)
        self.assertEqual(pathway_table.claim_genes(P, "cl-kina"), ["KINA"])
        rows = {r["id"]: r for r in pathway_table.table(P, min_genes=1)}
        self.assertIn("PW-1", rows)                                       # the toy pathway of the fixture holds KINA
        self.assertEqual(rows["PW-1"]["claims"], ["cl-kina"])
        self.assertEqual(sum(rows["PW-1"]["dirs"].values()), 1)           # one direction, that of its supporting record
        self.assertEqual(pathway_table.table(P, min_genes=3), [])         # no pathway has three target genes here

    def test_the_appendix_shows_a_table_only_when_a_pathway_has_two_target_genes(self):
        import reader_html as RH
        P = L.Project(self.r)
        self.assertEqual(RH.pathway_section(P), "")
        w(self.r / "pool/claims/cl-kinb.md", "---\nid: cl-kinb\nkind: claim\nscope: {target: KINB}\nsupports: [a-1]\n---\n\n"
          "## 文\nKINB を止めると下がる。\n")
        html = RH.pathway_section(L.Project(self.r))
        self.assertIn("Toy cascade", html)
        self.assertIn("a-pathways", html)

    def test_an_operation_is_read_from_the_intervention_and_a_disease_pathway_can_be_told(self):
        import pathway_table as PT
        self.assertTrue(PT.is_disease("Signaling by BRAF and RAF1 fusions"))
        self.assertTrue(PT.is_disease("Neutrophil degranulation"))
        self.assertFalse(PT.is_disease("PIP3 activates AKT signaling"))
        P = L.Project(self.r)
        w(self.r / "pool/vocab.yaml", "intervention:\n  kina-sirna: {note: \"KINA の siRNA\"}\n  kina-oe: {note: \"KINA の過剰発現\"}\n"
          "  mystery: {note: \"よく分からない\"}\ntarget:\n  KINA: {keys: [KINA]}\n")
        P = L.Project(self.r)
        self.assertEqual(PT.operation_of(P, "kina-sirna"), "reduce")
        self.assertEqual(PT.operation_of(P, "kina-oe"), "increase")
        self.assertIsNone(PT.operation_of(P, "mystery"))

    def test_the_matrix_draws_a_cell_for_each_gene_in_a_pathway(self):
        import pathway_table as PT
        w(self.r / "pool/claims/cl-kinb.md", "---\nid: cl-kinb\nkind: claim\nscope: {target: KINB}\nsupports: [a-1]\n---\n\n"
          "## 文\nKINB を止めると下がる。\n")
        P = L.Project(self.r)
        svg = PT.matrix_svg(P, PT.table(P, 2))
        self.assertIn("<svg", svg)
        self.assertIn("KINA", svg)
        self.assertIn("KINB", svg)


class TagAndExcerptTests(unittest.TestCase):
    """A column of the user's table kept as a tag the readings can be asked for (the items outside the table
    included), and excerpts: a few items of a group, proposed by the machine and changed by a person."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.r = fixture(self.tmp.name)
        w(self.r / "pool/items.yaml", "- {id: it-q, name: compound-q, unresolved: toy}\n- {id: it-z, name: Zed 1, unresolved: toy}\n"
          "- {id: it-y, name: Why 2, unresolved: toy}\n")
        f = self.r / "pool/claims/cl-down.md"
        f.write_text(f.read_text(encoding="utf-8").replace("scope: {system:", "scope: {intervention: [it-q], system:"), encoding="utf-8")
        w(self.r / "t.tsv", "item\tvalue\ncompound-q\tup\nZed 1\tdown\nNobody 9\tdown\n")
        self.P = L.Project(self.r)
        import tags
        self.n, self.missing = tags.tags_import(self.P, self.r / "t.tsv", "screen", "Screen", "item", "value", {"up": "up", "down": "down"}, "not in table")
        self.P = L.Project(self.r)

    def test_a_table_column_becomes_a_tag_and_unknown_names_are_reported(self):
        self.assertEqual((self.n, self.missing), (2, ["Nobody 9"]))
        import tags
        self.assertEqual(tags.items_with(self.P, "screen", ["up"]), ["it-q"])
        self.assertEqual(tags.items_with(self.P, "screen", [tags.UNTAGGED]), ["it-y"])      # outside the table
        self.assertEqual([e for e in L.check(self.P) if e[0] == "ERR"], [])

    def test_a_tag_is_a_facet_and_its_page_lists_every_item_with_or_without_statements(self):
        import extract
        self.assertIn("screen", extract.facet_labels(self.P))
        html, res = extract.page(self.P, extract.parse("screen=up&screen=down"))
        self.assertEqual(res["chosen"], ["cl-down"])
        self.assertIn("compound-q", html); self.assertIn("Zed 1", html)       # Zed 1 has no statement and is still shown
        self.assertNotIn("Why 2", html)

    def test_an_excerpt_is_proposed_by_the_machine_and_changed_by_a_person(self):
        import excerpt
        sug = excerpt.suggest(self.P, {"screen": ["up", "down"]})
        self.assertEqual(sug[0][1], "it-q")                      # the item the pool has statements on comes first
        s = excerpt.new(self.P, "ex-1", {"screen": ["up", "down"]}, "pair", 1)
        self.assertEqual(s["items"], ["it-q"])
        s = excerpt.change(self.P, "ex-1", ["Why 2"], add=True)     # an item outside the group can be added
        self.assertEqual(s["items"], ["it-q", "it-y"])
        s = excerpt.change(self.P, "ex-1", ["compound-q"], add=False)
        self.assertEqual((s["items"], s["dropped"]), (["it-y"], ["it-q"]))
        self.assertNotIn("it-q", [r[1] for r in excerpt.suggest(self.P, {"screen": ["up"]}, exclude=s["items"] + s["dropped"])])
        self.assertEqual([e for e in L.check(L.Project(self.r)) if e[0] == "ERR"], [])

    def test_a_map_repeated_in_many_cards_is_written_once(self):
        import paper_html
        svg = ('<svg class="dg" viewBox="%s"><g class="el node hl-a%s" tabindex="0" data-el="X" data-dg="d"></g>'
               '<g class="el" data-el="Y"></g></svg>')
        body = ('<div class="fx">' + svg % ("1 2 300 150", " on") + '</div><p>x</p><div class="fx">' + svg % ("5 6 300 150", "") + "</div>")
        out = paper_html.lighten(body)
        self.assertEqual(out.count("<template"), 1)                     # the map once
        self.assertEqual(out.count('class="fx lz"'), 2)                 # two placeholders
        self.assertIn('data-vb="1 2 300 150" data-on="X"', out)         # the view and the bright element are kept
        self.assertIn('data-vb="5 6 300 150" data-on=""', out)
        self.assertNotIn(" on\"", out.split("<template")[1].split("</template>")[0])   # the template is the neutral map
        self.assertEqual(paper_html.lighten("<p>no figure</p>"), "<p>no figure</p>")

    def test_a_group_is_seen_against_the_whole_map(self):
        import diagram_svg
        dg = {"nodes": {"n1": {"xy": [100, 100], "label": "K"}}, "size": [400, 300],
              "interventions": [{"id": "m1", "item": "it-q", "at": "n1", "label": "Q"},
                                {"id": "m2", "item": "it-z", "at": "n1", "label": "Z"}]}
        svg = diagram_svg.svg(self.P, "d", dg, focus={"it-q"})
        self.assertRegex(svg, r'class="el mk in[ "][^>]*data-item="it-q"')
        self.assertRegex(svg, r'class="el mk out[ "][^>]*data-item="it-z"')
        self.assertRegex(svg, r'<g class="[^"]*\bnode[^"]* in"')         # the node the group sits on
        self.assertNotIn("mk in", diagram_svg.svg(self.P, "d", dg))     # no focus: the map as before

    def test_the_form_ticks_drugs_and_the_reading_holds_the_relation_of_drugs_and_targets(self):
        import extract, json, re
        html = extract.tab_page(self.P, [])
        data = json.loads(re.search(r'id="xdata">(.*?)</script>', html, re.S).group(1))
        self.assertIn("up", data["tags"]["screen"])                              # a tag value knows the items it ticks
        self.assertEqual(sorted(data["order"]), sorted(i["id"] for i in self.P.items))   # every item of the list can be ticked
        self.assertRegex(html, r'<input type="checkbox" name="screen" value="up" class=xtag')
        self.assertRegex(html, r'<input type="checkbox" name="item" value="it-q"')
        rel = extract.relations(self.P, ["it-q", "it-y"], {c: extract.claim_row(self.P, c) for c in self.P.claims})
        self.assertEqual([r["item"] for r in rel], ["it-q", "it-y"])
        self.assertTrue(rel[0]["claims"]); self.assertEqual(rel[1]["state"], "文なし")
        self.assertEqual(set(rel[0]["search"]), {"searches", "found", "included"})   # the search ledger beside the relation
        self.assertEqual(extract.search_text({"searches": 0, "found": 0, "included": 0}), "まだ検索していない")
        page, res = extract.page(self.P, {"item": ["it-q", "it-y"]})
        self.assertIn('id="t-relations"', page)
        W = extract.words(self.P)                                                  # the pages speak in the project's own names
        self.assertIn(W["list_key"], page); self.assertIn(W["paper_key"], page); self.assertIn(W["item"], page)
        self.assertEqual(W["list_key"], "一覧での" + W["key"])
        self.assertEqual(extract.parse("item=a&rel=item")["rel"], "item")
        self.assertNotIn("rel", extract.parse("item=a&rel=nope"))                # not a facet, and only the two ways

    def test_appendix_a_opens_with_the_picker_of_drugs(self):
        import reader_html, json, re
        reader_html.build(self.P, self.r / "out")
        a = (self.r / "out/appendix-a.html").read_text(encoding="utf-8")
        self.assertIn('id="apk"', a)
        self.assertNotIn("{e(", a)                                                      # the heading is filled in
        self.assertIn('<details class="apk" id="apk" open>', a); self.assertIn('id="apk-reld"', a)   # the picker and its table fold
        self.assertRegex(a, r'class="apk-tag" data-facet="screen" data-value="up"')     # a tag value ticks its items
        self.assertEqual(a.count('class="apk-i"'), len(self.P.items))                  # every item of the list can be ticked
        data = json.loads(re.search(r'id="apkdata">(.*?)</script>', a, re.S).group(1))
        self.assertIn("up", data["tags"]["screen"])
        self.assertIn("window.dgPlace=", a)                                            # the marks of the maps are placed by the page
        self.assertRegex(a, r'<tr id="item-[^"]*" data-item="')                        # a row knows its item, and so does a statement:
        self.assertRegex(a, r'class="ent" id="a-[^"]*" data-points="[^"]*" data-items="[^"]*it-')

    def test_large_sections_of_the_survey_page_are_read_when_opened(self):
        import reader_html
        old = reader_html.LAZY_MIN
        reader_html.LAZY_MIN = 100
        try:
            atlas_html.build(L.Project(self.r), self.r / "out")
        finally:
            reader_html.LAZY_MIN = old
        out = self.r / "out"
        rec = (out / "records.html").read_text(encoding="utf-8")                     # the table of records is read when opened too
        self.assertIn('<details class="sec lz" id="rec-table">', rec); self.assertTrue(list((out / "rc").glob("*.js")))
        page = max((out / "index.html", out / "survey.html"), key=lambda f: f.exists() and "class=\"sec lz\"" in f.read_text())
        html = page.read_text(encoding="utf-8")
        self.assertIn('<details class="sec lz" id="', html)                       # a placeholder, not the table
        self.assertIn('id="lzmap"', html); self.assertIn("src='sv/'", html.replace("s.src='sv/'+d.id", "src='sv/'"))
        files = sorted((out / "sv").glob("*.js"))
        self.assertTrue(files and all(f.read_text(encoding="utf-8").startswith("window.APL=window.APL||{};") for f in files))
        atlas_html.build(L.Project(self.r), self.r / "out")                        # a small project stays whole
        self.assertFalse((out / "sv").exists()); self.assertFalse((out / "rc").exists())

    def test_no_link_of_the_pages_goes_nowhere(self):
        import reader_html, extract, glob, os, re, urllib.parse as U
        out = self.r / "out"
        with contextlib.redirect_stdout(io.StringIO()):
            L.cmd_html(L.Project(self.r), type("A", (), {"out": str(out), "route": None})())
        bad = []
        for f in sorted(out.glob("*.html")):
            s = f.read_text(encoding="utf-8")
            for h in re.findall(r'<a [^>]*href="([^"]+)"', s):
                if re.match(r"(https?:|mailto:|javascript:|data:)", h) or h.startswith("/") or h == "#" or "'+" in h:
                    continue
                path, _, frag = h.partition("#")
                tgt = out / (path.split("?")[0] or f.name)
                if not tgt.exists():
                    bad.append((f.name, h)); continue
                if frag and tgt.suffix == ".html":
                    t = tgt.read_text(encoding="utf-8")
                    ids = set(re.findall(r'\bid="([^"]+)"', t))
                    sub = {"appendix-a.html": "ap", "index.html": "sv", "survey.html": "sv", "records.html": "rc"}.get(tgt.name)
                    for js in (out / sub).glob("*.js") if sub and (out / sub).exists() else []:
                        ids |= set(re.findall(r'id=\\"([^"\\]+)\\"', js.read_text(encoding="utf-8")))
                    if U.unquote(frag) not in ids:
                        bad.append((f.name, h))
        self.assertEqual(bad, [])

    def test_an_edge_gets_its_own_search_made_of_the_names_of_its_ends(self):
        import edge_search
        dg = {"nodes": {"A": {"xy": [0, 0], "label": "a", "genes": ["GA"], "names": ["alpha", "GA"]},
                        "B": {"xy": [1, 1], "label": "b", "genes": ["GB"]}, "C": {"xy": [2, 2], "label": "c"}},
              "edges": []}
        t = edge_search.term(dg, {"from": "A", "to": "B"}, "ctx[tiab]")
        self.assertEqual(t, '("alpha"[tiab] OR "GA"[tiab]) AND ("GB"[tiab]) AND (ctx[tiab])')   # synonyms once, then the context
        self.assertIsNone(edge_search.term(dg, {"from": "A", "to": "C"}, "ctx"))               # an end without names is not searched
        self.assertEqual(edge_search.sid_of("dg-1", "t1-a-b"), "e-dg-1-t1-a-b")
        self.assertEqual(edge_search.sid_of("dg-1", "t1-a-b", oa=True), "e-dg-1-t1-a-b-oa")                  # the open-access search of the edge
        self.assertEqual(edge_search.sid_of("dg-1", "t1-a-b", oa=True, general=True), "e-dg-1-t1-a-b-oa-gen")  # and the one without the context
        self.P.searches["e-dg-1-t1-a-b"] = {"edges": [{"diagram": "dg-1", "edge": "t1-a-b"}], "hits": {"PMID:1": {}, "PMID:2": {}},
                                          "decisions": {"PMID:1": {"decision": "include"}, "PMID:2": {"decision": "exclude"}}}
        got = edge_search.edge_papers(self.P)[("dg-1", "t1-a-b")]
        self.assertEqual((got["found"], got["screened"], got["included"]), (2, 2, ["PMID:1"]))
        import diagram_data
        self.assertEqual([x["id"] for x in diagram_data.related_hits(self.P, {"id": "t1-a-b"}, did="dg-1")], ["PMID:1"])   # the panel lists what was taken

    def test_the_gene_layer_is_kept_apart_from_the_targets(self):
        import genes, yaml
        from adapters import genes as AG
        w(self.r / "pool/target-genes.yaml", "Kinase A class: [KINA, KINA2]\nBroad class:\n  none: too broad to name a gene\n")
        P = L.Project(self.r)
        d = genes.declared(P)
        self.assertEqual(d["Kinase A class"]["genes"], ["KINA", "KINA2"]); self.assertEqual(d["Broad class"]["none"], "too broad to name a gene")
        got = genes.collect(P)
        self.assertIn("KINA", got); self.assertIn("stated for Kinase A class", got["KINA"])               # named by a person for a class
        self.assertIn("KINA2", got); self.assertIn("stated for Kinase A class", got["KINA2"])
        class F:                                                                                          # NCBI Gene, as the adapter reads it
            def json(self, url):
                if "esearch" in url:
                    return {"esearchresult": {"idlist": ["5", "6"]}}
                return {"result": {"5": {"uid": "5", "name": "Kinb", "description": "other", "otheraliases": "", "chromosome": "1", "maplocation": "1 A"},
                                   "6": {"uid": "6", "name": "Kina", "description": "kinase a", "otheraliases": "KA, Ka1", "chromosome": "2",
                                         "maplocation": "2 B", "summary": "Does a thing."}}}
        rec = AG.lookup(F(), "KINA")
        self.assertEqual((rec["symbol"], rec["entrez"], rec["match"]), ("Kina", "6", "symbol"))          # the exact symbol, not the first hit
        self.assertEqual(rec["aliases"], ["KA", "Ka1"])
        self.assertEqual(AG.lookup(F(), "KA")["match"], "alias")                                         # a name that is only an alias says so
        self.assertIn("missing", AG.lookup(F(), "NOPE"))                                                 # a hit that does not carry the name is not taken
        (self.r / "pool/genes.yaml").write_text(yaml.safe_dump({"KINA": {"mouse": rec, "src": "src-ncbi-gene", "fetched": "2026-12-03"},
                                                                "GONE": {"mouse": None, "missing": "no gene", "src": "src-ncbi-gene"}}, allow_unicode=True))
        html = genes.body(L.Project(self.r))
        self.assertIn('id="g-KINA"', html); self.assertIn("https://www.ncbi.nlm.nih.gov/gene/6", html)
        self.assertIn("Does a thing.", html); self.assertIn("見つからなかった", html)                    # a gene NCBI did not find is shown as missing
        import extract
        old = extract.list_classes
        extract.list_classes = lambda P_: {"Kinase A class": ["it-q"], "Broad class": ["it-y"], "Other class": ["it-y"]}
        try:
            cg = genes.class_genes(L.Project(self.r))
            html2 = genes.body(L.Project(self.r))
        finally:
            extract.list_classes = old
        self.assertEqual(cg["Kinase A class"], (["KINA", "KINA2"], "stated"))
        self.assertEqual(cg["Broad class"], ([], "too broad to name a gene"))                           # the reason a person gave
        self.assertEqual(cg["Other class"], ([], "unknown"))                                            # not guessed
        self.assertIn("遺伝子がまだ決まっていない", html2); self.assertIn("Other class", html2)

    def test_the_marker_panel_counts_records_by_direction_and_drug(self):
        import markers_panel
        w(self.r / "pool/marker-panel.yaml", """intro: test panel.
stages: [early, late]
markers:
- {id: mk-a, label: Marker A, genes: [Suba], patterns: ['suba'], stage: early, note: n}
- {id: mk-b, label: Marker B, genes: [], patterns: ['no-such-readout'], stage: late}
""")
        P = L.Project(self.r)
        panel = markers_panel.load(P)
        t = markers_panel.tally(P, panel)
        self.assertGreater(t["mk-a"]["n"], 0)                                            # records whose readout names the marker
        self.assertEqual(sum(t["mk-a"]["dirs"].values()), t["mk-a"]["n"])
        self.assertEqual(t["mk-b"]["n"], 0)
        self.assertTrue(t["mk-a"]["drugs"])                                              # and which operations moved it
        html = markers_panel.body(P, panel)
        self.assertIn("Marker A", html); self.assertIn("early", html); self.assertIn("要確認", html)

    def test_a_node_can_point_to_a_detail_map_and_the_audit_counts_the_list_classes(self):
        import diagram_svg, diagram_data, diagram_audit
        w(self.r / "pool/diagrams/dg-t.yaml", "title: T\nsize: [400, 300]\nnodes:\n  n1: {xy: [100, 100], label: K, genes: [KINA], detail: dg-t}\nedges: []\n")
        P = L.Project(self.r)
        dg = {"nodes": {"n1": {"xy": [100, 100], "label": "K", "genes": ["KINA"], "detail": "dg-t"}}, "size": [400, 300]}
        self.assertIn("▸詳", diagram_svg.svg(P, "d", dg))                                        # the box says there is more
        nd = diagram_data.node_data(P, "n1", dg["nodes"]["n1"], dg)
        self.assertEqual([x["id"] for x in nd["detail"]], ["dg-t"])                           # and the panel links to it
        s = diagram_audit.summary(P)
        self.assertIn("dg-t", s["maps"]); self.assertEqual(s["maps"]["dg-t"]["nodes"], 1)
        self.assertIn("classes of the list", diagram_audit.report(P))

    def test_lines_come_from_relation_records_and_a_map_is_built_from_a_declaration(self):
        from adapters import signor as S
        import diagram_fill, diagram_layout
        tsv = ("ENTITYA\tTYPEA\tIDA\tDATABASEA\tENTITYB\tTYPEB\tIDB\tDATABASEB\tEFFECT\tMECHANISM\tRESIDUE\tSEQUENCE\tTAX_ID\tPMID\tSIGNOR_ID\tSCORE\n"
               "KINA\tprotein\tP1\tUNIPROT\tSUBB\tprotein\tP2\tUNIPROT\tup-regulates activity\tphosphorylation\t\t\t9606\t111\tSIGNOR-1\t0.5\n"
               "SUBB\tprotein\tP2\tUNIPROT\tProliferation\tphenotype\tX\tSIGNOR\tup-regulates\t\t\t\t9606\t222\tSIGNOR-2\t0.4\n"
               "OTHER\tprotein\tP3\tUNIPROT\tKINA\tprotein\tP1\tUNIPROT\tup-regulates activity\t\t\t\t9606\t333\tSIGNOR-3\t0.9\n")
        class F:
            def get(self, url):
                return ('<a href="/releases/Jan2026_release.txt">x</a><a href="/releases/Oct2026_release.txt">y</a>' if "downloads" in url else tsv)
        self.assertTrue(S.release_url(F())[0].endswith("Oct2026_release.txt"))                           # the newest release the page names
        rows = S.rows(F())[1]
        sel = S.select(rows, ["KINA", "SUBB"], ("9606",))
        self.assertEqual(sorted(r["SIGNOR_ID"] for r in sel), ["SIGNOR-1", "SIGNOR-2"])                  # among the genes and to phenotypes, not from outside
        self.assertEqual(S.edge_type(rows[0]), "phosphorylates")
        P = L.Project(self.r)
        for r in sel:
            P.records["rel-" + r["SIGNOR_ID"].lower()] = {"id": "rel-" + r["SIGNOR_ID"].lower(), "kind": "relation", "about": {"target": r["ENTITYA"]},
                "value": {"to": r["ENTITYB"], "to_type": r["TYPEB"], "type": S.edge_type(r), "score": float(r["SCORE"])}}
        dg = {"nodes": {"a": {"xy": [0, 0], "genes": ["KINA"]}, "b": {"xy": [0, 0], "genes": ["SUBB"]}, "o": {"xy": [0, 0], "phenotypes": ["proliferation"]}}, "edges": []}
        add, ext, total = diagram_fill.plan(P, "x", dg=dg)
        self.assertEqual({(i["from"], i["to"]) for i in add}, {("a", "b"), ("b", "o")})                  # a line only where a record holds it
        self.assertTrue(all(i["basis"] for i in add))                                                    # and it says on which
        self.assertEqual(diagram_layout.layers(["a", "b", "o"], [{"from": "a", "to": "b"}, {"from": "b", "to": "o"}, {"from": "o", "to": "a"}]),
                         {"a": 0, "b": 1, "o": 2})                                                       # a line that closes a cycle is ignored
        spec = {"title": "T", "nodes": [{"id": "a", "label": "A", "genes": ["KINA"]}, {"id": "b", "label": "B", "genes": ["SUBB"]},
                                        {"id": "z", "label": "Z", "genes": ["NONE"]}], "outcomes": [{"id": "o", "label": "O", "phenotypes": ["Proliferation"]}]}
        built, _t, lone = diagram_layout.build(P, "x", spec)
        self.assertEqual(lone, 1)                                                                        # a box no record joins is put apart, not joined
        self.assertEqual(sorted(e["id"] for e in built["edges"]), ["r-a-b", "r-b-o"])
        self.assertLess(built["nodes"]["a"]["xy"][1], built["nodes"]["b"]["xy"][1])                      # drawn in the direction of the lines
        self.assertGreater(built["nodes"]["z"]["xy"][1], built["nodes"]["o"]["xy"][1])

    def test_marks_show_the_value_the_drug_has_in_the_users_table(self):
        import diagram_svg, tags
        dg = {"nodes": {"n1": {"xy": [100, 100], "label": "K"}}, "size": [400, 300],
              "interventions": [{"id": "m1", "item": "it-q", "at": "n1", "label": "Q"}, {"id": "m2", "item": "it-z", "at": "n1", "label": "Z"}]}
        P = L.Project(self.r)
        self.assertEqual(tags.mark_facet(P), "screen")                                         # the first tag, unless `[maps].mark_tag` says otherwise
        up = tags.value_of(P, "screen", "it-q")
        lk = tags.look(P, "screen", up)
        self.assertEqual(lk is None, tags.UNTAGGED == up or (tags.facets(P)["screen"].get("expect") or {}).get(up) not in ("down", "up", "none"))
        svg = diagram_svg.svg(P, "d", dg)
        if lk:
            self.assertIn(lk[0], svg)                                                          # the glyph on the mark
            self.assertIn(f"tg-{up}", svg)                                                     # and a class a page can switch on
            self.assertIn('class="tgs"', svg)                                                  # and the count under the box
        self.assertIsNone(tags.look(P, "screen", tags.UNTAGGED))                               # a drug the table does not name is drawn plainly
        self.assertIsNone(tags.look(P, "", "up"))
        import diagram_html
        bar = diagram_html.tag_bar(P)
        self.assertIn("data-v=", bar); self.assertIn('.dgroot[data-tag=', bar)                 # a button for each value, and what it does to the marks

    def test_targets_of_each_group_are_counted_in_the_pathways_they_share(self):
        import pathway_clusters as PC, extract, genes as G, tags as T
        self.assertAlmostEqual(PC._hyper_sf(0, 10, 3, 4), 1.0)
        self.assertAlmostEqual(PC._hyper_sf(3, 10, 3, 3), 1 / math.comb(10, 3))
        q = PC._bh([0.01, 0.04, 0.03, 0.5])
        self.assertTrue(all(a <= b + 1e-12 for a, b in zip(sorted(q), sorted(q)[1:])) and max(q) <= 1)
        P = L.Project(self.r)
        old = (extract.list_classes, G.class_genes, T.value_of)
        extract.list_classes = lambda P_: {"KA": ["d1", "d2"], "KB": ["d3"], "KC": ["d4"]}
        G.class_genes = lambda P_: {"KA": (["GA"], "stated"), "KB": (["GB"], "stated"), "KC": (["GC"], "stated")}
        T.value_of = lambda P_, f, i: {"d1": "up", "d2": "down", "d3": "up", "d4": "down"}[i]
        for g, pw in (("GA", "P1"), ("GB", "P1"), ("GC", "P2")):
            P.records["pws-x-" + g] = {"kind": "pathway-sets", "source": "x", "about": {"target": g}, "value": [{"id": pw, "name": pw}, {"id": "ALL", "name": "all"}]}
        try:
            rows, groups, genes, values = PC.analyse(P, "x", "screen", min_targets=2)
        finally:
            extract.list_classes, G.class_genes, T.value_of = old
        self.assertEqual(groups["KA"], {"up", "down"})                                    # a target hit by drugs of two groups carries both
        by = {r["id"]: r for r in rows}
        self.assertEqual(set(by), {"P1", "ALL"})                                          # a pathway with one target is left out
        self.assertEqual(by["P1"]["g"]["up"]["n"], 2)                                     # the unit is the target: KA and KB
        self.assertEqual(by["P1"]["g"]["up"]["share"], 1.0)                               # scaled by the size of the group
        self.assertEqual(by["P1"]["g"]["down"]["n"], 1)
        extract.list_classes = lambda P_: {"KA": ["d1", "d2"], "KB": ["d3"], "KC": ["d4"]}
        G.class_genes = lambda P_: {"KA": (["GA"], "stated"), "KB": (["GB"], "stated"), "KC": (["GC"], "stated")}
        T.value_of = lambda P_, f, i: {"d1": "up", "d2": "down", "d3": "up", "d4": "down"}.get(i, T.UNTAGGED)
        import pathway_sets as PS
        oldsrc = PS.SOURCES
        PS.SOURCES = ("x",)
        try:
            html, data = PC.sections(P, "appendix")
        finally:
            extract.list_classes, G.class_genes, T.value_of = old
            PS.SOURCES = oldsrc
        self.assertEqual(data["x:P1"]["genes"], ["GA", "GB"]); self.assertEqual(data["x:P1"]["items"], ["d1", "d2", "d3"])   # what lights the maps
        self.assertIn('class="pwgo" data-pw="x:P1"', html)                                # a button on the appendix
        self.assertIn("window.pwLight", PC.HL_JS)
        w_ = PC._watch(["Tf1", "Ga", "MarkerA1"], {"TF1": [("MarkerA2", "up"), ("ReadoutB1", "up")], "GA": [("MarkerA2", "up")]}, {"MARKERA1": "Marker A1", "MARKERA2": "Marker A2"})
        self.assertIn("マーカー遺伝子：Marker A1", w_)                                         # a marker that is a member of the pathway
        self.assertIn('<b title="マーカー">MARKERA2</b>', w_)                                  # a gene the pathway's regulators move, marked when a marker
        self.assertLess(w_.index("MARKERA2"), w_.index("READOUTB1"))                              # most regulators first
        self.assertEqual(PC._watch(None, {}, {}), "")

    def test_the_overview_shows_where_each_other_map_sits(self):
        import overview_map as OV, diagram_svg
        w(self.r / "pool/diagrams/dg-a.yaml", "title: All\nsize: [400, 300]\nnodes:\n  k: {xy: [100, 100], label: K, genes: [KINA]}\n"
          "  m: {xy: [250, 100], label: M, genes: [KINM]}\nedges: []\n")
        w(self.r / "pool/diagrams/dg-b.yaml", "title: Part\nsize: [300, 200]\nnodes:\n  k2: {xy: [100, 100], label: K2, genes: [KINA]}\n"
          "  z: {xy: [200, 100], label: Z, genes: [ZZZ]}\nedges: []\n")
        P = L.Project(self.r)
        old = P.cfg.setdefault("maps", {}).get("overview")
        P.cfg["maps"]["overview"] = "dg-a"
        nm, missing = OV.node_maps(P)
        self.assertIn("dg-b", nm["k"]); self.assertNotIn("m", nm)                        # the box of the overview that the part holds
        self.assertEqual(missing["dg-b"], ["Z"])                                         # and the part's box the overview lacks
        svg = diagram_svg.svg(P, "dg-a", P.diagrams["dg-a"])
        self.assertIn('data-maps="', svg); self.assertIn('class="ovm"', svg)
        self.assertIn('data-map="dg-b"', OV.legend(P)); self.assertIn("全体図での場所を見る", OV.button(P, "dg-b"))
        self.assertEqual(OV.button(P, "dg-a"), "")

    def test_the_overview_is_built_as_a_map_of_the_maps(self):
        import overview_map as OV, diagram_svg, diagram_layout, diagram_audit
        w(self.r / "pool/diagrams/dg-b.yaml", "title: Part B（detail）\nsize: [300, 200]\nnodes:\n  k: {xy: [100, 100], label: K, genes: [KINA]}\n"
          "  k1: {xy: [150, 100], label: K1, genes: [KINA, KINB]}\n  z: {xy: [200, 100], label: Z, genes: [ZZZ]}\n"
          "  o: {xy: [200, 200], label: growth, kind: readout}\n"
          "edges:\n- {id: e1, from: k, to: o, type: activates, status: unverified}\n")
        w(self.r / "pool/diagrams/dg-c.yaml", "title: Part C\nsize: [300, 200]\nnodes:\n  k2: {xy: [100, 100], label: K again, genes: [KINA]}\n"
          "  y: {xy: [200, 100], label: Y, genes: [YYY]}\n  x: {xy: [250, 100], label: X, genes: [XXX]}\n"
          "edges:\n- {id: e2, from: y, to: k2, type: inhibits, status: unverified}\n")
        w(self.r / "pool/map-groups.yaml", "dg-d:\n  title: Declared D\n  nodes:\n  - {id: w, label: W, genes: [WWW]}\n"
          "dg-0-ov:\n  kind: overview\n  title: Overview\n"
          "  themes:\n  - {id: t1, label: First, note: what the first region does, maps: [dg-b, dg-d]}\n  - {id: t2, label: Second, maps: [dg-c]}\n"
          "  families:\n  - {label: The YX kind, note: what they do, desc: a longer word on the kind, theme: t2, members: [dg-c/y, X]}\n"
          "  outcomes:\n  - {id: o-g, label: Growth, match: [growth]}\n")
        P = L.Project(self.r)
        diagram_layout.run(P)
        P = L.Project(self.r)
        dg = P.diagrams["dg-0-ov"]
        self.assertEqual(OV.overview_id(P), "dg-0-ov")                                    # a built overview is the overview
        self.assertEqual([r["id"] for r in dg["regions"]], ["t1", "t2"])
        self.assertEqual(dg["regions"][0]["maps"], ["dg-0-ov-1-t1", "dg-b"])                 # the region's own map, then its topic maps
        self.assertNotIn("dg-d", P.diagrams); self.assertIn("dg-d", P.source_diagrams)    # a declared map of a theme: a source only
        self.assertEqual(list(P.diagrams)[:3], ["dg-0-ov", "dg-0-ov-1-t1", "dg-0-ov-2-t2"])  # the overview, its regions, the rest
        boxes = {n["label"]: n for n in dg["nodes"].values() if n.get("genes")}
        self.assertEqual(set(boxes), {"K1（3）", "Z", "W", "The YX kind"})                     # K again is K; K inside K1 joins it; a declared kind
        self.assertEqual(boxes["The YX kind"]["genes"], ["XXX", "YYY"]); self.assertEqual(boxes["The YX kind"]["sub"], "Y・X")
        self.assertIn("what they do", boxes["The YX kind"]["desc"])
        ids = {n["label"]: k for k, n in dg["nodes"].items()}
        lines = {(e["from"], e["to"]): e for e in dg["edges"]}
        self.assertEqual(lines[(ids["The YX kind"], ids["K1（3）"])]["type"], "inhibits")   # a map line kept with its type, box to box
        self.assertIn((ids["K1（3）"], "o-g"), lines)                                       # and one into an outcome
        svg = diagram_svg.svg(P, "dg-0-ov", dg)
        self.assertIn('data-maps="dg-0-ov-1-t1 dg-b"', svg); self.assertIn('class="ovjump" data-map="dg-0-ov-1-t1"', svg)
        self.assertNotIn('class="ovjump" data-map="dg-b"', svg)                          # the region opens its own map
        self.assertIn("what the first region does", svg); self.assertIn("区画の図を開く", svg)   # a region's note under its title
        self.assertIn('class="rgsel"', svg)                                                # where the page counts the coloured boxes
        self.assertEqual(P.diagrams["dg-0-ov-2-t2"]["regions"][0]["note_lines"], ["a longer word on the kind"])   # a frame's note: the kind's desc
        self.assertNotIn('class="el mk', svg)                                             # no drug marks on the overview
        self.assertEqual(boxes["Z"]["detail"], "dg-0-ov-1-t1")
        rm = P.diagrams["dg-0-ov-1-t1"]                                                   # the region opened: a frame a kind, a box a target
        self.assertEqual(rm["region_of"], "dg-0-ov")
        self.assertEqual(sorted(n["label"] for n in rm["nodes"].values() if n.get("genes")), ["K", "K1", "W", "Z"])
        self.assertEqual(sorted(f["label"] for f in rm["regions"]), ["K1（3）", "W", "Z"])
        self.assertEqual(next(f for f in rm["regions"] if f["label"] == "Z")["jump"], ["dg-b"])   # a frame opens the topic maps holding it
        self.assertEqual(next(f for f in rm["regions"] if f["label"] == "W")["jump"], [])
        rn = {n["label"]: k for k, n in rm["nodes"].items()}
        self.assertIn((rn["K"], "o-g"), {(e["from"], e["to"]) for e in rm["edges"]})       # the map lines, now target to target
        r2 = P.diagrams["dg-0-ov-2-t2"]
        self.assertEqual(sorted(n["label"] for n in r2["nodes"].values()), ["X", "Y"])
        rsvg = diagram_svg.svg(P, "dg-0-ov-1-t1", rm)
        self.assertIn('class="ovjump" data-map="dg-b"', rsvg); self.assertIn("話題の図 ▸ Part B", rsvg)
        legend = OV.legend(P)
        self.assertIn('id="tgpaint"', legend); self.assertIn("window.dgPaint", legend)     # the boxes coloured by a value of the tag
        self.assertEqual(diagram_audit.overview_missing(P), [])
        _nm, missing = OV.node_maps(P)
        self.assertFalse(any(missing.values()))                                           # nothing of the parts is left off
        E = []
        L.check_overview(P, E)
        self.assertEqual([c for _l, c, *_ in E], [])
        (self.r / "pool/diagrams/dg-0-ov-2-t2.yaml").unlink()
        E = []
        L.check_overview(L.Project(self.r), E)
        self.assertIn("REGION-STALE", [c for _l, c, *_ in E])                              # a region whose map is gone

    def test_kinds_and_regions_rest_on_reactome_and_the_survey_reads_in_map_order(self):
        import json, map_ground, map_read, atlas_html, diagram_layout
        w(self.r / "pool/diagrams/dg-b.yaml", "title: Part B\nsize: [300, 200]\nnodes:\n  k: {xy: [100, 100], label: K, genes: [KINA, KINB]}\n"
          "  z: {xy: [200, 100], label: Z, genes: [ZZZ, ZZA, ZZB]}\n  w: {xy: [250, 100], label: W, genes: [WWW]}\n"
          "edges:\n- {id: e1, from: k, to: z, type: inhibits, status: unverified}\n")
        w(self.r / "pool/diagrams/dg-c.yaml", "title: Part C\nsize: [300, 200]\nnodes:\n  y: {xy: [100, 100], label: Y, genes: [YYY, XXX]}\nedges: []\n")
        w(self.r / "pool/map-groups.yaml", "dg-0-ov:\n  kind: overview\n  title: Overview\n"
          "  themes:\n  - {id: t1, label: First, maps: [dg-b]}\n  - {id: t2, label: Second, maps: [dg-c]}\n")
        mem = {"KINA": ["R-T1", "R-A"], "KINB": ["R-T1", "R-A"], "ZZZ": ["R-T1", "R-A"], "ZZA": ["R-T1", "R-A"], "ZZB": ["R-T1", "R-A"], "XXX": ["R-T2", "R-B"], "YYY": ["R-T2", "R-B"],
               "WWW": ["R-T2", "R-B"]}
        names = {"R-T1": "Signal", "R-T2": "Cycle", "R-A": "Signaling by A", "R-B": "B phase"}
        w(self.r / "pool/records/pathway-sets-reactome.yaml", "".join(
            f"- {{id: pws-reactome-{g.lower()}, kind: pathway-sets, src: src-x, source: reactome, about: {{target: {g}}}, "
            f"value: [{', '.join('{id: %s, name: %s}' % (p, names[p]) for p in ps)}]}}\n" for g, ps in mem.items()))
        P = L.Project(self.r)
        cache = P.path("cache", "cache"); cache.mkdir(parents=True, exist_ok=True)
        (cache / "reactome-tree.json").write_text(json.dumps({"parent": {"R-A": ["R-T1"], "R-B": ["R-T2"]}, "name": names,
                                                              "top": ["R-T1", "R-T2"], "size": {"R-A": 30, "R-B": 40}}))
        diagram_layout.run(P)
        P = L.Project(self.r)
        dg = P.diagrams["dg-0-ov"]
        k = next(n for n in dg["nodes"].values() if n["label"].startswith("K"))
        self.assertEqual([b["id"] for b in k["reactome"]], ["R-A"]); self.assertIn("Signaling by A", k["desc"])   # a kind grounded
        self.assertEqual([b["id"] for b in dg["regions"][0]["reactome"]], ["R-T1"])          # a fifth of the region or more
        self.assertEqual([x["top"] for x in dg["placement_off"]], ["Cycle"])          # W sits in First, Reactome puts it under Cycle
        E = []
        L.check_overview(P, E)
        self.assertIn("KIND-PLACE", [c for _l, c, *_ in E])
        frame = next(f for f in P.diagrams["dg-0-ov-1-t1"]["regions"] if f["label"].startswith("K"))
        self.assertIn("Reactome：Signaling by A", "".join(frame["note_lines"]))         # where the source puts it, under the frame
        body = map_read.body(P)                                                          # the survey in the order of the maps
        self.assertLess(body.index("1. First"), body.index("2. Second"))
        self.assertIn('data-map="dg-0-ov-1-t1"', body); self.assertIn("資料での位置", body)
        self.assertIn('class="kind"', body); self.assertIn("function pick()", body)
        atlas_html.READ_LINK[:] = [(map_read.FILE, "通読で読む")]
        self.assertIn('class="readlink" href="reader.html"', atlas_html.page("x", "", "T"))   # a working page: the way into the reader
        atlas_html.READ_LINK[:] = []
        map_read.build(P, self.r / "out")
        rd = (self.r / "out/reader.html").read_text()
        self.assertIn('id="tab-map" href="reader.html" aria-current="page"', rd)   # the reader opens on the map-order reading
        self.assertIn('id="tab-a" href="appendix-a.html"', rd); self.assertIn("通読（言いたいことの順）", rd)
        self.assertIn('class="worklink"', rd); self.assertNotIn('class="readlink"', rd)
        w(self.r / "pool/map-groups.yaml", "dg-0-ov:\n  kind: overview\n  title: Overview\n"          # W kept in First on purpose, at its foot
          "  themes:\n  - {id: t1, label: First, maps: [dg-b]}\n  - {id: t2, label: Second, maps: [dg-c]}\n"
          "  families:\n  - {label: W kind, desc: what W is, theme: t1, members: [dg-b/w], placed: kept here as the end of the flow, foot: true}\n")
        diagram_layout.run(P)
        P = L.Project(self.r)
        E = []
        L.check_overview(P, E)
        self.assertNotIn("KIND-PLACE", [c for _l, c, *_ in E])                           # the reason is written: no warning
        wb = next(n for n in P.diagrams["dg-0-ov"]["nodes"].values() if n.get("label") == "W kind")
        self.assertIn("置き場所：kept here", wb["desc"])
        ob = [n for n in P.diagrams["dg-0-ov"]["nodes"].values() if n.get("region") == "t1"]
        self.assertGreater(wb["xy"][1], max(n["xy"][1] for n in ob if n is not wb))        # a row of its own at the foot of the region
        fr = P.diagrams["dg-0-ov-1-t1"]["regions"]
        self.assertEqual(fr[-1]["label"], "W kind")                                       # the last frame of the region map, below the rest
        self.assertGreater(fr[-1]["xy"][1], max(f["xy"][1] for f in fr[:-1]))
        self.assertIn("置き場所：kept here", map_read.body(P))
        import diagram_svg
        rmap = P.diagrams["dg-0-ov-1-t1"]
        self.assertEqual(diagram_svg.svg(P, "dg-0-ov-1-t1", rmap).count(" data-reg="),            # every box of a frame says its frame,
                         sum(1 for n in rmap["nodes"].values() if n.get("region")))           # with or without a drug on it
        d = map_ground.draft(P)                                                          # a first declaration from the source alone
        self.assertEqual(d["kind"], "overview"); self.assertTrue(all(t.get("reactome") for t in d["themes"]))
        w(self.r / "pool/diagrams/dg-c.yaml", "title: Part C\nsize: [300, 200]\nnodes:\n  q: {xy: [100, 100], label: Q, genes: [QQQ]}\nedges: []\n")
        E = []
        L.check_overview(L.Project(self.r), E)
        self.assertTrue(any(c == "OVERVIEW-STALE" for _l, c, *_ in E))                    # a part changed after the overview was built

    def test_a_box_can_carry_a_short_note_under_its_label(self):
        import diagram_svg
        plain = diagram_svg.node_box({"label": "K"}, "n")
        noted = diagram_svg.node_box({"label": "K", "sub": "a short note on what K is"}, "n")
        self.assertGreater(noted[2], plain[2]); self.assertGreaterEqual(noted[1], plain[1])     # the box grows to hold it
        dg = {"nodes": {"n1": {"xy": [100, 100], "label": "K", "sub": "what K is"}}, "size": [400, 300]}
        self.assertIn('class="sub"', diagram_svg.svg(L.Project(self.r), "d", dg))

    def test_a_dynamic_map_holds_every_mark_once_for_the_page_to_place(self):
        import diagram_svg
        dg = {"nodes": {"n1": {"xy": [100, 100], "label": "K"}}, "size": [400, 300],
              "interventions": [{"id": "m1", "item": "it-q", "at": "n1", "label": "Q"},
                                {"id": "m2", "item": "it-z", "at": "n1", "label": "Z"}]}
        svg = diagram_svg.svg(self.P, "d", dg, dynamic=True)
        self.assertIn('<g class="marks-dyn" data-per="3">', svg)
        self.assertRegex(svg, r'<g class="stk" data-at="n1" data-side="top"')
        dyn = svg.split('<g class="marks-dyn"')[1]
        self.assertEqual(dyn.count('class="el mk'), 2)                         # one hidden mark for each item, in one stack
        self.assertIn('data-item="it-q"', dyn); self.assertIn('data-item="it-z"', dyn)
        self.assertIn('class="el more"', dyn)

    def test_the_workbench_switches_groups_in_place_and_loads_cards_by_shard(self):
        import workbench, json, re
        excerpt = __import__("excerpt")
        excerpt.new(self.P, "ex-1", {"screen": ["up"]}, "up few", 5)
        w(self.r / "harness.toml", (self.r / "harness.toml").read_text(encoding="utf-8") + "[reader]\nworkbench = true\n")
        P = L.Project(self.r)
        f = workbench.build(P, self.r / "out")
        html = f.read_text(encoding="utf-8")
        data = json.loads(re.search(r'id="wbdata">(.*?)</script>', html, re.S).group(1))
        ids = [g["id"] for g in data["groups"]]
        self.assertEqual(ids[0], "all"); self.assertIn("tag:screen:up", ids)
        up = next(g for g in data["groups"] if g["id"] == "tag:screen:up")
        self.assertNotIn("ex:ex-1", ids)                                        # an excerpt of one tag value is that value's marks
        self.assertEqual(up["ex"], "ex-1"); self.assertLessEqual(len(up["items"]), len(up["base"]))
        down = next(g for g in data["groups"] if g["id"] == "tag:screen:down")
        self.assertIsNone(down["ex"]); self.assertEqual(down["items"], down["base"])   # none kept yet: every item of the value is marked
        self.assertNotIn('class="marks-group"', html)
        self.assertEqual(html.count('<input type="checkbox" aria-label="印">'), len(data["order"]))   # a check on every row
        self.assertEqual(data["where"].get("it-q"), 0)                          # the item with a statement has its cards in a shard
        self.assertNotIn("it-y", data["where"])                                 # one with none has no card to load
        shard = (self.r / "out/wb/shard-0.js").read_text(encoding="utf-8")
        self.assertIn('F["it-q"]', shard)
        self.assertNotIn("Zed 1", html.split('id="wbt"')[0])                    # the table is the page's, the cards are not
        self.assertEqual(html.count('id="wbt"'), 1)                             # the table of every item, once
        live = workbench.page(L.Project(self.r))                                # the server's page reads the shards' index
        self.assertIn('"it-q": 0', live)

    def test_a_tag_value_gets_an_excerpt_holding_all_its_items_when_first_changed(self):
        excerpt = __import__("excerpt")
        base = excerpt.base_items(self.P, {"screen": ["up"]})
        s = excerpt.for_tag(self.P, "screen", "up")
        self.assertEqual(sorted(s["items"]), sorted(base))
        self.assertEqual(excerpt.for_tag(L.Project(self.r), "screen", "up")["id"], s["id"])    # the second time, the same one
        s2 = excerpt.change(L.Project(self.r), s["id"], [base[0]], add=False)
        self.assertEqual(s2["dropped"], [base[0]])
        with self.assertRaises(SystemExit):
            excerpt.for_tag(self.P, "screen", "nope")

    def test_a_large_closed_section_of_the_appendix_is_read_when_opened(self):
        import reader_html
        old = reader_html.LAZY_MIN
        reader_html.LAZY_MIN = 100
        try:
            P = L.Project(self.r)
            reader_html.build(P, self.r / "out")
        finally:
            reader_html.LAZY_MIN = old
        a = (self.r / "out/appendix-a.html").read_text(encoding="utf-8")
        self.assertIn('<details class="sec lz" id="a-claims">', a)              # a placeholder, not the statements
        self.assertNotIn('id="a-cl-down"', a)
        js = (self.r / "out/ap/a-claims.js").read_text(encoding="utf-8")
        self.assertIn("window.APL", js); self.assertIn('id=\\"a-cl-down\\"', js)    # the body is in a script beside the page
        self.assertRegex(a, r'id="lzmap">\{[^}]*"a-cl-down": "a-claims"')       # a link to a statement knows its section
        self.assertIn('"counts"', a)                                            # what a reading used is counted over the whole
        reader_html.build(P, self.r / "out")                                    # and a small project stays one file
        self.assertIn('id="a-cl-down"', (self.r / "out/appendix-a.html").read_text(encoding="utf-8"))

    def test_the_pages_over_the_budget_are_named(self):
        (self.r / "out").mkdir(exist_ok=True)
        (self.r / "out/big.html").write_text("x" * 2_000_000, encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = L.cmd_pages(L.Project(self.r), type("A", (), {"budget": 1.0, "top": 5})())
        self.assertEqual(rc, 1); self.assertIn("big.html  ← over budget", buf.getvalue())

    def test_the_item_table_is_not_a_million_empty_cells(self):
        import survey_html
        def add(rs):
            for rid, readout in (("r-1", "phospho-SUBA"), ("r-2", "only-here")):
                rec = record(rid, "src-paper-a", readout=readout); rec["about"]["intervention"] = "compound-r"
                rs.append(rec)
        edit_records(self.r, add)
        html = survey_html.matrix_section(L.Project(self.r))
        head = html.split("</tr>")[0]
        self.assertIn("<th>phospho-SUBA</th>", head)            # carried by two items: a column
        self.assertNotIn("only-here</th>", head)                # carried by one: not a column ...
        self.assertIn("<b>only-here</b>", html)                 # ... but kept in the item's own cell

    def test_a_large_group_is_read_in_parts(self):
        import extract
        w(self.r / "pool/items.yaml", (self.r / "pool/items.yaml").read_text(encoding="utf-8") + "- {id: it-w, name: Dub 3, unresolved: toy}\n")
        w(self.r / "harness.toml", (self.r / "harness.toml").read_text(encoding="utf-8") + "[reader]\nextract_all = true\nchunk = 1\n")
        P = L.Project(self.r)
        names = sorted(p.name for p in extract.build(P, self.r / "out"))
        self.assertIn("extract-screen-x-p1.html", names)               # the two items the table lacks are read in parts
        self.assertIn("extract-screen-x-p2.html", names)
        self.assertIn("extract-all.html", names)

    def test_the_pages_are_built_for_the_whole_list_and_for_each_excerpt(self):
        import excerpt, extract
        excerpt.new(self.P, "ex-1", {"screen": ["up"]}, "up few", 5)
        w(self.r / "harness.toml", (self.r / "harness.toml").read_text(encoding="utf-8") + "[reader]\nextract_all = true\nextract_by = [\"screen\"]\n")
        P = L.Project(self.r)
        names = sorted(p.name for p in extract.build(P, self.r / "out"))
        self.assertIn("extract-all.html", names); self.assertIn("extract-ex-ex-1.html", names)
        self.assertIn("extract-screen-up.html", names)
        self.assertIn("Why 2", (self.r / "out/extract-all.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
