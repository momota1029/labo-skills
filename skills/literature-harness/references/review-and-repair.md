# Independent review of statements, and repairing them

A statement is written against its records by the one who reads the paper. Nobody else has read it
against them until a reviewer does. The review is a step of the harness, not a favour afterwards: the
machine checks first, the reviewer reads what the machine cannot, the repair follows the findings, and a
statement counts as reviewed only while it and what it cites are as the reviewer saw them.

## What the machine checks before any review (`check`)

| code | what it finds |
|---|---|
| `UNGROUNDED` | a name (a drug, a gene, a manipulation) or an amount in 文, 要点 or 注 that no cited record carries; the records of the pool that do carry it are listed, so the repair is a citation or a deletion |
| `TEXT-RECORD` | a record the text names that the statement does not cite |
| `AGAINST-MISSING` | a record of the opposite direction under the same key that the statement does not list |
| `STRONG-SHALLOW`, `STRONG-SINGLE` | a word that claims more than "went down" (必要, を介して, 直接, 唯一 …) resting on abstract-only records or one record |
| `SAME-WORK` | two sources with one title (a preprint and its paper) counted as separate support |
| `SYSTEM-UNNAMED` | a supporting record from a project-declared non-target system that the statement or point does not name |
| `REVIEW-MAJOR`, `REVIEW-OPEN` | a major finding not yet repaired; how many statements are not reviewed or changed since (shown once a project keeps `pool/reviews.yaml`) |

These are warnings; names the whole pool uses (a pathway, a marker) are skipped. A warning that is a
false alarm is a reason to read the sentence again, not to silence the check.

## The reviewer

Give the reviewer a folder made by `review-input --out DIR [--max N] [ID...]`: `cards.md` (the statements
marked REVIEW, the records they cite and the records their text names, marked CONTEXT), `manifest.json`
(the fingerprints) and `README.md`. Thirty statements per reviewer is a size that is read to the end. The
reviewer has not seen how they were written, opens nothing else, and does not edit. For each statement:

1. Does it say no more than its records: the same direction, no stronger verb, no wider system, dose or time?
2. Is every `scope` value in a supporting record, and is the scope not wider than they cover?
3. Is there a record of the other direction among the context that is not in `against`?
4. Is the class (common, conditional, conflicting, single) consistent with how many independent records support it?
5. Does the text distinguish evidence from the target context and from other systems? Is a causal phrase backed only by an abstract?
6. Is every record in the right place: `supports` shows the claim's own direction and readout, `against` the opposite under the same key, `null` no change, `context` a caveat or neighbouring fact? A confound record in `supports`, or a caveat record in `against` that does not point the other way, inflates the class.

The report has one line per statement, each once: `CLAIM <id> | ok` or `CLAIM <id> | minor|major | what is
wrong | smallest repair`, ending `RESULT: pass|findings`. `ok` only for what was checked against its records.
A reviewer who cannot see a record a sentence leans on says so; that is a defect of the input, and the input
is repaired (the statement is frozen again), not the verdict argued with.

`record-review --manifest DIR/manifest.json --report DIR/report.txt` stores each statement's result and its
finding and repair text in `pool/reviews.yaml`, bound to the fingerprints of the statement and of everything
it cites. A statement changed after it was frozen is not recorded. `status` and the pages show passed,
with findings, changed since, and not yet.

## The repair

From the findings and the machine warnings, the smallest change that removes the finding:

- the text uses a result a record of the pool carries → cite it (`supports`, `null` or `against` by what it shows);
- the sentence goes beyond the records → narrow it to what they show, with the system, dose, time and readout, or delete it; weaken a causal or absolute word to what was measured;
- the authors' interpretation → in 注 as the authors' reading, never in 文;
- a record that carries a caveat but not the claim's direction → `context`, never `supports` or `against`;
- a record of the opposite direction → `against`, or narrow the statement to its own condition and say in 注 what differs;
- a non-target system → named in the sentence; one work twice → counted once;
- nothing in the pool carries the sentence → delete it; a record is never invented.

A repair does not touch records, sources, vocabulary or routes, and workers do not `anchor` while others
write; the anchors are written once at the end, after the cards stopped changing. A repaired statement has a
new fingerprint, so its earlier review no longer counts: freeze it again, review it, and repeat until the
reviewer finds nothing or the finding is one the pool cannot settle (then the statement says less, or is
marked as it stands). Count what the machine caught before the reviewer did; a kind of finding the machine
misses is a check not yet written.
