# Articles inserted into loi 90-11 by 91-29, 94-03 and 97-02 (F3.2)

`articles_73_versions.md` and `articles_42_44_versions.md` dated the articles that were
*rewritten* between 1991 and 1997. This page dates eight articles that did not exist in 1990
and were *inserted* by three amending texts. Before this change the corpus stored them as
undated consolidated snapshots. An `as_of` question about 1990 could therefore cite them.

## Method

The wordings were read on the JO page images and typed into
`data/manifests/loi-90-11-inserted-1991-1997.verified.json`. The loader is the one used for
Arts. 73 and 42-44:

    PYTHONPATH=backend python -m app.f3_versions.art73_loader \
        --manifest data/manifests/loi-90-11-inserted-1991-1997.verified.json

Each article gets one version. It starts on the JO publication date of its amending text,
because none of the three texts states its own date (P-001 fallback). Each insertion is
stored as a validated `completes` relation whose evidence is the full amending provision.
`VersionManager.apply_relation` therefore finds every relation already applied.

The loader refuses the manifest until a human sets `confirmed_by` after comparing each
wording with the page images.

## Versions

| Article | Version | Introduced by | From | To | JO | JO page (PDF page) |
| --- | --- | --- | --- | --- | --- | --- |
| 73-2 | v1 | loi-91-29 | 1991-12-25 | in force | n° 68/1991 (1991-12-25) | 2167 (7) |
| 73-3 | v1 | loi-91-29 | 1991-12-25 | in force | n° 68/1991 (1991-12-25) | 2167 (7) |
| 73-5 | v1 | loi-91-29 | 1991-12-25 | in force | n° 68/1991 (1991-12-25) | 2168 (8) |
| 73-6 | v1 | loi-91-29 | 1991-12-25 | in force | n° 68/1991 (1991-12-25) | 2168 (8) |
| 87 bis | v1 | decret-legislatif-94-03 | 1994-04-13 | in force | n° 20/1994 (1994-04-13) | 5 (5) |
| 52 bis | v1 | ordonnance-97-02 | 1997-01-12 | in force | n° 3/1997 (1997-01-12) | 6 (6) |
| 52 ter | v1 | ordonnance-97-02 | 1997-01-12 | in force | n° 3/1997 (1997-01-12) | 6 (6) |
| 52 quater | v1 | ordonnance-97-02 | 1997-01-12 | in force | n° 3/1997 (1997-01-12) | 6 (6) |

## Differences between the JO and the consolidated snapshot

The JO wording replaces the snapshot. Three small differences were found:

- **Art. 73-2.** The JO says "se faire assister **d'un** travailleur de son choix"; the
  snapshot said "assister **par un** travailleur".
- **Art. 73-6.** The JO says "cumulables et **rémunérées**"; the snapshot said "rémunérés".
- **Art. 52 ter.** The JO prints two paragraphs (the second starts "Le taux et les modalités");
  the snapshot joined them into one.

Ordonnance 97-02 was signed on 1997-01-11 but published on 1997-01-12. With P-001 the three
Arts. 52 bis to 52 quater start on 1997-01-12, one day after the signature date.

## Not done yet

Ordonnance 96-21 also rewrites or completes Arts. 12, 13, 31, 54, 91, 93, 97, 98, 100, 102,
114 and 134. It inserts Arts. 12 bis, 93 bis, 143 bis and 146 bis. Its Art. 18 adds
"accord collectif" to Arts. 115 to 133. These need the 1990 wording of each article from
JO n° 17/1990, so they come in a separate manifest.
