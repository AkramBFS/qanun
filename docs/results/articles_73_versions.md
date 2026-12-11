# Dated versions of loi 90-11 Arts. 73, 73-1 and 73-4 (F3.2)

Teacher correction 1 (week 4 feedback): follow the versions of three articles that were really
modified. Arts. 22 to 26 do not count (they were abrogated, not modified). Arts. 73, 73-1 and 73-4
are the three articles where the F3.1 check (`amendments_1991_1997.md`) found a difference.

## Method

1. The wordings were read on the JO page images, not on the OCR, and typed into
   `data/manifests/loi-90-11-art73.verified.json`, keeping the JO spelling. The loader refuses
   the manifest until a human has filled `confirmed_by` and `confirmed_on`.
   Review on 2026-12-09: Anas compared each wording with the page image; a word diff against
   the OCR of the 1991 and 1996 texts then found one copy error ("dégâts" for the JO spelling
   "dégats" in Art. 73), now fixed. The 1990 wording has no OCR and was checked by eye only.
2. Effective dates follow rule P-001 (`docs/DECISIONS.md`). Neither loi 91-29 (Art. 4) nor
   ordonnance 96-21 (Art. 22) states its own date, so the JO publication date applies.
   The 1990 original starts on the JO publication date, as decided for Arts. 22-26 in D-036.
3. `PYTHONPATH=backend python -m app.f3_versions.art73_loader` (run from the repo root) replaces the undated
   consolidated snapshot of each article with its newest JO wording, inserts the older wordings
   and records one validated `text_relation` per amending provision. A version ends the day
   before the next one starts. A second run changes nothing.

## Versions

| Article | Version | Introduced by | From | To | JO | JO page (PDF page) |
| --- | --- | --- | --- | --- | --- | --- |
| 73 | v1 | loi-90-11 | 1990-04-25 | 1991-12-24 | n° 17/1990 (1990-04-25) | 494 (8) |
| 73 | v2 | loi-91-29 | 1991-12-25 | in force | n° 68/1991 (1991-12-25) | 2167 (7) |
| 73-1 | v1 | loi-91-29 | 1991-12-25 | in force | n° 68/1991 (1991-12-25) | 2167 (7) |
| 73-4 | v1 | loi-91-29 | 1991-12-25 | 1996-07-09 | n° 68/1991 (1991-12-25) | 2168 (8) |
| 73-4 | v2 | ordonnance-96-21 | 1996-07-10 | in force | n° 43/1996 (1996-07-10) | 7 (7) |

The loader prints this table from the manifest. "In force" means: no later amending text is in
the corpus. The corpus stops at the consolidated snapshot of 1997-01-11.

What changed:

- **Art. 73.** In 1990 it sent the definition of a serious fault to the internal rules
  (règlement intérieur). Loi 91-29 (Art. 2) replaced it with a disciplinary dismissal and a list
  of serious faults.
- **Art. 73-1.** It did not exist before loi 91-29 (Art. 3), so it has one version, and
  `as_of` before 1991-12-25 answers `not_yet_existing`.
- **Art. 73-4.** Inserted by loi 91-29 (Art. 3): the worker may ask the court for annulment
  and/or damages. Ordonnance 96-21 (Art. 9) rewrote it: annulment for a procedure fault, and
  reinstatement or compensation for a dismissal that breaks Art. 73.

## Findings

1. **The stored consolidated text differed from the JO.** The OCR difference flagged by F3.1
   for Art. 73-1 is real: the JO prints "Dans la détermination et la qualification de la faute
   grave", the WIPO consolidated text drops "et la qualification". For Art. 73 the WIPO text
   also differs in small words ("technologies" / "technologie", "modes" / "mode",
   "indemnité" / "indemnités"). The database now holds the JO wording.
2. **Test question Q016 needs a Lead decision.** Q016 asks about the two daily hours of
   Art. 73-6 "en juin 1991" (`as_of_date = 1991-06-01`). Art. 73-6 was inserted by the same
   loi 91-29, published on 1991-12-25 (JO n° 68/1991 p. 2168). On 1991-06-01 the article did not
   exist, so the expected answer `loi-90-11#73-6` is wrong for that date.
   Fixed later in `test_set_v1.csv`: Q016 now asks "en juin 1998" (`as_of_date = 1998-06-01`).

## Limits

- Arts. 73-2, 73-3, 73-5 and 73-6 (also inserted by loi 91-29) are not loaded yet; they keep
  their undated snapshot.
- The articles of loi 91-29 and ordonnance 96-21 themselves are not loaded: both texts stay
  stubs (`is_stub = 1`), now linked to their JO issue and pages.
- Embeddings of the changed versions are deleted. Run `make embed` (only missing vectors)
  before a dense or hybrid retrieval run.
