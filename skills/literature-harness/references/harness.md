# The literature harness: records, checks and pages

`scripts/lit.py` keeps a project of items, sources, records, summaries, gaps, relations, marks, markers
and searches and checks them. `scripts/survey_html.py` and `scripts/atlas_html.py` render the local pages.
Optional adapters live in `scripts/adapters/`: `http` (cached GET), `biodb` (atlas records from biological
databases; entry `fetch.py`), `openalex` and `pubmed` (searches into the ledger; entries `search.py`, `pubmed.py`) and `chem_items` (compound names to ChEMBL; entry `resolve_items.py`). Card parsing and
fingerprints are copied from `method-harness/scripts/method.py`, which is the reference copy of those parts.

```sh
L() { python3 <skill>/scripts/lit.py --root <project> "$@"; }
L init                          # create the layout (does not overwrite)
L check                         # errors and warnings
L status                        # counts, and the class of every summary
L show ID...                    # a record, summary or marker with its fingerprint
L anchor ID...                  # record what a summary or marker was written against
L review-input --out DIR [--max N] [ID...]   # freeze statements, their records and fingerprints for an independent reviewer
L record-review --manifest M --report FILE [--ids a,b]   # store a reviewer's lines in pool/reviews.yaml, bound to the fingerprints
L fingerprints                  # JSON {id: fingerprint} for other harnesses ([evidence.<ns>])
L search-diff SEARCH NEW_IDS    # ids added and removed since the recorded search
L queue [--marked]              # what to read next, marked items first
L compare RECORD [-n N]         # nearest records by the key roles, and the roles and conditions that differ
L bib [--out FILE]              # bibliography from the source cards
L items-import FILE [--type T] [--src SRC]   # names, one per line or R's printed vector
L html [--route R] [--out DIR]  # local pages
L read [--route R] [--out DIR]  # the reading page of a route: statements in reading order, with the glue
L wording [--limit 40]          # what the field writes that we do not, and what we write that it never does
L terms                         # the words this project explains, where they are read, and what is still bare
L read-point [--id PID] [--out DIR]  # the readings (one per point) and the shared 付録 A 全体マップ, B 前提知識, C 資料
L leak-check --source DIR... [--min-run 12] [--min-chars 30] [--reading-only]  # runs of a source text in our own text
L impact ID...                  # what cites this record or statement, and whether it was anchored to it as it is now
L closure ID...                 # what a statement rests on: records, their sources and terms, and its searches
L serve [--port 8766]           # pages on this machine; comments saved to reviews/comments/
L groups-import TABLE --set S [--item-col C] [--group-col G] [--src SRC]   # items into groups, with records
L highlights-from-records --set S --kind K --field F [--depth N] [--names-field NF]   # a highlight set from record fields
L descriptions-import TABLE... --src SRC --name-col C [--target-col C] [--text-col C] [--id-col C --id-db NAME]
L items-repair [--dry-run]      # [[import.repair]] rules applied to the items' names
python3 <skill>/scripts/search.py --root <project> --id S (--query TEXT [--filter F] | --seed SRC --direction backward|forward) [--items ID...] [--terms SRC]
python3 <skill>/scripts/pubmed.py --root <project> --id S --query TERM [--items ID...] [--terms SRC]
python3 <skill>/scripts/resolve_items.py --root <project> [--src SRC] [--thorough] [--targets] [--refresh] [--offline]
python3 <skill>/scripts/pmc.py --root <project> --pmc PMC123 --id src-name [--figures] [--offline]
python3 <skill>/scripts/vendor_pages.py --root <project> [--dir FOLDER] [--src SRC]
python3 <skill>/scripts/vendor_browser.py --root <project> [--items ID...] [--limit N] [--delay S] [--refresh]
python3 <skill>/scripts/fetch.py --root <project> [--only CLASS...] [--offline] [--markers-only] [--diagrams]
```

`--root` comes before the command.

Project layout:

```
harness.toml          [project] title, intro, today; [paths] cache, out; [schema]; [marks.labels];
                      [evidence.<ns>] command; [gap] max_age_days; [fetch] delay, activity_cap, compounds_per_class
src/<id>.md           source cards
pool/items.yaml       the list: items with names, aliases, database ids or why unresolved
pool/marks.yaml       a mark per item: label, by (user | records), claims, note
pool/relations.yaml   relations between works
pool/records/*.yaml   records (lists)
pool/claims/<id>.md   summary statements (kind: claim) and gap statements (kind: gap)
pool/classes.yaml     target classes and members (atlas)
pool/markers.yaml     staining or pathway markers (inference chains)
pool/map.yaml         overview map: nodes, bands, edges with a basis
pool/vocab.yaml       canonical names and aliases per field
pool/anchors.yaml     fingerprints each summary, marker, point or route section was written against
pool/points/*.md      言いたいこと: one line, the sections it places (and their orders), an optional figure
pool/sections/*.md    節: a passage that reads on its own — heading, our text, figures, key statements
pool/terms/*.md       用語: one word explained in our own words, its rung, what it leans on, a drawing
pool/stencils.yaml    型紙: a field's shapes, built from the harness's geometry
pool/wording.yaml     言い方の表: the corpus of the field, what to avoid, what it says instead
route/<slug>/route.yaml  sections and items of one question; `lead`/`after` are the glue, `diagram` draws one
search/<id>.yaml      search ledger, with a local ids file
coverage/*.yaml       coverage ledger of each paper
```

## Schema

```toml
[schema]
roles = ["problem", "hypotheses", "result", "measure"]   # the keys of a record's about
key = ["problem", "result"]       # records with equal key values are compared (conflicts, compare)
subject = "problem"               # the role that holds an item of items.yaml
context = "hypotheses"            # supports in several contexts make a summary 共通
required = ["problem", "hypotheses"]   # warned about when missing from a record with a direction
directions = ["holds", "fails", "open"]
matrix = ["problem", "result"]    # rows and columns of the table on the survey page
[schema.direction_labels]
holds = "成り立つ"
[marks.labels]
settled = "解決済み"
```

The default is the experimental schema (intervention, target, system, readout; down, up, none, mixed).
Undeclared roles in a record are `ROLE` warnings; an unknown direction is an error.
To warn when a statement omits a supporting record's off-target context, list the relevant
values of the schema's `context` role in `[grounding].non_target_systems`, for example
`non_target_systems = ["cell-line-y"]`.

## Other harnesses

```toml
[evidence.method]
command = ["{python}", "<skills>/method-harness/scripts/method.py", "--root", "<dir>", "fingerprints"]
[evidence.own]
command = ["{python}", "<skills>/writing-harness/scripts/cards.py", "--root", "<dir>", "fingerprints"]
```

