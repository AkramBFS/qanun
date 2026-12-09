# Dated versions of loi 90-11 Arts. 42 and 44 (F3.2)

The blueprint target for F3 is at least 5 really modified articles (the CDC minimum is 3).
`articles_73_versions.md` covers Arts. 73, 73-1 and 73-4. This page adds Arts. 42 and 44:
both existed in 1990 and were rewritten by ordonnance 96-21, so each has two real versions.
With them the corpus tracks 5 articles over time: 73, 73-1, 73-4, 42 and 44.

## Method

Same as for Art. 73: the wordings were read on the JO page images and typed into
`data/manifests/loi-90-11-art42-44.verified.json`; the same loader reads it:

    PYTHONPATH=backend python -m app.f3_versions.art73_loader \
        --manifest data/manifests/loi-90-11-art42-44.verified.json

The F3.1 check had already found the 96-21 wording of both articles equal to the consolidated
text (`amendments_1991_1997.md`). A word diff against the OCR of ordonnance 96-21 gives
ratio 1.000 for both new wordings. The 1990 wordings have no OCR and are checked by eye:
Anas compared all four wordings with the page images on 2026-12-09, and a second read of a
zoomed page image found no difference.
Effective dates follow P-001, as for Art. 73-4 (96-21 states no date of its own).

## Versions

| Article | Version | Introduced by | From | To | JO | JO page (PDF page) |
| --- | --- | --- | --- | --- | --- | --- |
| 42 | v1 | loi-90-11 | 1990-04-25 | 1996-07-09 | n° 17/1990 (1990-04-25) | 491 (5) |
| 42 | v2 | ordonnance-96-21 | 1996-07-10 | in force | n° 43/1996 (1996-07-10) | 6 (6) |
| 44 | v1 | loi-90-11 | 1990-04-25 | 1996-07-09 | n° 17/1990 (1990-04-25) | 491 (5) |
| 44 | v2 | ordonnance-96-21 | 1996-07-10 | in force | n° 43/1996 (1996-07-10) | 7 (7) |

What changed:

- **Art. 42.** The additional leave of at least ten days was granted "dans les régions du Sud
  telles que délimitées par voie réglementaire"; since 96-21 it is granted "au travailleur
  exerçant dans les wilayas du Sud", and the collective agreements fix "les modalités d'octroi"
  instead of "les modalités d'application".
- **Art. 44.** In 1990 a period over fifteen working days counted as one month "pour les
  travailleurs nouvellement recrutés"; 96-21 limits it to the first month of recruitment and
  says it is for computing the paid annual leave.

## Finding

The WIPO consolidated text of Art. 44 writes "quinze jours ouvrables"; the JO prints
"quinze (15) jours ouvrables". The database now holds the JO wording.
