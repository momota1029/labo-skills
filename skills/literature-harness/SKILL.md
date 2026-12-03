---
name: literature-harness
description: Survey what the literature says about the items of a list (compounds, genes, materials, equations, methods, anything) — collect conditional results from papers and openly licensed public databases as sourced records under roles the project declares; state summaries that cite them, classified as common, conditional, conflicting or single-source, and gap statements backed by a search ledger; keep relations between works, marks on items, depth of reading and a reading queue; cite and be cited by method-harness and writing-harness through fingerprints; export .bib; build local Japanese survey and atlas pages. Use for prior-work investigation and cross-paper evidence tables; read one mathematical method paper deeply with method-harness instead.
---

# Literature harness

Keep evidence as **records** and let every statement cite them. A record is one result, about the roles
the project declares, taken from one place in one source. Summaries, gap statements, marks, relations and
pages are built from records and searches and become STALE when what they cite changes. The mechanics
follow [method-harness](../method-harness/SKILL.md) (cards, fingerprints, anchors, STALE,
`fingerprints`) and the pool-and-route idea of [book-harness](../book-harness/SKILL.md). See
[the harness reference](references/harness.md).

## Division of work

| harness | role | unit |
|---|---|---|
| method-harness | read one paper deeply: proofs, code | theorem, proof and code cards |
| literature-harness | read many works widely and without omission: prior work, effects across papers | records, relations, summaries, gaps |
| writing-harness | the author writes | the author's statements and theorem cards |

Every harness prints `{id: fingerprint}` with `fingerprints`; a citing harness declares the other as
`[evidence.<ns>]` in `harness.toml` and cites `ns:id` with an anchor. A paper read in method-harness is a
source here with `depth: method`; its records cite the method cards (`provenance: method-reading`,
`ext`). The author's own results enter as records of a `type: own` source citing writing-harness cards,
so that `compare` lists the nearest prior results and where they part. writing-harness cites this
harness's summaries and gap statements the same way. Book projects may join later on the same contract.

## Start or resume

1. Find the project (`harness.toml`). Create one with `lit.py --root <dir> init` (`--root` comes before
   the command) and declare `[schema]`: the roles a record is about, the `key` that finds conflicts, the
   `subject` role holding an item, the `context` role whose variety makes a summary 共通, the `required`
   roles, the `directions` and their labels; and `[marks.labels]`. Keep fetched data, PDFs, OCR and images
   in local storage outside every pushed Git (`[paths].cache`).
2. Run `check` and `status`. Report errors, STALE items, unscreened search results, shallow sources,
   open markers and conflicts before new work.

## The list and marks