A record, claim or relation cites `ext: [ns:id]` (a relation's ends may be `ns:id` too). `anchor ID`
records the fingerprints; a change on the other side is `STALE`, an unknown id or failing command `EXT`.
This is the contract of writing-harness `[evidence.<ns>]`, which cites this harness the same way.

## Source cards

```yaml
---
id: src-paper-a
kind: source
type: paper            # paper | preprint | review | book | database | list | own
title: A fictional paper
authors: [A. Author]   # authors, year, doi, journal, bibkey: for `bib`
year: 2026
doi: 10.0000/example
access: open           # list and own sources: access own; anything else is NOT-OPEN
depth: records         # bib | abstract | skim | records | method (method: names the [evidence] ns)
url: https://example.org/paper-a
license: CC BY 4.0
license_url: https://creativecommons.org/licenses/by/4.0/
terms_url: https://example.org/terms
checked: 2026-01-01
release: "v2"          # version of record, preprint version, or database release
state: current         # current | corrected | retracted | superseded
coverage: coverage/paper-a.yaml
substitute: "why this replaces a paywalled original (only for substitutes)"
substitute_confirmed: 2026-01-02
---
## 書誌
```

Original PDFs, OCR, page images and fetched files stay in the cache outside every pushed Git; a card
holds locators, never source text. `edition` is read as `release` (the book-harness source record uses
`edition`). Without `depth`, a paper with a coverage ledger counts as `records` and one without as `bib`;
databases, lists and own sources count as `records`.

## Records

```yaml
- id: a-1
  kind: effect              # free; the atlas uses potency | protein | pathways | location | compound | modification | diagram
  src: src-paper-a
  src_release: "v2"         # the source release the record was taken from
  loc: "Fig. 2B"
  extraction: figure-read   # text | table | source-data | figure-read | database
  reading: {method: "pixel measurement", calibration: "axis ticks 0 and 100", error: "±2 % of axis"}
  provenance: primary       # primary | cited (needs origin.ref) | database | method-reading (needs ext)
  ext: [method:thm-2]       # cards of other harnesses this record was taken from
  about: {intervention: compound-q, target: KINA, system: cell-line-x, readout: phospho-SUBA}
  conditions: {concentration: "1 µM", time: "1 h", comparator: vehicle}
  direction: down           # down | up | none | mixed
  raw: {value: 10, unit: nM}
  value: 8.0
  unit: p
  conversion: "p = -log10(M)"
  n: {biological: 3, technical: 2}
  error: {type: SD}
  same_data_as: other-record-id
```

The keys of `about` are the declared roles. `raw` is the value and unit as printed. A converted value names its `conversion`; molar to `p` is
checked numerically. Units outside the table (`M` … `pM`, `%`, `fold`, `mg/kg`, `p`, `count`, `ratio`,
`a.u.`) are warned about. Conflicts are found by the key (intervention, target, system, readout): opposite
directions are `CONFLICT`; `conflicts(P)` also lists potency spreads wider than one log unit, and
`condition_diff` lists the condition fields that differ.

## Families of keys

A source often names a family where the records name members (a protein family for its isoforms, a method
for its variants). Declare families in `pool/vocab.yaml` under the key role, with the members they stand for:

```yaml
target:
  kin-family: {keys: [KINA1, KINA2, KINA3], aliases: ["kinase A family"]}
```

A record then names what its source named, and `as_written` keeps the source's wording. `P.key_members`
expands a family wherever keys are compared (verdicts, highlight groups). `KEY-NARROW` warns when a record
names fewer keys than `as_written` says, so a source's family is not quietly recorded as one of its members. Values of
the key role need no vocabulary entry (keys are an open set) unless the project declares classes with
members.

## Summary statements

```yaml
---
id: cl-down
kind: claim
class: cls-a                   # the atlas section that shows it (optional)
scope: {system: [cell-line-x, cell-line-y]}
supports: [a-1, b-1]
against: []
null: []
relations: {b-1: supports-narrower}   # supports | supports-narrower | claim-broader | contradicts | null | not-comparable | unchecked
---
## 文
細胞株 x と y で、compound-q は SUBA のリン酸化を下げる。
## 注
```

Each scope value must be covered by a supporting record's `about` or `conditions`, or the statement is
`GENERALIZES`. The class is computed: 食い違い when `against` is not empty; 単独 when the supports come
from one source (records with `same_data_as` count once); 共通 when they come from several sources and
several values of the context role (or several sources when no context role is declared); 条件つき
otherwise. A support from a source read only as bib, abstract or skim is `SHALLOW`.

## Gap statements

```yaml
---
id: gap-b
kind: gap
scope: {problem: eq-b, result: existence}
searches: [s-b, s-b-cited]
---
## 文
方程式 B の解の存在を扱った研究は、検索 s-b と s-b-cited では見つからなかった。
```

A gap rests on searches: each must exist and be screened (`GAP-SCREEN`); a record with a direction whose
`about` and `conditions` fall in the scope makes it `GAP-FILLED`; a search older than `[gap].max_age_days`
(365) is `GAP-OLD`; the search's fingerprint covers its query, date, ids and decisions, so a rerun or a
changed decision makes the gap STALE.

## Relations between works

```yaml
- id: rel-1
  from: src-beta            # a source, record, claim, item, or ns:id
  to: src-alpha
  type: extends             # extends | specializes | same-method | uses | improves | reproduces | contradicts | compares | other
  diff: "the case p = 2 added"
  src: src-beta             # where the relation is stated
  loc: "Introduction p2"
```

## Items and marks

```yaml
# pool/items.yaml
- {id: it-toy-a, name: Toy A, type: compound, src: src-list, ids: {chembl: CHEMBL0}, aliases: [toy-a]}
- {id: it-toy-b, name: Toy B hydrate, src: src-list, same_as: it-toy-b0}
- {id: it-toy-c, name: TC-0, src: src-list, unresolved: "no database entry under this name"}
# pool/marks.yaml
it-toy-a: {label: suppresses, by: records, claims: [cl-a]}
it-toy-c: {label: suppresses, by: user, note: "seen in a talk; to check"}
```

An item without ids or a reason is `ITEM-RESOLVE`. A mark's label comes from `[marks.labels]`; a mark
`by: records` cites claims and is anchored to them. `queue` orders the included search hits: marked items
first, then 読む (a card exists, read less than records), 取り込む (no card yet), 済み.

## Markers (inference chains)

```yaml
- id: mk-a
  class: cls-a
  stain: "phospho-SUBA (Ser5)"
  readout: "KINA phosphorylates SUBA S5"
  direction: down            # expected direction when the subject acts
  sites: [{protein: SUBA, site: S5, offset: 1, by: [KINA]}]   # offset: database numbering minus usual numbering
  chain: [ptm-SUBA-S5]
  kind: inference
  status: open               # with a note when records are missing
  note: "..."
```

`fetch.py` turns each site into a `modification` record from the database entry: the annotation at that
position and whether it names the enzyme (`by_found`); when nothing is at the position it lists the
residues whose annotation names the enzyme (`candidates`), so the numbering can be corrected.

## Coverage ledger

```yaml
'Results p1': {records: [a-1], fp: 1a2b3c4d}
'Fig. 2B': {records: [a-1], fp: 5e6f7a8b}
'Discussion p1': {none: "authors' interpretation", fp: 9c0d1e2f}
```

Every unit is taken into records or excluded with a reason; every record of the source lies in some unit;
`fp` is the fingerprint of the unit's text, so a changed text can be detected without storing it.

## Search ledger

```yaml
database: ToyIndex
query: '"compound-q" AND KINA'      # or seed: src-paper-a, direction: backward | forward
filters: "open access"
date: 2026-01-01
count: 3
ids_file: search/s1-ids.txt
ids_fp: 0a1b2c3d
items: [it-toy-a]                   # the items this search serves
terms: src-toyindex                 # source card of the service and its terms
hits: {PMID:1: {title: ..., year: 2020, doi: ..., oa: true, license: cc-by}}
decisions:
  PMID:1: {decision: include, src: src-paper-a}
  PMID:3: {decision: exclude, reason: "review article"}
```

`search.py` (OpenAlex) and `pubmed.py` (PubMed; `pmc` is the PMC id when listed, which is not an open
licence) write searches in this form with every hit undecided and keep earlier decisions on a rerun. A search without `terms` is warned about.

## Diagrams

```yaml
title: Toy cascade
size: [900, 560]            # minimum; the drawing grows to hold every element
auto_interventions: true    # items on the nodes their mechanism / target-activity records name
marks_max: 6                # marks shown per node; the rest behind a "+N" mark that opens the node
nodes:
  KINA: {xy: [150, 150], label: KINA, genes: [KINA], marks: left}   # marks: side for intervention marks
  OUT: {xy: [400, 300], label: Toy readout, kind: readout}          # entity | readout | ext
edges:
- {id: e1, from: KINA, to: OUT, type: phosphorylates, claim: cl-a}  # solid, coloured by the claim's class
- {id: e2, from: KINA, to: SUBA, pathway: PW-1}                     # dashed; check: PW-1 holds genes of both ends
interventions:
- {id: x1, item: it-q, at: KINA, claim: cl-q, side: top}
markers:
- {id: m1, at: OUT, label: p-SUBA S5, prefix: "染色：", claim: cl-b}   # or marker: mk-a (inference), basis: [records]
```

Edge types: activates, inhibits (drawn with a bar), phosphorylates, binds, produces, precedes, uses,
extends, implements, improves, other. Checks: `DIAGRAM` (ends, ids, items), `DIAGRAM-BASIS` (claim, records,
marker, a named set holding both ends, or `status: unverified`). `fetch.py --diagram-genes` writes the
pathway records of the diagram genes; choose an edge's set by reading the names of the shared ones.

Keys are generic: a node, group or item holds `keys` (alias `genes`); records name a key under
`[schema].key_role` (default `target`). An edge's `within: SET` (alias `pathway`) is checked against records
of kind `[diagram].set_kind` (default `pathways`) whose value lists named sets and whose key role names the
key; a proof map can use `set_kind = "modules"` and lemma keys in the same way.

More drawing: `lanes: [{label, y: [y0, y1], fill}]` (bands such as membrane, nucleus), node `shape` (box,
pill, ellipse, hex, diamond, outcome), `phospho: true` (a P badge), multi-line labels, edge `via` (waypoints),
`edge_labels: false`, `marks_max` and `focus_marks_max`. An arrow without basis may be drawn grey with
`status: unverified`; it is counted and named as unverified everywhere. Each arrow's panel starts with one
sentence: the author's `desc`, or 'A が B を…する' generated with how it is known (paper, database, unverified).

Selecting a group of the active highlight set lights its nodes, the arrows one step upstream and everything
downstream (`diagram_data.focus_map`), shows only that group's intervention marks and its item list (with
agreement between the group and the database targets), and dims the rest.

