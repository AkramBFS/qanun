# Loi 90-11 articles changed by ordonnance 96-21 (F3.2)

Ordonnance 96-21 (JO n° 43 of 1996-07-10, pp. 6-8) is the largest amending text of loi 90-11.
Arts. 42, 44 and 73-4 were dated earlier (`articles_42_44_versions.md`, `articles_73_versions.md`).
This page dates the 16 other articles that 96-21 changes or inserts. Before this change they were
undated consolidated snapshots, so an `as_of` question about 1993 got the 1996 rule.

## Method

1. **1990 wordings.** The 12 articles that existed in 1990 were read on JO n° 17/1990
   (pp. 489-499). A Tesseract `fra` OCR of the issue was used to find them. Each wording was then
   checked on the page image.
2. **1996 wordings.** These were read on JO n° 43/1996 pp. 6-8 and checked against
   `data/amending_texts/ordonnance-96-21.txt`.
3. **Manifest and loader.** Everything was typed into
   `data/manifests/loi-90-11-ord-96-21.verified.json`. The same loader as Arts. 73 and 42-44
   reads it:

       PYTHONPATH=backend python -m app.f3_versions.art73_loader \
           --manifest data/manifests/loi-90-11-ord-96-21.verified.json

Words are kept as printed in the JO, typos included: "colatéral", "pélérinage", "siègeant", "procéde" (1990),
"profesionnelles", "réglementatire" (1996). The effective date follows P-001: Art. 22 only orders
publication, so every 1996 version starts on 1996-07-10.

## What 96-21 does to each article

| Article | 96-21 | Change | 1990 JO page | 1996 JO page |
| --- | --- | --- | --- | --- |
| 12 | Art. 2 | adds a 5th case of fixed-term contract (temporary activities) | 489 | 6 |
| 12 bis | Art. 3 | new: labour inspector checks fixed-term contracts | - | 6 |
| 13 | Art. 4 | adds "modalités d'application … par voie réglementaire" | 489 | 6 |
| 31 | Art. 5 | adds the exceptions to the overtime limit | 491 | 6 |
| 54 | Art. 8 | rewrites the family-events leave (adds circumcision; proof may come later) | 492 | 7 |
| 91 | Art. 10 | participation committee made of *elected* delegates | 495 | 7 |
| 93 | Art. 11 | delegates elect the committee | 495 | 7 |
| 93 bis | Art. 12 | new: single-site employer | - | 7 |
| 97 | Art. 13 | seniority condition waived for employers under one year | 496 | 7 |
| 98 | Art. 14 | two-round election, replaces the 1990 text | 496 | 7-8 |
| 100 | Art. 15 | 30-day deadline to contest an election | 496 | 8 |
| 102 | Art. 16 | bureau only when the committee has at least two delegates | 497 | 8 |
| 114 | Art. 17 | distinguishes convention collective and accord collectif | 497 | 8 |
| 134 | Art. 19 | the inspector refers a contrary convention *or accord* to the court | 499 | 8 |
| 143 bis | Art. 20 | new: fine for unlawful overtime | - | 8 |
| 146 bis | Art. 21 | new: fine for unlawful fixed-term contracts | - | 8 |

That gives 28 versions (12 articles × 2, plus 4 inserted articles) and 16 validated relations.

## Points for the reviewer

- **Wordings composed from two texts.** For Arts. 12, 13, 31 and 54, 96-21 prints only the
  added part ("……" stands for the rest). The 1996 wording is the 1990 text plus that part.
  `VersionManager.apply_relation` refuses these four relations ("not printed in full"), by
  design: code never composes a partial wording. The human-checked composition is written by
  the loader instead.
- **Position of the added text.** For Art. 13, "complété par un alinéa 2" is placed at the end, as
  in the consolidated text. For Art. 12, the "5ème paragraphe" is placed as the fifth case, before
  "Dans l'ensemble de ces cas".
- **Errors in the consolidated text corrected by the JO:**
  - Art. 93 bis: the snapshot said "articles 91 et 199" and "ci-dessus"; the JO says "91 et 99"
    and "ci-dessous".
  - Art. 97: the snapshot dropped "alinéa 3".
  - Art. 12: the snapshot said "motifs de la durée limitée"; the 1990 JO says "durée arrêtée".

## Not done

- **96-21 Art. 18.** It adds "accord collectif" after "convention collective" in Arts. 115 to 133
  (17 articles). The new wordings are not printed in the JO; they would have to be derived word by
  word. That is left for a separate change.
- The four relations above stay outside `apply_relation`.