- Import the list with `items-import FILE` (one name per line or R's printed vector), citing a
  `type: list` source (`access: own`). Resolve each item to database ids or record why not
  (`unresolved`); keep variants apart unless they are the same thing (`same_as`). For compound names,
  `resolve_items.py` looks the names up in ChEMBL exactly (salt words dropped), never guesses between
  several parents, and lists the mechanisms.
- A mark is a label from `[marks.labels]` on an item. `by: user` is the reader's judgement and is shown as
  such; `by: records` cites the summary statements that support it and goes STALE with them.

## Sources, depth and terms

- Take in only sources that are openly accessible and whose terms were read on the official page
  (`access: open`, `url`, `license`, `license_url`, `terms_url`, `checked`, `release`); the user's own
  list and results are `access: own` and are never pushed. Paywalled, private, login-gated or unclear
  sources are not taken in; free viewing alone does not establish reuse. A substitute names why the
  original was replaced and stays `SUBSTITUTE-UNCONFIRMED` until the user confirms it. Follow
  [literature intake](../reading-reference/references/literature-intake.md).
- Record how far each source was read (`depth`: bib, abstract, skim, records, method). A statement that
  rests on a source read only as abstract or skim is `SHALLOW`. A source taken into records keeps a
  coverage ledger: every results paragraph, figure panel, table and supplement item is taken in or
  excluded with a reason, with a fingerprint of its text.
- Keep `authors`, `year` and `doi` on paper cards; `bib` writes the bibliography from them, with the
  version, and leaves retracted works out.
- Identify the client to services only by a generic name; never send the user's name or address.

## Records

- Record what the source reports, in its form: `about` under the declared roles, `conditions`, the
  direction (null results included), the value and unit as printed (`raw`) with any `conversion`, `n`
  and error. Every record has `src`, `loc` and `extraction`; a `figure-read` value records the method,
  calibration and error. Separate measurements (`primary`), cited values (`cited`, `origin.ref`),
  database content and method readings; mark re-reported data with `same_data_as`.
- Use `vocab.yaml` and the items for canonical names; conflicts are found by exact keys.

## Statements, gaps and relations

- A summary (`kind: claim`) states its scope and cites `supports`, `against`, `null`. A scope value no
  supporting record covers is `GENERALIZES` — the overstatement of prior work that an introduction must
  avoid. The harness classifies it as 共通, 条件つき, 食い違い or 単独; for conflicts it lists the
  condition fields that differ, and an explanation drawn from them is labelled as a guess.
  Where a record goes: `supports` shows the claim's own direction and readout; `against` shows the opposite
  under the same key; `null` found no change; `context` carries a caveat or a neighbouring fact that the
  point or the note states but that is none of these (a viability or cell-number record beside a
  differentiation claim). Only `supports` and `against` set the class; all four are anchored, grounded and
  reviewed.
- A gap statement (`kind: gap`, "no work found on …") cites searches, not records. Its searches must be
  fully screened; a record inside its scope is `GAP-FILLED`; a search older than `[gap].max_age_days` is
  `GAP-OLD`; a changed search makes it STALE. Show the query and date beside it.
- A relation between works (extends, specializes, same-method, uses, improves, reproduces, contradicts,
  compares) names the source and locator where it is stated (`src`, `loc`) and what differs (`diff`).
  Comparing hypotheses (narrower, wider, incomparable) is the reader's judgement with its locator; the
  harness does not decide it.
- A marker built from database annotations is an **inference** (`kind: inference`), not an observation;
  it stays out of summaries until literature records support it.

## Searches and the queue

Record each search in `search/<id>.yaml`: database, verbatim query or seed and direction for a citation
walk, filters, date, count, a local ids file with its fingerprint, the items it serves, the source card
of the service's terms (`terms`), and a decision with a reason for every hit (`src` once a card exists).
`pubmed.py` (NCBI E-utilities) and `search.py` (OpenAlex keyword and citation searches) write
searches into the ledger with one line of bibliographic facts per hit and no abstracts; confirm the
service's terms and its limits first (NCBI: three requests a second, long series at weekends or at night;
OpenAlex without a key: a small shared daily budget), and do not register an e-mail address or key in
the user's name without asking. `search-diff` compares a rerun. `queue [--marked]` lists what to read next, marked items first.

## Diagrams over the literature

A diagram (`pool/diagrams/<id>.yaml`) is a map of statements, not a picture: every box, arrow, intervention
mark and readout marker cites a summary statement (`claim`, drawn solid and coloured by its class) or only
database records, a shared pathway (`pathway`, checked to hold genes of both ends) or an inference (drawn
dashed). An element without a basis is an error. Clicking an element shows beside the drawing the
statement, the supporting and opposite records with source, locator, conditions and values, figures of
openly licensed sources, cards of other harnesses and related search hits not yet read; the panel is
where the reader comments. With `auto_interventions`, items are placed on the nodes whose genes their
mechanism or measured-activity records name. Keep the database skeleton dashed until papers are read;
the drawing then shows how far the reading has come. Lay out boxes by hand for readability.

**Edge by edge.** `lit.py edge-search --diagram ID` makes one PubMed search for each edge that no statement stands on yet
(the names of its two ends, `names` and `genes` of the nodes, with `[edge_search].context` and `cap`), writes it into the
search ledger with `edges: [{diagram, edge}]`, and the element panel then says what was searched for that edge, how many
were found and how many taken in; an edge nobody found papers for stays dashed and is a gap. Screening stays a decision
with a reason for every hit; taking in stays with licence checks. `--oa` searches PMC's open-access subset instead (every hit has a licence to read; hits there are ranked by date, not by relevance, so choose by title and keep general-biology hits out unless they name both ends); `--no-context` leaves the project's context out for an edge of general biology. State the capacity (papers in all, papers per edge) before
taking in, and say what the licence check refused.