The reading text (`story`) is a list of paragraphs `{id, title?, text, refs: [element ids], groups: [group ids]?}`
shown beside the drawing in reading type (the layout differs from the shared single-column reading page
because the drawing stays in view): hovering a paragraph lights its elements; clicking an element marks
its paragraphs. Paragraphs with `groups` appear when one of those groups is selected; the others are the
general reading. Checks: `STORY` (refs and groups exist), `STORY-UNCOVERED` (an arrow or marker no
paragraph reads), `STORY-HEDGE` (a paragraph citing only database or unverified elements says so).

## Highlight sets and links

```yaml
# pool/highlights/<set>.yaml
title: Toy classes
groups:
- {id: ka, label: Kinase A, color: "#d62728", genes: [KINA]}
- {id: other, label: Other, color: "#7f7f7f", genes: [], scope: undefined}
```

```toml
[highlight]
default = "toy-set"
[links.shop]
label = "Toy shop"
url = "https://shop.example/search?q={base}"   # {name}, {base} (salt words dropped), {id.<db>}
```

An item belongs to a group when the group lists it or one of its genes (given by hand, or from its
mechanisms and measured-activity targets). Nodes take the colour of the active set; the reader switches
sets on the diagram page and filters items by group on the survey page.

## Sources of an item's targets

| record kind | label | from |
|---|---|---|
| `classification` | 分類 | `lit.py groups-import TABLE --set SET --item-col C --group-col G --src SRC` (value: group, keys) |
| `description` | 説明 | pages the user saved (`vendor.html`, or `vendor_pages.py`; value: keys, values, text_fp, file) |
| `mechanism`, `target-activity` | 測定 | `resolve_items.py --targets [--refresh]` (every measured target, all result pages; `target.main`, `target.classes`, `target.class_names`) |
| `effect` | 論文 | records from papers |

`lit.assignment_review(P, item)` returns the keys per source, a verdict per source against the class
(`by_source`) and an overall verdict: the sharpest disagreement any source raises, so a source that agrees
cannot hide one that does not. A source with no keys stays silent (insufficient). Automatic marks carry `sources` and `main`; the page has switches per source (分類, 説明,
測定（主）, 測定（他）, 論文). `[vendor].sections` names the description headings and `[vendor].names` adds
name → keys pairs to the vocabulary used to find targets in the text.

`lit.py highlights-from-records --set S --kind target-activity --field target.classes --depth 4` writes a
highlight set with one group per class path cut at that depth. Labels come from the readable names beside
the field (`--names-field`, default `<field>_names`, so `target.classes` → `target.class_names`); a last name
shared by two parents gets the parent in brackets, and the short code path stays in `code`.

## A catalogue or a table as the description

When the user holds the vendor's own catalogue (or any table naming what each item acts on), nothing needs
saving page by page:

```sh
L descriptions-import TABLE... --src SRC --name-col C --target-col C --text-col C [--id-col C --id-db NAME]
```

One `description` record per item (id `desc-<item>`): `keys` read from the description text, `target`/`target_keys` from the
table's own class column (kept apart — that column is usually the very classification the description is
compared against, so mixing them in would always agree), the text, the potency values and `as_written`.
With `--id-col`/`--id-db` the table's own number goes into the item's ids, so `[links.<name>]` can build a
direct product URL (`{id.<db>}`, with `{slug}` and `{base_slug}` for the name).

A table may carry a systematic corruption from a bad find-and-replace upstream. Declare the repair instead
of editing by hand; the original is kept in `as_written`, and `lit.py items-repair [--dry-run]` applies the
same rules to the items' names (the old name stays as an alias):

```toml
[[import.repair]]
pattern = "\\b([A-Za-z]{1,6})(\\d)K(?![a-zA-Z])"
to = "\\1K\\2"
note = "K and the digit after it were transposed in the source table"
```

## Pages from a site that refuses automated access

Nothing is fetched: the user's browser opens the pages. With

```toml
[vendor]
dir = "input/vendor"      # saved pages, local only
src = "src-vendor-pages"  # the source card
link = "shop"             # which [links.<name>] opens an item's page
label = "Shop"
```

`lit.py html` writes `vendor.html`: every item in the order worth doing (not yet saved, in the default
highlight set, verdict ずれ → データ不足 → 広い → 一致), a link that opens the item's page, and a box.
Under `lit.py serve`, pasting the copied page saves it in `[vendor].dir`, rewrites the records from the
saved pages and moves to the next item (`POST /api/vendor-page`, guarded by the token, which is kept in the
cache folder so it survives a restart). The page also offers a bookmarklet that posts the page the browser
is on. `[vendor].map` draws the project's diagram beside the list: the nodes the current item acts on light
up and the rest fade, so the reader sees where it acts while going through them.

When a plain HTTP client cannot reach the site but a browser can, `vendor_browser.py [--items ID...]
[--limit N] [--delay 2.0] [--refresh]` opens each item's page with Playwright's WebKit and saves the text
into `[vendor].dir`. It is a real browser asking for pages the user can open, one at a time with a pause,
not a disguise: read the site's robots.txt and its terms first and record in the source card what they say,
and do not use it when either forbids automated reading. It resumes (a page already saved with a
description heading is left alone) and starts a fresh browser when a long run loses one.

`[vendor].sections` names the description headings and `[vendor].stop_sections` the headings that end it; a
page often repeats its headings in a menu, so every occurrence is tried and the fullest body wins.
`[vendor].vocab_sets` says which highlight sets may name a target (the default set alone otherwise): a set
generated from records has groups like a whole protein family, and reading one as a target name would turn
a single word into hundreds of keys.

