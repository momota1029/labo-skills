# Selection: one set of chosen items, shared by every view

A literature project starts from a **list of items** (compounds, genes, materials, equations, methods — whatever the
project's `schema.subject` names) that a person already holds in a table. The table's other columns are the person's own
knowledge; the pool's records are what the papers say. The pages exist to let the person see the two together and decide
what to search, read or drop. This note fixes how, so that every page does it the same way and no page has to be asked for
it afterwards.

## Words

All words the pages use come from the project, never from the skill: the item and the key role are named by
`schema.role_labels` (`extract.words(P)`: `item`, `key`, and the relation's two columns `list_key` — what the table gives the
item — and `paper_key` — what the statements about it name). No page, test or example in the skill names a domain.

## What there is

- **Tags** — a column of the person's table (`pool/tags.yaml`), kept as a facet of the items, never as a record. A value of a
  tag is a *group*. Items the table does not name belong to an explicit "not in the table" value.
- **Marks** — the items a group marks *now*: every item of the value until a person takes some off or puts others on; the
  choice is kept in the excerpt bound to that value (`excerpt.marked`, `excerpt.for_tag`). The machine only proposes
  (candidates, by how much the pool says); a dropped item is not offered again.
- **Selection** — the set of ticked items on a page. A tag value is a helper that ticks the items it marks; the person
  ticks and unticks single items. The set is what the request is made of.
- **Relation** — for each item, the key the table gives it and the keys its statements name, side by side, with whether they
  agree, the directions of the records, and **the search ledger beside it** (searched? found? taken in? statements?). The two
  keys are kept apart because they can differ, and that is a finding.

## The contract for a view

A view of the pool states how it answers a selection; it does not make its own picker.

| view | when items are ticked |
|---|---|
| map | the marks of the ticked items are placed (`diagram_svg.svg(dynamic=True)`, `PLACE_JS`), the nodes they sit on outlined |
| table of items | rows of the unticked are hidden (`tr[data-item]`) |
| statements, cards | those about the ticked items stay (`[data-items]`), also in a body read later (`apkApply`) |
| relation table | redrawn from the ticks, with what to do next: not yet searched, searched with no statement |
| reading built from a request | begins with the relation table; the request is the items |

Nothing ticked: everything is shown. The ticks of a request are per request; the marks of the 作業台 are saved
(`/api/excerpt`, in the background; a file opened without the server says it saves nothing). A new kind of page is
finished when it has a line in this table and a check for it.

## What the person is asked, once, at the start

Which column of the table is a group (a tag), what the relation is between (the item and which key role), and which pages to
build ahead (`[reader].extract_by`, `extract_all`, `workbench`). Rows may be added later (`tags-import` again); items the
table lacks stay "not in the table".

## Checks that go with it

`lit check` (tags and excerpts name real items and values); a test that the pages carrying the picker carry its data and
that the words come from `words(P)`; page weight against the budget (`lit pages`); and, before saying a page works, a
WebKit run at 1440 px and 390 px that ticks, unticks, opens the folds read later and follows an anchor into one.

## Not yet general

The words of the item (`lit.subject_label(P)`, `extract.words(P)`) are read from the project on the selection, extract, workbench,
survey groups, walk and relation pages. What still speaks a chemistry of its own is the part that reads a chemistry database
(`atlas_html`'s potency table, the diagram legend's "止める化合物", `diagram_html.py`'s line about what acts on a node): it belongs
to that adapter and should move behind the adapter's own labels if another kind of item is surveyed.