Highlight sets (`pool/highlights/<set>.yaml`: groups with a label, a colour and genes or items) colour
the nodes and the items on every page; the reader switches sets on the page, so a different grouping (a
vendor's catalogue classes, a pathway, one's own list) needs only another file. Every page also splits by
one group of the set: the diagram shows that group's marks alone, and the intake page leaves that group's
items in the list and lights its keys on the map, so one target can be worked through at a time. `[links.<name>]` url
templates (`{name}`, `{base}`, `{id.<db>}`) give each item links to outside pages; they are links only,
and nothing from those pages is copied unless its terms allow it.

## Where an item acts: sources and verdicts

A catalogue's class for an item can differ from what its description, the measurements or the papers say.
Keep each as its own records: `classification` (a class from the user's table, `groups-import`),
`description` (a vendor's or author's statement, from pages the user saved, `vendor_pages.py`),
`mechanism` and `target-activity` (database; every measured target is kept, the strongest human ones marked
`main`) and `effect` (papers). `assignment_review` compares them with the class: 一致 (the main targets lie
in the class), 広い (in the class and outside), ずれ (outside), データ不足 (no source beside the class); the
main targets are the description's, else the main measured ones, else the papers'. It decides nothing about
which source is right. Diagrams draw each mark in the style of the strongest source that placed it, the
reader chooses which sources to show, and the panel lists every source, the verdict and the targets that
are not on the map. A record names what its source named: declare families of keys in `vocab.yaml`
(`fam: {keys: [K1, K2, …]}`) and keep the wording in `as_written`, so a paper's family is not recorded as one
member (`KEY-NARROW`). Keep all data; filtering is the reader's: highlight sets can be built from any record
field (`highlights-from-records`, for example protein classes at a chosen depth).

## What you want to say, and the reading it makes

A survey is not a pile of statements: it is **one thing a person wants to say**, and the statements are
what makes that case. `pool/points/<id>.md` (`kind: point`) holds that one line (`## 言いたいこと`, with
`## なぜそう言えるか` and `## 注`), the **sections** it places in an order, and optionally a figure of its
own (`figure: {diagram, refs, title}`) and named orders. The point is the only thing that changes from
reading to reading; the rest is a pool of cards.

**A section is a card that reads on its own** (`pool/sections/<id>.md`, `kind: section`): a heading that
names what is at stake, our own running text, the statements it places and the figures it reads. Its
`read` list is the order the reader meets things — `text` (our words; `[[tm-…]]` opens a word,
`[[cl-…]]` names a statement), `diagram` (a figure of its own), `claim` (a key statement, drawn with its
own cropped figure, then the statement and its 要点), `term`. At most `[reader].max_main_per_section`
(default 2) statements are key (`main`); the rest sit only in the appendix (`also`). A statement carries
its own **`## 要点`**, written once and the same wherever it appears.

Because a section stands alone, **any order reads**. A point lists its sections (`sections: [sec-a, sec-b]`)
and may offer named orders (`orders: {短く: [sec-a]}`); the reading page has a selector for them, ↑↓ buttons
to move sections, and a button that copies the current order as a `sections:` line, and `?order=name` or
`?sections=a,b` in the address opens one directly. The same section is placed by several points. The
checks hold a section to that: it may not lean on another section or on the point (`SECTION-ALONE`:
「前の節」「この通読」「最初の例」…), opens the words it uses itself (`TERM-UNLINKED` is per section — an
opening in another section does not count, because it can move), names its subject in its heading
(`SECTION-TITLE`), reads every figure and statement it shows (`DIAGRAM-UNREAD`), carries no number its
statements do not (`POINT-NEW-FACT`), and is anchored to its statements (`STALE` when one is reworded). A
point states no number its statements do not carry, does not place a section or statement twice
(`POINT-TWICE`), names only its own sections in an order (`POINT-ORDER`) and does not hide what cuts against
it (`POINT-AGAINST`).

**Pages.** `read-point` (or `html`) writes, per point, **the reading alone** (`paper-<id>.html`) and **the
working page** (`point-<id>.html`), and three appendices that belong to the whole project, each written once.
`reading.html` lists the points and the sections and opens either, and every named order of a point.

- **通読だけ** (`paper-<id>.html`): the reading as a paper, in the layout writing-, book- and
  method-harness share for reading (`labo_tools.reading_page`: serif type, adjustable size and line length,
  light and dark, contents, comments that carry the card id; a plain copy of the layout if the checkout
  lacks it). The point is the title, the reason the lead, the sections the sections, a key statement a card
  with its figure and 要点, and the claim closes with its range (`## 注`), what it does not say outright and
  what shows the opposite. No tabs, no controls; arrows lead into the appendices, which lead back
  (`?order=name` and `?sections=a,b` choose the order).
- **付録つきで読む** (`point-<id>.html`), the working page: the same reading with the tab row, the order
  selector, ↑↓ and the copy button:



  the point, the optional figure, the sections in order, and at the foot what this reading does not say
  outright — every row of the said-versus-done table that is not 一致, by type, each linking to the
  statement's own table.
- **付録 A　全体マップ** (`appendix-a.html`): every pathway figure; every item with its marks and the
  record table; every statement with its records, direction, conditions, what it says against what was
  actually done (一致 the same thing / 代理 a stand-in was measured / 選択 the experiment fixed what the
  sentence leaves open / 外 the sentence does not cover — rows come from the roles, conditions, `n` and
  provenance the records carry, plus a `## 対応` table by hand) and the readings that use it; and what is
  not yet said (gap statements, statements on no figure, statements no reading uses, the queue and the
  search ledger).
- **付録 B　前提知識** (`appendix-b.html`): every word the project explains, rung by rung, each after the
  words its explanation leans on, with its drawing, long form and where it was read. Its completeness is
  judged against everything we write (`TERM-UNDEFINED` over statements, source summaries and sections), not
  against one reading.
- **付録 C　資料どうしの関係** (`appendix-c.html`): every source — what it is (`## この資料は`, our words;
  `SOURCE-SUMMARY` if missing), what it covers (counted from its records), what rests on it, its licence,
  depth and where the terms were read — then the relations as a figure (the same data, citation,
  contradiction, the same compound or system, the same references) and a compound × paper table.

### 通読（一部抜粋）: a reading assembled from a request

A point is a reading someone stands behind. An **extract** is what you get by saying what you want to see —
the tab 通読（一部抜粋） (`extract.html`, `lit.py extract`, and `/extract?…` under `serve`). It selects
statements by the facets the project's schema offers (each role it declared, labelled by `role_labels`,
plus direction, class 共通 / 条件つき / 食い違い / 単独 and source; a family of the key role takes its
members), and by words (a word also finds the other names a 用語 card gives it). The sections whose key
statements match are used as they are; for a matching statement no section carries, a **簡易** section is
drawn from its card — the statement, its 要点, its figure, its note and the words it uses opened in place,
with no new text. The order is chosen from those the data supports: along the map (when there are figures),
conflicts first, strongest first, easiest first (when words span rungs), newest sources first (when sources
have a year), or the cards' own order. The extract claims nothing — no 言いたいこと — says what was asked and
how many statements and sections answer, and closes with what it does not say outright and what shows the
opposite, computed as for any reading. A good extract is promoted: the page prints the point's card
(`sections: […]`) and `new-section --claim cl-…` writes the draft of a section for a 簡易 one — a place to
write, which the checks do not pass until it is written.