`[vendor].id_pattern` (a regex capturing the vendor's own number, matched against the items' `ids`) decides
which item each part of a page belongs to, so a search-results page listing several products is split and
filed correctly whatever row was in hand. Without it the page is filed by its title, or by the row, and a
warning is shown when the text does not name that item. A page record supersedes the catalogue line for the
same item (`supersedes`), so the table stays on record and the page is what counts; `P.live_records()`
leaves superseded records out. A record whose description heading was not found is marked
`from_heading: false` and warned about — usually a search-results page saved in place of a product page. `vendor_pages.py` does the same from the
command line for files already in the folder. Never disguise the client to get past a site's refusal.

## Taking in an open-access article

`pmc.py --pmc PMC… --id src-… [--figures]` reads the article's licence from its JATS XML and refuses an
article without an open licence; it writes the source card (`depth: skim`), a coverage ledger with every
results paragraph, figure and table (`todo` until decided) and, with `--figures`, the figure images into the
cache. A record shows a figure (`figure: {file, caption}`) only when the source is CC BY, CC0 or public
domain (`FIGURE-LICENSE`). Raise `depth` to `records` when the ledger has no `todo` left.

## Comments

`lit.py serve [--port 8766]` builds and serves the pages on this machine; the first URL carries a token.
Selecting text (on the diagram page, inside the panel of an element) adds a comment labelled with the
element; "save" appends the comments to `reviews/comments/<date>.md`. Without the server the comments can
be copied or exported as text.

## Atlas from public databases

`classes.yaml` lists classes with `members` (gene symbols), an optional `compounds` list of database ids
to include, `note` on how the members were chosen, `scope: undefined` for a class that is not taken in, and
`pathway: {id, reason}`, the pathway whose diagram represents the class (`id: null` with the reason when no
pathway fits). `check` verifies that a chosen pathway holds a member (`CLASS-PATHWAY`). Without a choice,
`fetch.py --diagrams` takes, among the pathways holding the most members, the one whose exported diagram is
smallest; this mechanical choice is often unrepresentative, so choose by reading the candidates.
For each member `fetch.py` records the protein entry and function text (UniProt), the lowest-level pathways
(Reactome), the subcellular location and the representative immunofluorescence image (Human Protein
Atlas), and for the class the inhibitors: compounds listed in the database's mechanism table first by
phase, then tool compounds by the number of documents that report pChEMBL ≥ 6 in a capped sample
(`activity_cap`), with median potency against every member. Salt and solvate forms are replaced by their
parent compound, which carries the activities. A compound record is per class (`cpd-<class>-<id>`); the
page marks a compound that appears in other classes, a sign of low selectivity. The selection rule and its sampling bias are
shown on the page. Potency values are cited values (`provenance: cited`); they are not checked against
the original papers.

`map.yaml` places classes (and external nodes `ext-…`) on an overview drawn by the harness; each edge
names a `basis`, a pathway that contains members of both ends, which `check` verifies against the pathway
records. The overview is the harness's own drawing; database diagrams are exported unchanged with their
license shown.

The pages are Japanese and local. Without classes, `index.html` is the survey page: items and marks (a
switch shows only marked items; hand marks are dashed), the subject × measure table from `[schema].matrix`
(an empty cell means no record, not "not studied"), summaries and gaps with their searches, relations,
the reading queue and the search ledger. With classes, `index.html` is the atlas (overview and one folded
section per class, closed at first and opened from the overview, the list or a link with `#<section>`) and
the survey is `survey.html`. Then `records.html`, `sources.html` (with depth) and `checks.html`. Each image
carries its source and license.


## The reading route

`route/<slug>/route.yaml` is the order in which a reader should meet the statements, and the glue that
carries one to the next:

```yaml
title: …            # the page's title
cover: claims       # optional: warn about statements placed in no section
intro: …            # glue before the first section
sections:
- id: s1
  title: …
  lead: |           # glue before the statements; [[id]] links to one
  items: [cl-…, cl-…]      # statements (and markers, classes, items, searches) in reading order
  diagram: dg-…     # optional: the diagram of this section, drawn in place
  after: |          # glue after the statements
```

**Glue states no new fact.** It names statements by id; the facts, numbers and directions stay in the
statements. `check` flags a number with a unit in the glue that no cited statement (or the records it
cites) carries (`GLUE-NEW-FACT`), glue with nothing cited (`GLUE-ALONE`), a statement placed twice
(`ROUTE-TWICE`) and, with `cover: claims`, statements placed nowhere (`ROUTE-UNPLACED`). A section is
anchored to the statements it places (`anchor <route>/<section>`), so rewording a statement makes the
glue around it STALE.

`read` writes `read-<slug>.html`: the glue in a serif reading column, each statement with its class, its
scope and its records folded underneath, the section's diagram in place, and a STALE mark on a statement
whose wording changed since the glue was written. The page carries the shared comment layer.

## Keeping the text our own

`leak-check --source DIR` reads every source text in a directory (in name order, as one stream, so a run
across a page break is found) and reports our own texts that share a long run with it: statements, route
glue, notes on items, and the text a record carries. English runs are counted in words (12 by default),
Japanese in characters (30). Only our own words are printed, never the source's. The report separates
**texts a reader is shown** (statements, glue, notes) from **records**, where a vendor's or an author's
sentence is often held on purpose as a quotation; `--reading-only` shows the first kind alone.

## What cites this, and what does this rest on

`impact ID...` lists everything written against an id — statements, marks, markers, diagram elements,
route sections, a record that supersedes it — and whether each was anchored to the id as it is now
(`最新`, `読み直し`, `指紋なし`). Run it before changing a record or rewording a statement.
`closure ID...` goes the other way for a statement: its records with source, locator and direction, each
source's licence, depth and terms, and for a gap statement the searches with their date and screening.


## 言いたいこと, 節 and the reader

```yaml
# pool/points/pt-….md
---
id: pt-…
kind: point
sections: [sec-…, sec-…]        # section cards in reading order (a section may also be written inline)
orders:                         # optional named orders; the reading page offers them
  短く: [sec-…]
figure: {diagram: dg-…, refs: [NODE], title: …}   # optional figure of the point itself
against: [cl-…]                 # optional: statements that cut against the point
reader: {assumed: [前提]}       # optional: this point speaks to a reader who knows these rungs
---
## 言いたいこと
one line.

## なぜそう言えるか
optional; states no fact the cited statements do not carry.

## 注
optional; shown at the foot as 「この言い分の範囲」; needed when a cited statement has records against it.
```

```yaml
# pool/sections/sec-….md  (kind: section) — a passage that reads on its own
---
id: sec-…
kind: section
title: 薬 X で経路 A を止めると、細胞 Y ができない     # names what is at stake
main: [cl-…, cl-…]             # key statements: at most [reader].max_main_per_section
also: [cl-…]                   # the rest; only in 付録 A
read:                          # the order the reader meets things
- text: |-                     # our own words; [[tm-…]] opens a word, [[cl-…]] names a statement
    …
- diagram: dg-…                # a figure of its own (refs: [NODE, e-…] crops it)
- claim: cl-…                  # a key statement of this section, with its own cropped figure and 要点
- term: tm-…                   # a word explained on its own line
---
## 注
optional.
```

Say what a figure shows and what a word means before the statement that needs it: `DIAGRAM-UNREAD`
flags a figure or statement with no sentence reading it, `POINT-READ` a statement or figure that is not
this section's or a key statement left unplaced, and `POINT-NEW-FACT` runs per section over the prose as
the reader sees it (`[[id|書き方]]` leaves only the 書き方). A section stands alone, so any order reads:
`SECTION-ALONE` flags a phrase that leans on a neighbour or on the point, `TERM-UNLINKED` is per section,
`SECTION-TITLE` wants a name in the heading. `anchor sec-…` records the fingerprints of its statements.

A statement carries `## 要点` — one sentence on what does the work in it. It is a property of the
statement, so it is written once; a section only chooses which statements are key.

