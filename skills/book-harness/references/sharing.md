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
for the three formats. Verify reader-facing headings, references, citations and output assets in
the shared files before distribution. When local source text is available, run the existing
book leak-check and inspect located overlap in context. The common sharing build takes self-contained
card text. File inclusions in raw TeX need a separately prepared and checked asset workflow.
Existing books can be checked a section at a time: start
with sourced exercises, legacy TeX and borrowed premises, and record unchanged versions without
rewriting their cards. For F01/F02 the common builder's --share option puts the deliverables in
the share/ subdirectory of a new local build. The enclosing build directory is the working case.
