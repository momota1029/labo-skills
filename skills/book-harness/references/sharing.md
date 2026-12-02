# Prepare cards for sharing as you write

Write one canonical reader card in the book's own reading order and words. Put the source edition,
locators, selection decisions and comparisons in C1/C2 and the local unit record. Keep originals,
extracts, OCR and working reference cards in the local source records. Reader cards retain short
attribution where it identifies a borrowed proof or exercise, explains a quotation, or satisfies a
license. Review the text itself, including examples, adapted problems, diagrams and translations.
If a paragraph or asset still needs a rights decision, locate it in the unit record and leave
that reader card unchecked. Keep the mathematical review and the sharing decision independently recorded.

At each new or changed unit, use a file of placed IDs to inspect the precise reader Markdown that
will be shared. The display includes the SHA-256 of that Markdown. Review the local copies and
record only the already checked ID and SHA-256 pairs, one pair per line. Give the receipt the
unit's stable name. The same reviewed reader text can be reused across routes.
When present, applications, proof outlines and technique names are part of that reader text.

    labo book share --route R --cards-file ids.txt --preview LOCAL_PREVIEW_DIR
    labo book share --route R --record UNIT --checked checked-id-sha256.txt
    labo book share --route R --verify-ready

The first two commands work a unit at a time. Receipts live under the recording route's
share/ directory. The third command checks a whole route including selected proofs and declared
borrowed prerequisites cited by its reader cards. A changed reader text, title, index registration
or public credit needs a matching receipt. Edits to C1/C2 or unrendered working fields do not
reopen the reader decision. A missing receipt, an internal card in the route, or an undeclared
dependency is reported with its card ID. Fix the route or the text while keeping the full
mathematical evidence, and regenerate the reader files.

For a focused check, `--cards-file` and `--checked` also accept declared borrowed prerequisites actually used by the route. Preview and record those exact reader versions on the same route. Existing matching receipts count across routes. Keep the ID list, preview and review result in the case so a recovery starts with the first missing step. Run source extraction, preview, inspection and receipt registration as separate bounded commands.

Give readers only the final shared PDF, HTML or reader Markdown. Reuse the same projected cards
for the three formats. The public projection retains proof overviews, steps and
references. The optional proof-technique note is for internal use. When a projection
rule changes, compare public digests over the route and its used borrows before
reviewing the changed versions. Carry over receipts for equal digests.
For a group of related definitions, statements, proofs and examples, read the exact
public preview in reader order and compare the overall construction with the pinned
source. Individual wording checks cannot cover a sequence or exercise framing. Verify reader-facing headings, references, citations and output assets in
the shared files before distribution. When local source text is available, run the existing
book leak-check and inspect located overlap in context. The common sharing build takes self-contained
card text. File inclusions in raw TeX need a separately prepared and checked asset workflow.
Existing books can be checked a section at a time: start
with sourced exercises, legacy TeX and borrowed premises, and record unchanged versions without
rewriting their cards.

## Sharing a reusable pool

Treat an importable card pool as a deliverable for a reader who already has the skill. Pick a mathematical topic or
a few result IDs, and include the definitions, conventions and intermediate results those cards and their selected
proofs actually need, including borrowed and transitive prerequisites. Check the retained card references and
equation targets in the same set. If a needed card is held or its current version needs checking, record the
blocked result and its dependency. Choose a smaller self-contained set for the first handoff if needed.

Use the version of each fact card whose reader text has a sharing receipt. Keep the stable ID, topic area, card
type and variant, hypotheses, conclusion, proof ownership, required premises, indexes and relevant attribution.
Use the applicable template's required fields and retain the release version of each card. Keep a public manifest
with the package version, card IDs, digests and reuse terms. Keep source files and extracts, C1/C2 working records,
findings, internal reviews and local paths in the source workspace. Retain the credit and bibliographic locator
needed to identify material used in a card. Confirm the reuse terms with the owner before distribution.

Before offering a pool, load the exact handoff into an empty book root and run `book check`. Search for a result,
run `book closure`, and render a short route using one complete proof from the handoff. For updates, reuse matching
IDs and versions. Compare changed cards before merging, keeping both local work and distinct mathematical variants.
The current `share/cards/` files serve the published reading route and are useful input for this check. They can
omit the metadata and prerequisites needed in a standalone pool.

Use `book pool-export` for the pool handoff. Its scope report follows the selected proofs and retained
card and equation references. It lists each unready card and the card that requests it. Reuse a reader-text
receipt when the portable projection contains the same text. Check the exact portable preview when the pool
adds a required text section such as a proof plan or quantifiers. Record only the reviewed IDs and SHA-256
pairs from that preview. The structural metadata is projected separately from private material.

```sh
labo book pool-export --cards-file SEEDS --preview LOCAL_PREVIEW --format json
labo book pool-export --cards-file SEEDS --route ROUTE --record UNIT --checked CHECKED
labo book pool-export --cards-file SEEDS --version v1 --terms REVIEWED_TERMS_FILE --out PACKAGE
labo book pool-verify --package PACKAGE
labo book pool-verify --package PACKAGE --against RECIPIENT_BOOK
```

Omit `--preview` for a read-only scope report. An `--out` package contains `manifest.json` and
`pool/<area>/<id>.md`; omitted reuse terms mark a local test package. `pool-verify` checks hashes, files,
references and the card schema. Use an empty working root with a copy of its `pool/` for search, dependency
lookup and a trial route. The optional `--against` comparison lists matching IDs and conflicts without
editing the recipient's files. Copy only new cards into an existing pool after comparing any conflicts.