`L read-point [--id PID]` (or `html`) writes `paper-<id>.html` (the reading alone, in the shared reading
layout, ending with the range, what is not said outright and what shows the opposite) and `point-<id>.html`
(the working page with the tab row and the order controls) for each point, `reading.html` (the list of
points and of sections with who uses them) and three appendices shared by the whole project:
`appendix-a.html` (全体マップ: every pathway figure, every item, every statement with records and the
said-versus-done table, what is not yet said), `appendix-b.html` (前提知識: every term card, rung by rung
in dependency order) and `appendix-c.html` (資料どうしの関係: every source with `## この資料は`, what it
covers, what rests on it, licence and depth, the relation figure, a compound × paper table and the licence
list). Opened with `?p=<point>` an appendix colours what that point used (`data-points` on every entry,
`pdata` JSON for the figures) and can show only that. A reading's own page has the tab row; `?order=name`
and `?sections=a,b` open a reading in a given order.

`L terms` lists the words; `check` adds `SOURCE-SUMMARY` (a paper or database with no `## この資料は`),
`TERM-UNDEFINED` over statements and source summaries as well as readings, and `REL` for relations, where
`type: cites` is allowed.

`against_of` is narrow on purpose: the records a statement lists under `against`, and the statements whose
records show the opposite direction under the same key (the key roles of `[schema]`: subject, system,
readout). `null` records are the statement's limits (`null_of`), listed beside it in 付録 A, not against it.

### 通読（一部抜粋）

```sh
L extract --keys                                  # the facets and values, and the orders this project can give
L extract --where target=p38 --where direction=down [--q WORD] [--order upstream] [--out FILE]
L new-section --claim cl-… [--id sec-…]           # the draft of a section for a statement (never overwrites)
```

`serve` also answers `/extract?target=p38&direction=down&q=washout&order=conflict` and the tab page
`extract.html` is the form for it. Facets: one per role the schema declares (key role → `target`, subject →
`item`, context → `system`, labelled by `[schema.role_labels]`), `direction`, `class`, `source`. A value of
the key role stands for its family (`P.key_members`), and a word of the request also finds the other names a
term card gives it. Orders: `given`, `upstream` (figures), `conflict`, `strong`, `easy` (words on more than
one rung), `newest` (sources with a year); an order the project cannot give is ignored.

The page is a reading in the shared layout with no 言いたいこと, a lead saying what was asked and how much
answers, the sections in order — cards as they are, and for a statement no section carries a 簡易 section
(`bare: true`: statement, 要点, figure, note, words opened in place, nothing new) — and the usual tail: what is
not said outright and what shows the opposite, followed by the point card that would keep it. Nothing is saved.

`[reader].extract_by = ["target"]` makes an extract for every value of the roles named, `extract-<role>-<value>.html`,
for reading without `serve`. **There is no default; ask the user which roles first** and declare only those.

### Tags and excerpts: groups of the user's own table, read whole or in part

A column of the table the user brings (a screen result, a priority) is a **tag**, not a statement of a paper.

```sh
L tags-import FILE --facet screen --label "…" --item-col item --value-col value \
    [--expect VALUE=DIRECTION …] [--untagged "…"]   # → pool/tags.yaml; names not found are listed, nothing is guessed
L excerpt suggest --from screen=down [-n 12] [ID]    # candidates, best first, with why (ID: leave out what it already holds)
L excerpt new ID --from screen=down [--label …] [-n 12] [--order conflict]   # keep the best n as an excerpt
L excerpt add ID "name or id" …                      # any item of the list, in the group or not
L excerpt drop ID "name or id" …                     # taken out and remembered (`dropped`), not offered again
L excerpt show ID | list
```

A tag is a facet of the extract (`screen=down`), with the items the table does not name as one more value
(`untagged`), so a reading of the **whole list** loses none. The page of an item-level request ends with a table
of every item — also those with no statement, which say so. `[reader].extract_by = ["screen"]` makes a reading
per value; `[reader].extract_all = true` makes `extract-all.html`, every item of the list. Excerpts in
`pool/excerpts.yaml` ({id, label, from, items, dropped, order, note}, hand-editable) each get
`extract-ex-<id>.html`. `--expect` states the direction a paper would show for a value (down → down); the
machine ranks the candidates by how many statements the pool has on the item (most first; ties by where the supporting
records differ from the table, split directions, conflicts, strength), and keeps the items with nothing yet, last. It only proposes: what is kept
is the person's choice. `check` reports an item or tag the files name that does not exist (`TAG-*`, `EXCERPT-*`).

**Weight of the pages.** A map is the same in every card of a reading; only the crop and the bright elements
differ. `paper_html.lighten` writes each map once (a `<template>`), leaves each figure as a placeholder with its
view and bright elements, and fills it in as it nears the screen (and before printing); a page that held
the map thirty times holds it once. Without JavaScript the figures stay empty. A group is never read as one
page when it is large: `[reader].chunk` (40) items to a page, `-p1`, `-p2`, …; `extract-all.html` is the index
(every item, with links to the groups and excerpts), not a page of everything.

**The group against the whole map.** A reading of items (a tag value, an excerpt) opens with the whole map
(`diagram_svg.svg(..., focus=items)`): the marks of those items lit and listed in full, every other item's mark
faded, the nodes they sit on outlined. The map with most of the items' marks is taken; none, nothing is drawn.

### What a line rests on: relation records, filled and built maps

Four footings, kept apart (a line of a map shows which): **given** — a drug on its target is the user's own table, drawn always;
**curated literature** — a target onward is a record of kind `relation` (`relations.py`, adapter `adapters/signor.py`: one record per
relation of SIGNOR — causal, signed, with mechanism, residue, species, the papers' PubMed IDs in `origin.ref`, the data licence
read on the site and kept on the source card); **the survey's statements** — what a drug does to the subject; and **nothing found** —
no line. `lit.py relations-fetch [--taxid]` reads the newest release (one cached file) and keeps the relations among the genes the
project names (nodes, classes of the list, markers, declared boxes) and from them to phenotypes. A relation record is what the
database holds; it is not that this survey checked the papers.

- `lit.py diagram-fill --diagram ID [--apply] [--max-new N] [--min-score X]` (`diagram_fill.py`): for every two nodes whose genes (or
  a node's `phenotypes`, the relation source's names) a relation joins, the line's type is the relations' (phosphorylates, activates,
  inhibits, binds; dephosphorylation, ubiquitination and cleavage are `other` with a label), its `basis` the strongest records. An existing
  line gains the records and keeps its own type and basis. Without `--apply` only a plan is printed.
- `lit.py diagram-build [--only ID]` (`diagram_layout.py`): maps from `pool/map-groups.yaml` — `classes` (a box for each class of the list,
  its genes from the gene layer), `nodes`, `outcomes`, `max_lines`. A box takes a short note under its label (`sub`) from `pool/class-notes.yaml` (`{class or box name: one line}`, written by a person or
  drafted and marked to be checked); a box with no note takes the official name of its gene from the gene layer (`[maps].notes_fallback`,
  `ncbi` by default; `none` to leave it bare). The lines are those of `diagram-fill`; the layout is layered by the
  direction of the lines (a line that would close a cycle is ignored); a box that no relation joins to another is set in a row at
  the foot and is not joined by a guess. The generated map says so in its intro. A node's `detail` names the finer map it opens.
- **The user's own results on the marks** (`tags.mark_facet`, `tags.look`): the mark of a drug takes the value the drug has in the
  tag the marks show (`[maps].mark_tag`, else the first tag): a glyph and the colour its expected direction gives (▼ red for down,
  ▲ blue for up, ＝ grey for none; `look: {value: {glyph, color}}` in `tags.yaml` overrides), a class `tg-<value>` and, under every box,
  the count of the drugs acting on it by value. A drug the table does not name is drawn plainly. The diagrams page has a button
  for each value that fades the other marks, and the box's panel names each drug's value. These are the user's measured results:
  given like the drug's target, not argued, and not a statement of a paper.
