# Versions datées des articles modifiés (F3.2 — Semaine 5)

Vérifié sur la base `data/db/jurideazor.sqlite` (état `origin/dev` `ff4f3de`) et les manifestes `data/manifests/loi-90-11-art73.verified.json` et `data/manifests/loi-90-11-art42-44.verified.json`.

## Tableau des versions datées

| Article (`article.number`) | `version_id` (`article_version.id`) | Texte introducteur (`legal_text.ref_key` via `introduced_by_text_id`) | Date de début (`article_version.valid_from`) | Date de fin (`article_version.valid_to`) | N° JO (`legal_text.jo_number` / manifeste `sources.*.jo_number`) | Page PDF (`article_version.page_start`–`page_end` / manifeste `pdf_page`) | Page imprimée JO (manifeste `jo_page`) | Source de chaque champ |
| --- | ---: | --- | --- | --- | --- | --- | ---: | --- |
| `42` | `191` | `loi-90-11` (`original`) | `1990-04-25` | `1996-07-09` | `17` (`1990-04-25`) | `5` (`data/raw/F1990017.pdf`, 15 p.) | `491` | DB `article_version` + `legal_text` + `data/manifests/loi-90-11-art42-44.verified.json` |
| `42` | `49` | `ordonnance-96-21` (`amendment`) | `1996-07-10` | `NULL` (en vigueur) | `43` (`1996-07-10`) | `6` (`data/raw/F1996043.pdf`, 24 p.) | `6` | DB `article_version` + `legal_text` + `data/manifests/loi-90-11-art42-44.verified.json` |
| `44` | `192` | `loi-90-11` (`original`) | `1990-04-25` | `1996-07-09` | `17` (`1990-04-25`) | `5` (`data/raw/F1990017.pdf`, 15 p.) | `491` | DB `article_version` + `legal_text` + `data/manifests/loi-90-11-art42-44.verified.json` |
| `44` | `51` | `ordonnance-96-21` (`amendment`) | `1996-07-10` | `NULL` (en vigueur) | `43` (`1996-07-10`) | `7` (`data/raw/F1996043.pdf`, 24 p.) | `7` | DB `article_version` + `legal_text` + `data/manifests/loi-90-11-art42-44.verified.json` |
| `73` | `189` | `loi-90-11` (`original`) | `1990-04-25` | `1991-12-24` | `17` (`1990-04-25`) | `8` (`data/raw/F1990017.pdf`, 15 p.) | `494` | DB `article_version` + `legal_text` + `data/manifests/loi-90-11-art73.verified.json` |
| `73` | `83` | `loi-91-29` (`amendment`) | `1991-12-25` | `NULL` (en vigueur) | `68` (`1991-12-25`) | `7` (`data/raw/F1991068.pdf`, 45 p.) | `2167` | DB `article_version` + `legal_text` + `data/manifests/loi-90-11-art73.verified.json` |
| `73-1` | `84` | `loi-91-29` (`amendment`, insertion) | `1991-12-25` | `NULL` (en vigueur) | `68` (`1991-12-25`) | `7` (`data/raw/F1991068.pdf`, 45 p.) | `2167` | DB `article_version` + `legal_text` + `data/manifests/loi-90-11-art73.verified.json` |
| `73-4` | `190` | `loi-91-29` (`amendment`, insertion) | `1991-12-25` | `1996-07-09` | `68` (`1991-12-25`) | `8` (`data/raw/F1991068.pdf`, 45 p.) | `2168` | DB `article_version` + `legal_text` + `data/manifests/loi-90-11-art73.verified.json` |
| `73-4` | `87` | `ordonnance-96-21` (`amendment`) | `1996-07-10` | `NULL` (en vigueur) | `43` (`1996-07-10`) | `7` (`data/raw/F1996043.pdf`, 24 p.) | `7` | DB `article_version` + `legal_text` + `data/manifests/loi-90-11-art73.verified.json` |

*(Pour mémoire : les articles `22` à `26` de `loi-90-11` ont chacun 1 version datée `1990-04-25`–`1997-03-11` puis une abrogation au `1997-03-12` par `ordonnance-97-03` art. 8, JO n° 3/1997 p. 7 ; ils sont abrogés et ne comptent pas comme articles modifiés.)*

## Vérification des fichiers sources (JO et pages)

Chaque PDF source et chaque numéro de page PDF cité dans les manifestes et la base existe physiquement dans `data/raw/` :
- `data/raw/F1990017.pdf` (JO n° 17/1990, 15 pages) : pages PDF `5` (arts. 42, 44) et `8` (art. 73) valides (`1 <= p <= 15`).
- `data/raw/F1991068.pdf` (JO n° 68/1991, 45 pages) : pages PDF `7` (arts. 73, 73-1) et `8` (art. 73-4) valides (`1 <= p <= 45`).
- `data/raw/F1996043.pdf` (JO n° 43/1996, 24 pages) : pages PDF `6` (art. 42) et `7` (arts. 44, 73-4) valides (`1 <= p <= 24`).
- Les textes transcrits dans les manifestes ont été relus et confirmés par `Anas` le `2026-12-09` (`confirmed_by: "Anas"`, `confirmed_on: "2026-12-09"`). Les PDF anciens (`F1990017.pdf`, `F1991068.pdf`, `F1996043.pdf`) étant des scans sans couche texte exploitable, les rédactions des manifestes ont été saisies d'après les images de pages du JO.

## Vérification de la succession de versions et du critère « au moins 3 articles modifiés »

- **Article `42`** : **2 rédactions successives** (`1990-04-25`..`1996-07-09` → `1996-07-10`..en vigueur). Succession réelle : **OUI**.
- **Article `44`** : **2 rédactions successives** (`1990-04-25`..`1996-07-09` → `1996-07-10`..en vigueur). Succession réelle : **OUI**.
- **Article `73`** : **2 rédactions successives** (`1990-04-25`..`1991-12-24` → `1991-12-25`..en vigueur). Succession réelle : **OUI**.
- **Article `73-1`** : **1 seule version** (`1991-12-25`..en vigueur). Cet article a été inséré par `loi-91-29` art. 3 et n'a pas été modifié ensuite ; il n'a donc **pas** 2 rédactions successives.
- **Article `73-4`** : **2 rédactions successives** (`1991-12-25`..`1996-07-09` → `1996-07-10`..en vigueur). Succession réelle : **OUI**.

**Verdict sur le critère « au moins 3 articles modifiés suivis sur toutes leurs versions » : OUI.**
Quatre articles réellement modifiés (`42`, `44`, `73` et `73-4`) possèdent chacun deux rédactions datées successives dans `article_version` avec bornes temporelles continues (`valid_to` = veille du `valid_from` suivant) et relations validées dans `text_relation` (sans compter `73-1` qui n'a qu'une version, ni `22`–`26` qui sont abrogés).