**Ask before pre-generating.** Extracts can be made ahead for every value of a role so that they read
without `serve` (`[reader].extract_by = ["target"]`). There is no default: when starting a project ask the
user which roles, if any, to make them for, and write only those. A project that declares none still has
the tab and the live route.

**Groups of the user's table.** A column of the table the user brings (a screen result: up / down / NS) is
kept as a tag (`tags-import`, `pool/tags.yaml`) and asked for like any facet; the items the table does not name
are one more value, so a reading of the whole list leaves nothing out (`[reader].extract_all`). An **excerpt**
is a few items of a group (`excerpt suggest / new / add / drop`, `pool/excerpts.yaml`): the machine proposes
by where the pool differs from what the table says, conflicts and strength, and the person adds or takes out —
an item of another group or none can be added, a dropped one is not offered again. Details in `references/harness.md`.

**Selection.** The items a person ticks (a value of a column of their own table ticks its items; single items are ticked or unticked) are one set that every view answers — map marks, item table, statements, a relation table of what the table says beside what the papers say, and the search ledger. Words come from the project's `role_labels`, not from the skill. Contract and checks in `references/selection.md`.

**What a line rests on.** The lines of a map have four footings, and the harness keeps them apart: a drug on its target is the user's
own table (given); a target onward (kinase → substrate, receptor → pathway) is what a curated database holds from the literature
(`lit.py relations-fetch`: SIGNOR relations as records of kind `relation`, each with the papers it rests on, never made up); what a
drug does to the subject of the survey is the survey's own statements; and where nothing is found there is no line. `diagram-fill`
puts the relation records on a map's lines (and adds the strongest missing ones), `diagram-build` makes a map from a declaration
(`pool/map-groups.yaml`: classes of the list, extra boxes, outcomes) with a layered layout and the boxes no relation joins set apart,
and `diagram-audit` counts which classes of the list no map shows. A node with `detail: <map id>` links to a finer map. The maps
are levels: the overview shows how the detail maps join and holds every target of the list, the detail maps carry the drugs.
A declaration of `kind: overview` builds the overview from the detail maps — a few regions by what the targets do (`themes`),
the boxes of one kind as one box that says what the kind is (`families`; a set inside another joins it), every target of the list
in some box, the strongest lines box to box with their type (promotes →, inhibits ⊣; statements first, then pathways, then
relation records), no drug marks (only the counts of the user's tag under a box) — and, with themes, one map for each region
under it: the region's boxes opened into their targets, a frame a kind, the drugs marked, so the levels match. A declared map of a theme then stays a source only; a map written by a person is a topic map, opened from the
frames that hold its targets. `check` warns when a class or a box of a part is missing from the overview, or a region from its map. Details in
`references/harness.md`.

**The maps of a list, in one go.** Build them in this shape unless the user asks otherwise: an overview of a few regions by
function, with a labelled box and a short description for each kind and enough space to follow the lines; one region map a region
with the targets and the drugs; topic maps written by a person under the frames; and 通読（地図の順）, the first tab of the
reader. **Where things sit rests on a source, what acts on what may be coarse**: a kind's and a
region's place comes from the Reactome hierarchy (`map_ground.py`: the pathways that hold a kind's targets, the top levels a
region's targets fall under, shown under each frame and title and in the reading; `KIND-PLACE` when a kind sits in a region the
source does not put it in), while the lines say only promotes or inhibits, the statements carrying the detail. The steps:
`pathway-sets --source reactome` (memberships and hierarchy, fetched once) → `map-draft --apply` (regions and kinds from the
source, for a project without an overview; with one, a draft to compare) → rename the regions and kinds in the user's language
and give each a `note` and a `desc` (what it is, never what the papers found; drafted ones marked so) → `diagram-build` →
`html` → `check`.