- `lit.py diagram-audit` (`diagram_audit.py`): per map the boxes and lines by footing (statement / same pathway / nothing yet) and the
  boxes alone; and the classes of the list that no map shows, most items first. `diagrams.html` opens with the same table.

### Where each map sits on the overview

The first map (or `[maps].overview`) is the overview; each other map is a part of it in detail (`overview_map.py`). Each other map has
a colour; a box of the overview holding a gene of that map carries a small square of the colour and knows its maps (`data-maps`). Above
the overview a legend names the colours, counts the boxes of each map the overview lacks, and lights a map's part (others fade); every
other map's heading has 「全体図での場所を見る」, which opens the overview and lights the same. Appendix A and the diagrams page alike.

A map declared with `kind: overview` in `pool/map-groups.yaml` is built by `diagram-build` after the other maps
(`overview_map.build`) and is the overview (`overview: true`, before `[maps].overview` and the first map). It is the whole idea at
a glance: few regions, boxes that each mean a kind of target, the main lines with their type; the drugs and the fine lines are on
the detail maps.

```yaml
dg-0-overview:
  kind: overview
  title: ...
  themes:                              # 4–5 regions by what the targets do (each map in `parts` its own region when absent)
  - {id: signal, label: ..., note: ..., maps: [map id, ...], take: [map/node, ...]}     # a theme takes the boxes of its maps (the first theme
  families:                            #   that has a box wins; `take` moves single boxes)
  - {label: name of the kind, note: what it does, desc: a sentence or two on the kind, theme: signal, members: [map/node or box label, ...]}
  outcomes: [{id, label, match: [word, ...]}]   # takes the map outcomes whose label, names or phenotypes hold a word
  max_lines: 60                        # the lines kept
  family_max_genes: 12                 # a set inside a wider one joins it, unless the wider one has more genes than this
  width: 1700
  region_maps: true                    # with themes, default on: a map for each region (below)
  region_max_lines: 70                 # the lines of a region map
  region_width: 1800                   # and its width; frame_columns: 3 boxes a row in a frame
```

- a region for each theme; under its title a button opens the region's map (below), and every box links to it (`detail`);
- under a region's title its `note` (wrapped to the region's width), on the title line the drugs acting on its boxes by the value
  of the user's tag (▼4 ▲2 ＝2, each drug once); the same under the name of a frame of a region map, its note being the kind's
  `desc` (else its `note`). A text of what a kind is, not of what the papers found; drafted ones are marked so in the declaration;
- a value of the tag chosen (the value buttons of the diagrams page, or the picker of appendix A — a tag value or any ticked
  drugs) colours the boxes on every map: a box gets the value's colour, the stronger the larger the share of the drugs acting on
  it that the selection holds; a box with none fades; each region's title says how many of its boxes have one (`3 / 5`), and a
  line above the overview says what is coloured (`overview_map.PAINT_JS`; the boxes carry `data-items` and `data-reg`);
