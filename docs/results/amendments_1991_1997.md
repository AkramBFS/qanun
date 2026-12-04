# Amending texts 1991–1997 against the consolidated loi 90-11 (F3.1)

Question: do the five texts that amended loi 90-11 between 1991 and 1997 agree with the
consolidated wording we store? And does the F3.1 parser read them from real OCR?

## Method

1. French OCR of the four JO issues (Tesseract `fra`, variant `d300_raw_psm3`, 300 dpi),
   pages in `data/interim/ocr_fr/` (git-ignored). The PDFs are in `data/raw/`; their hashes
   match `SOURCES.md`.
2. `python tools/amendment_check.py extract --ocr-dir data/interim/ocr_fr` cuts each text out of
   its issue: from the last occurrence of its title (the first one is the cover index) to
   "Fait à Alger". Output: `data/amending_texts/<ref_key>.txt`, raw OCR, not corrected by hand.
3. `python tools/amendment_check.py check --db <db>` cleans the OCR quote marks
   (`normalize_ocr_quotes`: a mark before "Art" opens, a mark at a line end closes, the rest
   is dropped), runs `parse_amendment_text` and compares each operation with the consolidated
   article (word-level `SequenceMatcher` after `normalize_for_match`; "matches" means ≥ 0.90).

| Text | JO issue (file) | PDF pages |
| --- | --- | --- |
| loi 91-29 | F1991068 | 7–8 |
| décret législatif 94-03 | F1994020 | 5 |
| ordonnance 96-21 | F1996043 | 6–8 |
| ordonnance 97-02 | F1997003 | 5–6 |
| ordonnance 97-03 | F1997003 | 6–7 |

## Results

35 operations parsed. The parser refused none of the five texts once the quotes were cleaned
(before the clean-up it refused three of them on unbalanced quotes, as designed).

| Verdict | Count | Articles |
| --- | ---: | --- |
| matches (≥ 0.90) | 10 | 87 bis (94-03); 42, 44, 93, 98, 102, 114, 134, 143 bis, 146 bis (96-21) |
| differs | 3 | 73, 73-1 (91-29); 73-4 (96-21) |
| no wording captured | 17 | 73-2 to 73-6 (91-29); 12, 31, 54, 91, 93 bis, 100 and spurious 6, 3, 11 (96-21); 52 bis, ter, quater (97-02) |
| abrogation not reflected | 5 | 22, 23, 24, 25, 26 (97-03) |

Full table:

| text | operation | article | confidence | verdict | similarity |
| --- | --- | --- | ---: | --- | ---: |
| loi-91-29 | modify | 73 | 1.0 | differs | 0.842 |
| loi-91-29 | insert | 73-1 | 1.0 | differs | 0.876 |
| loi-91-29 | insert | 73-2 | 0.3 | no wording | - |
| loi-91-29 | insert | 73-3 | 0.3 | no wording | - |
| loi-91-29 | insert | 73-4 | 0.3 | no wording | - |
| loi-91-29 | insert | 73-5 | 0.3 | no wording | - |
| loi-91-29 | insert | 73-6 | 0.3 | no wording | - |
| decret-legislatif-94-03 | insert | 87 bis | 1.0 | matches | 0.973 |
| ordonnance-96-21 | complete | 12 | 0.3 | no wording | - |
| ordonnance-96-21 | complete | 31 | 0.3 | no wording | - |
| ordonnance-96-21 | modify | 6 | 0.3 | no wording | - |
| ordonnance-96-21 | modify | 42 | 0.3 | matches | 0.973 |
| ordonnance-96-21 | modify | 44 | 1.0 | matches | 0.947 |
| ordonnance-96-21 | modify | 54 | 0.3 | no wording | - |
| ordonnance-96-21 | modify | 3 | 0.3 | no wording | - |
| ordonnance-96-21 | modify | 73-4 | 1.0 | differs | 0.818 |
| ordonnance-96-21 | modify | 91 | 0.3 | no wording | - |
| ordonnance-96-21 | modify | 11 | 0.3 | no wording | - |
| ordonnance-96-21 | modify | 93 | 0.3 | matches | 0.977 |
| ordonnance-96-21 | insert | 93 bis | 0.3 | no wording | - |
| ordonnance-96-21 | modify | 98 | 1.0 | matches | 0.944 |
| ordonnance-96-21 | modify | 100 | 0.3 | no wording | - |
| ordonnance-96-21 | modify | 102 | 0.3 | matches | 0.970 |
| ordonnance-96-21 | modify | 114 | 1.0 | matches | 0.960 |
| ordonnance-96-21 | modify | 134 | 1.0 | matches | 0.969 |
| ordonnance-96-21 | insert | 143 bis | 1.0 | matches | 0.952 |
| ordonnance-96-21 | insert | 146 bis | 1.0 | matches | 0.914 |
| ordonnance-97-02 | insert | 52 bis | 0.3 | no wording | - |
| ordonnance-97-02 | insert | 52 ter | 0.3 | no wording | - |
| ordonnance-97-02 | insert | 52 quater | 0.3 | no wording | - |
| ordonnance-97-03 | abrogate | 22 | 0.3 | not reflected | - |
| ordonnance-97-03 | abrogate | 23 | 0.3 | not reflected | - |
| ordonnance-97-03 | abrogate | 24 | 0.3 | not reflected | - |
| ordonnance-97-03 | abrogate | 25 | 0.3 | not reflected | - |
| ordonnance-97-03 | abrogate | 26 | 0.3 | not reflected | - |

## What the differences are

- **Art. 73 (91-29, 0.842).** A word diff shows OCR line-break hyphens ("notam- ment"),
  punctuation ("; —" against "; -") and a few singular/plural forms ("mode" / "modes").
  Most of the gap is OCR noise; the plural forms need a look at the PDF.
- **Art. 73-1 (91-29, 0.876).** The OCR has the words "et la qualification" that the stored
  article does not have. To check on the PDF (F1991068 p. 7): either the OCR is wrong or
  a later text changed this article.
- **Art. 73-4 (96-21, 0.818).** The OCR lost the first paragraph of the new wording (it starts
  with a garbled "art."). Not a real difference.
- **No wording.** The OCR dropped or misplaced the quote that opens these wordings, so the
  parser returns the operation without text and with confidence 0.3. It never guesses.
  Targets 6, 3 and 11 in 96-21 are probably numbers misread in garbled OCR lines; they must
  not be applied.

## Finding: ordonnance 97-03 is not in the consolidated text

From the OCR of F1997003, PDF page 7 (`data/amending_texts/ordonnance-97-03.txt`):

- Art. 2 sets the legal weekly duration at "quarante (40) heures".
- Art. 8 abrogates "notamment les articles 22 à 26" of loi 90-11.
- Art. 9: the ordonnance takes effect two months after its publication in the JO.

In the database, articles 22 to 26 of loi 90-11 are not abrogated, and article 22 still says
"quarante-quatre (44) heures". The stored text is the 1990 wording for these articles. An answer
about weekly working hours as of today can therefore cite an abrogated article. This is
evidence for the teacher's correction 1 (versions over time).

## Limits

- Raw OCR, no human review. Every verdict that would change the database must first be read
  on the PDF.
- The match threshold 0.90 was chosen by hand, not tuned.
- Nothing was written to the database. Applying these operations (F3.2) needs human-validated
  relations and the JO publication date, which is not stored yet (effective-date rule P-001
  in `docs/DECISIONS.md`).