**Where a group's targets gather.** When the user's table sorts drugs into groups (a screen's up / NS / down), the unit to count is
the target the table gives, not the drug: `lit.py pathway-sets` takes, wide first, the pathway memberships of the project's genes from
Reactome, WikiPathways, Gene Ontology biological process and SIGNOR (records of kind `pathway-sets`, licences on the source cards),
and `clusters.html` (`pathway_clusters.py`) shows for every pathway how many of each group's targets are in it, scaled by the group's
size, with a one-sided test against the other tested targets (BH within source and group). A target hit by drugs of several groups
carries all of them. Experimental readouts of papers are not part of this count.

**Genes are a layer of their own.** What a drug acts on (its target) is a protein, an enzyme or a class of them, not a gene; never
rewrite a record's `target` into gene symbols. The genes are joined to the targets by a table (`pool/target-genes.yaml`: a class of the
list or a target name → the genes that code for it, or `none: reason`; a gene a person did not state is taken from the diagram nodes,
the items' mechanisms and the target families of `vocab.yaml`; a class with no genes is listed, never guessed). `lit.py genes-fetch`
takes the NCBI Gene record of each gene in the project's species (`[genes].organism`, default Mus musculus) into `pool/genes.yaml`,
and `genes.html` shows what each gene is and where the project uses it. A **marker panel** (`pool/marker-panel.yaml`: markers,
their stage, patterns matched against the records' readouts) becomes `markers.html`: for each marker which way the records say it
moved and under which operations. The stage of a marker is a placement from the field, marked as not a finding of the pool.
Details in `references/harness.md`.

**Weight and switching.** Never ship a page that holds the same large thing twice or every card at once: write a
repeated map once (`paper_html.lighten`), read a large group in parts, and for groups to be switched between, build the
one-page 作業台 (`[reader].workbench`) in which a switch changes classes, not pages. Keep one owner of the state: the set of marked items; the table, the map's marks, the counts and the cards are all drawn from it, so a person's take-out or add shows everywhere at once and is saved in the background. `lit pages` lists the pages over the
budget; measure load and switch times in WebKit before saying a page is light. Details in `references/harness.md`.

A reading opens an appendix with `?p=<point>`, and the appendix colours what that reading used, can show
only that and links back to the reading alone. **The reader** (`reader.html`) is the reading side of the site, built for every
project: its pages carry only the tab row (通読（地図の順） | 通読 | 通読（一部抜粋） | 付録 A | 付録 B | 付録 C — the first with a
built overview, the others with maps and statements) and one small 「作業用のページへ」 in the corner; every working page
(調べ, 記録, 図, 検査…) has 「通読で読む」 at the top right into it. The old workbench (`walk.html`) is the extract tab now.

Relations between sources (`pool/relations.yaml`, each stating where it is read) include `cites`; a
citation index such as OpenAlex gives the references of each paper, and both direct citations and shared
references between the papers of the survey can be recorded from it.

### Who the reading is for, and the words it must explain

A reading is written for someone, and the harness asks the project to say who. `[reader]` declares a
ladder of rungs (`levels`, from what a newcomer needs first to what only this subject uses) and the
rungs the reader already stands on (`assumed`); a point may speak to another reader with
`reader: {assumed: [...]}` in its front matter. The same cards then give a reading for a newcomer and
another for an expert, and no word is silently left unexplained for the one who does not know it.

`pool/terms/<id>.md` (`kind: term`) explains one word in our own words: `## 説明` (the short form,
which must stand alone) and an optional `## もっと言うと` (the long form, for the appendix). Front
matter: `title`, `aliases`, `covers` (vocabulary entries it stands for), `level` (a rung),
`uses` (the words its short form leans on, so that opening a word opens the words under it), `sources`
(where we read it), and optionally `sketch` and `caption`. `[[tm-id]]` or `[[tm-id|書き方]]` in any of
our text opens the explanation where the word stands. The checks: `TERM-TEXT`, `TERM-SOURCE`,
`TERM-LEVEL`, `TERM-TWICE`; `TERM-CHAIN` (a short form names another word and `uses` does not say so),
`TERM-RUNG` (a rung's explanation leans on a higher rung), `TERM-ORDER` (explanations that lean on each
other in a circle, so none can be read first); `TERM-UNDEFINED` (a word of the project's vocabulary used
with no card) and `TERM-UNLINKED` (a card the reading never opens — once per card, for every rung the
reader does not stand on). `[reader].require_terms = false` turns the last two off; `terms` lists the
cards and the words still without one.

**Drawings.** A card may carry `sketch`: a small figure of what the thing looks like, drawn by the
harness from geometry only (`rect round ellipse line wave spiral dot arrow brace text`). Shapes that mean
something in a field are **stencils**, declared in the project's `pool/stencils.yaml` (and a shared
`stencils.yaml`) and called as `{stencil: name, at: [x, y], scale: s}`. A drawing is our own picture of an
idea — not a figure from a source and not evidence; a drawing that claims something about the subject is
a diagram card, which the checks hold to records. `TERM-SKETCH` and `STENCIL` flag what cannot be drawn.

**Shared words.** `[terms].shared` names a directory of term cards (and `stencils.yaml`) kept between
projects, so a first-rung word is written once; its sources are kept with the pool.

**Headings.** A section heading names what is at stake: one that contains none of the words we explain,
no item and no vocabulary entry is `POINT-TITLE` — 「止まる」 does not say what stops.

### Writing the way the field writes

A project may keep a corpus of prose by the community it writes for — openly licensed, read once,
kept outside every Git — and a **言い方の表** (`pool/wording.yaml`, `[reader].wording`) derived from it.
The table names the corpus with its licence, terms URL and date checked (`WORDING-CORPUS` if any of
that is missing), lists `avoid` entries (a word of ours, what the field says instead, and the counts on
both sides that justify it) and `prefer` (the field's frames, for writing, not checked). `check` warns
`WORDING` wherever our reading text uses a word the table tells us to avoid. `wording` builds the
proposal: words we lean on that the corpus never uses, and frequent frames of the corpus we never use —
a person decides what enters the table. Nothing of the corpus is copied into the project: only counts,
one locator and our own reason. Run `leak-check --source <corpus>` as well, so that writing like the
field does not become writing its sentences.

## The reading route and keeping the text our own

A project's statements become a text a person reads through `route/<slug>/route.yaml`: sections that place
statements in reading order with **glue** between them. Glue carries the reader from one statement to the
next and states no new fact — it names statements by id, and `check` flags a number in it that no cited
statement carries, glue that cites nothing, a statement placed twice and (with `cover: claims`) statements
placed nowhere. A section is anchored to what it places, so rewording a statement marks its glue STALE.
`read` writes that page, with each statement's class, scope and records folded underneath and the
section's diagram in place. `leak-check` compares everything we would show a reader against the source
texts and reports long verbatim runs, separating statements and glue (which must be our own words) from
records, where a quotation is often held on purpose. `impact` lists what cites a record or a statement and
whether it was anchored to it as it is now; `closure` lists what a statement rests on, with each source's
licence, depth and terms. See [the harness reference](references/harness.md#the-reading-route).

## Pages and adapters

`lit.py html` writes the diagram page when diagrams exist, the survey page (items and marks with a switch for marked items, the item × measure
table, summaries and gaps, relations, queue, searches), the records, sources with depth and terms, and
the check report. Adapters under `scripts/adapters/` are optional: `biodb` builds an atlas of target
classes from biological databases (`fetch.py`; the index page then shows the atlas), `openalex` searches
the literature, `pubmed` searches PubMed, `chem_items` resolves compound names and their targets (curated
mechanisms and measured activities), `pmc` takes an open-access article in (licence read from the article,
coverage skeleton, figures to the local cache), `vendor_pages` reads pages the user saved by hand from a
site a plain HTTP client cannot reach, and `vendor_browser` opens them with a browser engine once the
site's robots.txt and terms have been read and recorded (never disguise the client to get past a refusal; with `[vendor]`
set, `vendor.html` under `serve` takes a pasted page or a bookmarklet click per item and files it). When the
user holds the catalogue itself, `descriptions-import` reads the descriptions straight out of the table, and
`[[import.repair]]` writes down a systematic corruption in it rather than editing names by hand. The core needs none of them. `lit.py serve` serves the
pages on this machine and saves the reader's comments to `reviews/comments/`, as writing-harness does;
read new comment files at the start of each turn.

## Independent review and parallel workers

Workers may run side by side. `anchor` and `record-review` take a lock on `pool/.lock` and read the shared
file inside it, so one worker's entries are not lost to another's write; still anchor at the end of a
round, after the cards stopped changing. The checks the machine runs on a statement's text, the reviewer's brief and
the repair loop are in [review and repair](references/review-and-repair.md).

What a worker wrote has not been read by anyone else. `review-input --out DIR [--max N] [ID...]` freezes
claims (all not yet reviewed, changed since, or with findings, when none are named) with the records they
cite — our own wording and locators, never source text — and their fingerprints. Give the folder to a
reviewer who has not seen the work; `record-review --manifest DIR/manifest.json --report FILE --result
pass|findings [--ids a,b]` stores the result in `pool/reviews.yaml` against those fingerprints. A review counts
only while the claim and what it cites are unchanged; `status` shows passed, with findings, changed since,
and not yet. A claim changed after it was frozen is not recorded.

## Checks and reporting

Run `check` after every change and `anchor ID` after rereading what an item cites. Report the sources
and their terms, depth and coverage, the search ledger and gaps with their dates, marks and what supports
them, conflicts, and what the pages show only as inference.