- the region maps (`<overview id>-<n>-<theme id>`, or a theme's `map_id`; `region_of: <overview>`): the second level matches the
  first, one map a region. A box of the overview opens into its targets (one box for each set of genes the maps hold, its name
  and short note from the maps or the official gene name), in a frame named by the kind and placed in the order of the region on
  the overview; the lines target to target as on the overview (map lines first, then relation records, at most
  `region_max_lines`), the outcomes the map lines end in at the foot; the drugs marked (two on a box, the rest in 「他 n 件」 and
  the panel). The maps of a theme are then of two kinds. One built from this declaration (`classes`, `nodes`) is absorbed into
  the region map and written with `source_only: true`: kept as a source of the overview, not loaded into the pages. One written
  by a person (a topic: a pathway read from papers) stays as a third level; a frame holding one of its targets has a button that
  opens it. The pages list the overview first, then the region maps, then the topic maps. A region map that is gone after a
  rebuild of fewer regions is removed;
- a box for each kind: a declared family is one box labelled by its name, its members on the small line under it and in the
  panel, its note in the description; other boxes with the same genes are one, and a set inside another of the same theme joins
  it. Classes of the list no map shows go in a region of their own, so every target of the list is in some box;
- lines box to box with their type, drawn as on every map (a statement solid, a pathway dashed, records dashed, unverified grey):
  the lines of the maps first (a statement, then a pathway, then records), then the relation records between boxes (one line a
  pair; inside a region at most `max_lines/5`), at most `max_lines`; a line ending in a map outcome goes to the overview outcome
  whose words it matches;
- inside a region the boxes are in the order of the depth of the statement and pathway lines (a source of many lines first), in rows;
- `marks: counts`: no drug marks and no data for them; under a box the counts of the drugs acting on it by the user's tag (▼▲＝).
- `check` warns `OVERVIEW-MISSING` (a class of the list with no box on it), `OVERVIEW-STALE` (a box of a part not on it: a part
  changed after the overview was built; run `diagram-build` again) and `REGION-STALE` (a region without its map, or a gene of the
  overview on no region map). `diagram-audit` prints the first. A statement is never placed
  on the overview (it goes on a detail map).

### Where a kind and a region sit: Reactome, and the draft of an overview

The position of a box rests on an open source; its lines may stay coarse (`map_ground.py`). From the Reactome memberships of the
genes (`pathway-sets` records) and the hierarchy (ReactomePathwaysRelation.txt, ReactomePathways.txt and the gene counts of
NCBI2Reactome_All_Levels.txt, CC0; fetched by `pathway-sets --source reactome` or `map-draft` into `<cache>/reactome-tree.json`;
a build never fetches):

- a kind (`reactome` on its overview box): greedily the Reactome pathways holding the most of its targets, a smaller one first on a
  tie, never a top level nor one of more than 600 genes, at most three, a later one adding at least two genes; `unplaced` are the
  targets the species' mapping lacks (said so, not hidden). Shown in the box's panel, under the frame of its region map
  (〔Reactome：…〕) and in the reading;
- a region (`reactome`): the top levels holding at least a fifth of its mapped targets, shown under its title;
- `placement_off` and `check` `KIND-PLACE`: a kind whose top level is not one of its region's (and no region top holds half as
  many): move it (its family's `theme`) or keep it and give the reason in the family's `placed:` — the reason then shows under
  the box, under its frame and in the reading (「置き場所：…」), and the warning goes. A family with `foot: true` sits in a row of
  its own at the foot of its region on the overview and as the last frame, on a shelf of its own, on the region map (a kind the
  region's flow ends in, say).

`lit.py map-draft [--regions 5] [--apply]` drafts the declaration from the list and Reactome alone: a class goes to the
pathway just under a top level that holds most of its genes; classes sharing it are a kind (at most 8 classes, else split); a
kind goes to the top level of its pathway; the largest `--regions` top levels are the regions, the rest go to 「そのほか」; kinds
of one class in a region are merged into 「…のそのほか」. The names are Reactome's: rename them and add `note` and `desc` before
use. With `--apply` and no overview in `pool/map-groups.yaml` it is written there and built; otherwise it goes to
`pool/map-groups.draft.yaml` to compare.

### 通読（地図の順）: the survey read in the order of the maps

`reader.html` (`map_read.py`), the first tab of the reader when an overview is built.
One column of text, the map of the part being read pinned beside it: an opening (how many targets, regions and kinds, what the
positions rest on, the drugs by the user's tag), then a section a region (its note, its kinds, its drugs, the Reactome top levels,
its main lines inside and out, in words: 「A → 進める B（論文の文）」), then a section a kind in the order of its region map (what
it is, where Reactome puts it, a table of its targets with their drugs by tag, the lines that leave it, the statements whose
targets it holds most — common ones first, four shown and the rest folded —, the targets no statement speaks of yet, and its
topic maps). Scrolling lights the section's region or frame on the pinned map and brings the map close to the frame. Generated
whole; nothing is written for it by hand.

### The reader: the reading side of the site, apart from the working pages

The pages a person reads — 通読（地図の順） (`reader.html`), 通読 (`reading.html` and `point-<id>.html`), 通読（一部抜粋）
(`extract.html`) and 付録 A–C — are written in the reader's frame (`atlas_html.page(..., reader=True)`): the project's title, the
row of the reader's tabs (`reader_html.tabs`, the tabs the project has from `reader_html.tabs_of`: 通読（地図の順） with a built
overview, the rest with maps and statements; 通読 is called 通読（言いたいことの順） beside the map-order one) and one small
「作業用のページへ」 at the top right back to `index.html`; none of the working links. Every working page (調べ, 記録, 資料と利用条件,
検査, 図, 遺伝子…) has 「通読で読む」 at the top right into `reader.html`, and the working row no longer lists 通読. Without an
overview `reader.html` is the list of readings, so the reader always opens at `reader.html`. The paper form of a reading
(`paper-<id>.html`, 通読だけ) keeps its own plain page.

### Pathway clusters of a screen's groups

`lit.py pathway-sets [--source reactome wikipathways go-bp signor]` (`pathway_sets.py`): the memberships of the genes of the gene layer, in
the species of `[genes].organism`, from four open sources fetched once into the cache — Reactome all levels (NCBI2Reactome, CC0),
WikiPathways GMT (CC0), GO biological process direct annotations (the species' GAF; CC BY 4.0; names from go-basic.obo; no propagation),
SIGNOR pathways (CC BY-SA 4.0). One record of kind `pathway-sets` a gene and a source (`pool/records/pathway-sets-<source>.yaml`).

`clusters.html` (`pathway_clusters.py`; `[clusters] tag, min_targets, top`): the unit is the target (the class of the list the table
gives a drug, with its genes from the gene layer); a drug carries its group to its target; a target with drugs of several groups carries
them all and shows them. Background: the targets the screen tested. Per pathway and group: n, the share n / N of the group's targets,
a one-sided hypergeometric p against the other tested targets and its BH q within source and group. The q orders the looking; with
tens of targets it is weak, and the counts and the targets themselves are the result.

### The gene layer and the marker panel

A target is a protein, an enzyme or a class of them. The gene layer is a separate table joined to it, so that an RNA-Seq of a treated
culture can be read against the genes the project's targets and markers come from.

- A class's genes are its own: the family named like the class in `vocab.yaml`, else the plain names its statements carry for it (a
  combined label such as "A + B" or "A（B 経路）" is skipped), else the genes of its items' mechanisms. A drug's other targets are never a
  class's genes.
- `pool/target-genes.yaml`: `{class of the list or target name: [GENE, …] | {genes, note} | {none: reason}}`, written by a person
  (a note saying 要確認 is shown beside the class on the gene page). `genes.class_genes` takes, for a class without an entry, the
  members of a family named like it in `vocab.yaml` and the genes of its items' mechanisms; a class that still has none is listed on
  `genes.html` as not decided.
- `lit.py genes-fetch [SYMBOL…] [--again]` (adapter `adapters/genes.py`, NCBI Gene through E-utilities; three requests a second, long
  series at night US Eastern): the official symbol, Entrez ID, name, aliases, chromosome and band and the RefSeq summary of the gene
  in `[genes].organism`. An exact symbol is taken; a name found only as an alias is taken only when exactly one gene carries it, and
  marked; otherwise the gene is recorded as missing with the reason (state the official symbol in the table). The source card
  records what the NCBI policies page says about reuse, and what it does not say.
- `genes.html`: one row per gene (symbol as the project writes it and in the species, name and summary, aliases, position, diagram
  boxes, classes, drugs, statements and records that name it, external link); the diagram's node panel links its genes to it.
- `pool/marker-panel.yaml` → `markers.html` (`markers_panel.py`): the markers by stage, and for each the records whose readout matches
  its patterns, counted by direction, with the operations that moved it down and up most often. A marker that is not a gene (a
  morphological score) has no genes. Stages and notes are the field's placement, not a result of the pool.

### The request form: drugs are ticked, targets are the result

On the 通読（一部抜粋）tab the thing a person ticks is the **item** (the drug, compound, …): every item of the list, with or
without statements (the names the papers use that are not on the list come after, closed). A value of a tag (the screen's
up / down / …) is a helper: choosing it ticks the items it marks now (`excerpt.marked`: the items kept in the value's
excerpt, so what was taken off in the 作業台 stays off) and the person unticks or ticks single items; the helper is not
sent, the request is the items. Under the ticks a table of what the ticked items are (their tag, the target the list gives,
the targets the papers name, how many statements) is redrawn at each tick. A reading built from the request starts with
the relation table (`relation_block`): drugs under the target the list gives them (or by drug: `rel=item`), with the
target the statements name beside it and a column saying whether the two agree (`relations`: 一覧の標的どおり / 文献の標的は別 /
標的を言っていない / 文なし). The list's target and the papers' target stay in separate columns: they can differ, and that is
a finding. `rel` is a part of the request, not a facet. The ticks of the form are per request and are not saved; what is
saved is the marks of the 作業台.

**付録 A opens with the same picker** (`picker.bar`): the tag values as helpers, the drugs as an open list of ticks, and the
table of what is ticked. What is ticked narrows the maps of A.1 (drawn with `dynamic=True`; the marks of the ticked items are
placed by `diagram_svg.PLACE_JS`, which the 作業台 uses too), the rows of the items table (`tr[data-item]`) and the statements
(`.ent[data-items]`, also in a body read when its fold is opened: `apkApply`). Nothing ticked: everything shown. The ticks are
read from the marks of the 作業台 and are not saved.

### 作業台: switching groups on one page

`[reader].workbench = true` writes `workbench.html` (and `/workbench.html` under `serve`, which reads the excerpts as they are now).
Loading a page per group is slow however light the page, so the groups are **data on one page** and the page holds one
thing that changes: **the set of marked items**. A tag value marks every item it holds, until a person takes some off or
puts others on; that choice is kept in the excerpt bound to the value (an excerpt whose `from` is that one value — made
at the first change if none exists, `excerpt.for_tag`, or by `L excerpt new … --all`). The machine's candidates (the
first `excerpt.CAND` by how much the literature says) are only shown as 候補 on their rows. Excerpts of other shapes are
groups of their own. From the marked set the page redraws everything at once, with no reload and no request to wait for:
the check on each row of the table (every item always listed; 印のあるものだけ表示 narrows it), the count, the
marks on the map and the cards.

- The map is drawn once with every mark of every item written, hidden, in a stack for its node (`diagram_svg.svg(...,
  dynamic=True)`: `g.marks-dyn > g.stk > g.mk`); the page shows the marks of the marked items and places them in each stack
  (`place`, the server's arrangement: rows of three, up to 14, then 他 n 件; a mark that would cover a node or another stack's mark is moved on, outward for top and bottom, up and down for left and right), outlines the nodes they sit on,
  and fades the rest. Removing an item removes its marks and re-places the others.
- The table is written once; the cards are cut into shards of about 300 KB (`wb/shard-N.js`, plain scripts so they load
  from a folder too, `wb/meta.json` says which item is in which) and a shard is loaded only when a card nears the screen.
- A check posts in the background to `/api/excerpt` (token as for comments; `{id}` or `{tag: [facet, value]}`, `action`
  add / drop). If the post fails, the mark is put back and the reason shown. A file opened without the server changes
  the screen only and says so. Clicking a mark or a name goes to that item's cards.
- The group pages and `extract-all.html` stay as the complete, shareable versions (they carry what each reading does
  not say outright).

**Large closed sections read when opened.** A closed fold of 付録 A larger than `reader_html.LAZY_MIN` (200 000
characters; in the project: the items and records, the statements, the ledger) keeps its body in `ap/<id>.js` and the page
holds a placeholder. The body is read when the fold is opened or when a link (`appendix-a.html#a-<id>`) points into it —
the page carries a small map from each anchor to its section — and the reading's colouring (`?p=`) is applied to what
arrives; the count of what a reading used is taken over the whole at build. Small projects stay one file. The scripts
load from a folder as well as from the server; the page and `ap/` must stay together.

```sh
L pages [--budget MB] [--top N]        # the weight of the pages written; exit 1 when one is over `[reader].page_budget_mb` (3)
```

`html` prints the pages over the budget at its end. Three more
things that were too heavy and are now read when asked for: the **element data of a large diagram** (`dg/<id>.js`, read when an
element of that diagram is first shown or a deep link points at it; `diagram_html.LAZY_DATA`), and the **large sections of the
survey page** (`sv/<id>.js`, closed folds read when opened or when a link points into them: `reader_html.lazy_section`), and the **table of records** (`rc/rec-table.js`, the same way). The
limit for a fold is `reader_html.LAZY_MIN`; a small project keeps one file. Two causes found so far, both avoidable by construction: a figure
repeated in every card (write it once), and a table of every item by every readout, which is mostly empty cells (make
the columns the readouts that more than one item shares and keep the rest in each row's own cell, as `matrix_section`
does). A reading of a value no longer asked for is deleted at build, so stale pages do not stay and count.

Measure, do not guess: after building, open the page in WebKit at 1440 and 390 px, record the load time and the time a
switch takes, and run `L pages`. A page that holds the same large thing more than once, or all the cards at once, is the
fault to look for first.

### Pathway: what the statements' targets are in
`pathway_table.py` puts the statements and the pathways together. A statement's target stands for genes (the
family in `vocab.yaml`); the project's `pathways` records (Reactome, from the genes' UniProt entries, fetched
with `fetch.py`) say which pathways each gene is in. For every pathway: the genes among the statements'
targets, the statements about them, and which way their records go — split by whether the statement's
operation **reduces** or **raises** its target (read from the intervention: a list item by what the vendor and
ChEMBL say it does, any other by its name and the note in `vocab.yaml`; unknown ones are counted apart). It
is a count of what the survey holds, not a claim about the pathway: a gene sits in many pathways and the same
statement is counted in each. `lit.py pathways` prints it; A.5 of the first appendix shows it, with a matrix of
pathways by target genes and a switch that hides pathways named for a disease, a mutation, an infection or an
immune cell. When pathways exist, they are also a facet of 通読（一部抜粋） (`pathway`, the most-cited ones that are not
disease-named; list it in `[reader].extract_by` to make a page for each).

### Rows of 付録 A: said against done

| type | meaning | where it comes from |
| --- | --- | --- |
| 一致 | the sentence and the record name the same thing | the record's readout appears in the statement |
| 代理 | something else was measured in its place | the readout does not appear in the statement |
| 選択 | the experiment fixed what the sentence leaves open | every `conditions` entry; the context role |
| 外 | the sentence does not cover it | no `n`; provenance other than primary; `same_data_as` |

Add rows by hand in a statement's `## 対応` table (`言っていること | 実際にやったこと | 型 | 注`).
`[schema.role_labels]` gives the roles and condition keys their names in the reader's language.

### 用語: words the reader may not have

```toml
[reader]
audience = "生命科学を学び始めた数学者"   # who the reading is for (free text, shown nowhere but kept)
levels = ["前提", "分野"]                 # rungs, first rung first; a card with no level sits on the last
assumed = []                              # rungs the reader already stands on (a point may override)

[terms]
shared = "/…/shared-terms"                # optional: cards and stencils.yaml kept between projects
```

```yaml
---
id: tm-…
kind: term
title: 用語 T          # the word as the reader meets it
aliases: [term-t, …]     # other ways it is written
covers: [T1, T2]           # vocabulary entries this card explains
level: 分野                   # a rung of [reader].levels
uses: [tm-a, tm-b] # the words its 説明 leans on: opened inside this one, read before it
sources: [src-…, …]           # where we read it: an open database entry or a paper taken in
sketch: {size: [360, 110], parts: [{stencil: protein, at: [180, 50]}, {kind: dot, at: [180, 80]}]}
caption: 一本のタンパク質（ポケットにアセチル基が入る）
---
## 説明
two or three sentences: what the thing is, and what it does in this project's story. It must stand
alone: every word it uses is either on a rung the reader knows or in `uses`.

## もっと言うと
optional: the long form, shown in 付録 D.
```

`[[tm-id]]` or `[[tm-id|書き方]]` anywhere in our text opens the explanation in place, with its drawing and
the words under it (`uses`, one level deep); 付録 D lists the cards rung by rung and, within a rung, every
word before the explanations that use it (a cycle is `TERM-ORDER`). Checks: `TERM-TEXT` (no 説明),
`TERM-SOURCE`, `TERM-LEVEL`, `TERM-USES` (unknown card), `TERM-RUNG` (leans on a higher rung),
`TERM-CHAIN` (the short form names a word `uses` omits), `TERM-ORDER`, `TERM-TWICE`, `TERM-LINK` (a link
inside an explanation, which does not open), `TERM-SKETCH`, `STENCIL`, `TERM-SHARED`, `TERM-UNDEFINED`
(a word of the project's vocabulary used with no card) and `TERM-UNLINKED` (a card the reading never
opens; none for a rung in `assumed`). `[reader].explain_roles` chooses which roles of `pool/vocab.yaml`
are watched and `[reader].require_terms = false` turns the last two off. `L terms` lists the cards.

`pool/stencils.yaml` names the shapes of a field out of the harness's geometry
(`rect round ellipse line wave spiral dot arrow brace text`):

```yaml
protein:
  label_at: [0, 4]            # where a label given at the call goes, relative to the stencil
  parts:
  - {kind: wave, at: [-150, 0], len: 300, amp: 4}
  - {kind: round, at: [-55, 0], w: 70, h: 30, fill: "#fdf3e3"}
```

Coordinates are relative to the stencil's centre and scale with `scale`; a stencil may use another. A
drawing is our own picture of an idea and is not evidence; a drawing that makes a claim about the
subject is a diagram card.

A section heading must contain a name (a term, an item, a vocabulary entry): `POINT-TITLE`.

### 言い方の表: writing the way the field writes

```yaml
dir: /…/corpus/text          # the corpus itself, outside every Git
corpus:
- {id: …, title: …, url: …, license: …, license_url: …, terms_url: …, checked: YYYY-MM-DD,
   kept: which part of each text was kept, files: N, note: how it was taken in}
avoid:
- {word: 合図, instead: シグナル, corpus: {合図: 0, シグナル: 136}, why: 比喩で言わずそのまま呼ぶ}
prefer:                       # the field's frames, with their counts; for writing, not checked
  つなぐ: ["を介して（33）", "を制御する（40）"]
```

`L wording` compares our reading text (statements, points, their prose, terms, glue) with the corpus
and prints two lists: words we use at least twice that the corpus never uses, with where we first used
them, and frames frequent in the corpus that we never use. The table is written by hand from that
report, so every row carries the counts that justify it. `check` then warns `WORDING` for each place a
word of `avoid` appears, and `WORDING-CORPUS` when the corpus is recorded without its licence or terms.
Take a corpus in only under the same rules as any other source, keep the originals outside every Git,
and run `leak-check --source <corpus dir>` so that writing like the field stays short of writing its
sentences.
