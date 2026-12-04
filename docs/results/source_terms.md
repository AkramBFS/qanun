# Source Terms and Robots Template

## Source host

Host: www.joradp.dz

## robots.txt (URL, date read, lines that concern the PDF paths, copied verbatim)

joradp.dz: robots.txt absent (HTTP 404) on <2026-11-20>, checked by AkramBFS. Terms: No terms found.
Index and JSON: UpGrowth's CC BY 4.0 licence covers its index and JSON


## Terms / legal notice (URL, date read, sentences about reproduction, reuse and automated access, copied verbatim)

- URL: None found
- Date read: 2026-11-25

```text
None found.
```

## Decision: automatic_download_ok true/false and why

- `automatic_download_ok`: true
- Reason: JORADP's robots.txt returned HTTP 404 on 2026-11-20, meaning no robots.txt restrictions were published for the PDF paths. The website's legal notice and terms were checked on 2026-11-25, and no terms page or statement prohibiting reproduction, reuse, or automated access was found. Based on these findings, automated downloading is permitted under the project's source-access decision rule. The collector will respect a minimum 5-second delay between requests, identify itself using a contact in the User-Agent, and stop after 3 failures.

## If false: fallback (manual download, recorded in data/raw/SOURCES.md)

Not applicable: automatic_download_ok is true.

If automated access becomes unavailable or a new restriction is discovered, stop automated collection. Use manual downloads only where permitted, or use the teacher-provided fallback corpus. Record the actual source and download date for each PDF in data/raw/SOURCES.md.

## Per-source review (task C5, read on 2026-11-27)

Quotes are copied verbatim from the pages named. Robots files were fetched with a plain HTTP GET; the JORADP result is saved in `docs/results/joradp_robots.txt`.

### 1. JORADP (Journal officiel PDFs)

- URL: https://www.joradp.dz/ (redirects to `/HAR/Index.htm`); PDFs under `https://www.joradp.dz/FTP/jo-arabe/<year>/` and `/FTP/jo-francais/<year>/`
- Access date: 2026-11-27
- robots.txt: HTTP 404, no rules published.
- Terms / legal notice: none found. Pages checked: `/HFR/Index.htm`, `/HFR/Accueil.htm`, `/HFR/Help.htm`, `/HFR/Publi.htm`, `/HFR/Note.htm`, `/HFR/Lien.htm`, `/HFR/Sgg.htm`, `/HFR/Adresse.htm`, `/SCRIPTS/Jo_Con.dll/Fr`. No "Mentions légales" or "Conditions d'utilisation" link exists in the site menu (Accueil, Journaux, Recherche, Aide, عربي, English).
- Summary (5 lines):
  1. The site publishes the Journal officiel in separate French and Arabic PDF editions.
  2. It has no robots.txt file.
  3. It has no terms of use or legal notice page.
  4. Nothing found states a rule on reproduction, downloading or automated access.
  5. The only contact given is the SGG address page (`/HFR/Adresse.htm`).
- Permitted: nothing is stated explicitly.
- Prohibited: nothing is stated explicitly.
- Conclusion: **automated download: permitted** under the Lead's decision above (no robots rules, no terms found), with the polite-collector limits (5 s delay, User-Agent, stop after 3 failures). Silence is not an explicit licence, so the report should say the decision rests on the absence of rules.

### 2. UpGrowth JORADP index (CSV + JSON)

- URL: https://www.upgrowth.dz/datasets/journal-officiel-1962-2026 (English: `/en/datasets/journal-officiel-1962-2026`)
- Access date: 2026-11-27
- robots.txt (https://www.upgrowth.dz/robots.txt): starts with `User-agent: *` / `Allow: /`; the `Disallow` lines cover app paths (`/admin/`, `/crm/`, `/dashboard`, `/payment/`, ...), not `/datasets/`.
- Licence shown on the page: `Licence | CC BY 4.0`.
- Verbatim: "La licence CC BY 4.0 porte sur l'index, jamais sur les fichiers de l'État."
- Verbatim: "nous y renvoyons par lien direct, nous ne les hébergeons pas et nous ne les redistribuons pas."
- Permitted: download and reuse of the index (CSV/JSON) with attribution (CC BY 4.0). Citation given on the page: "UpGrowth (2026), Index du Journal officiel algérien : 5 288 numéros, 1962 à 2026, upgrowth.dz/datasets/journal-officiel-1962-2026, CC BY 4.0."
- Prohibited: no restriction on the index beyond CC BY 4.0 attribution. The licence does not extend to the PDFs, which stay under JORADP's terms (see 1).
- Conclusion: **automated download: permitted** for the index file (one download, with attribution); the PDF links it contains fall under the JORADP decision.

### 3. WIPO Lex

- URL: https://www.wipo.int/en/web/wipolex/index (`wipolex.wipo.int` redirects here); terms: https://www.wipo.int/en/web/wipolex/terms-of-use
- Access date: 2026-11-27
- robots.txt (https://www.wipo.int/robots.txt), relevant line under `User-agent: *`: `Disallow: /edocs/lexdocs/` (the path where WIPO Lex law PDFs are served).
- Verbatim (terms 2.1.1): "The User is allowed to reproduce the IP Legal Texts and Translated Texts for academic, research and non-commercial purposes, provided that the original source and "WIPO Lex" are acknowledged."
- Verbatim (terms 2.2): "b. perform automated queries; c. perform bulk acquisition, bulk downloading and bulk storing of data; [...] e. perform web scraping;" (listed as forbidden), plus "a. perform more than 10 search related actions per minute from a single IP address".
- Permitted: manual, academic, non-commercial reproduction with source and "WIPO Lex" acknowledged.
- Prohibited: automated queries, bulk downloading, web scraping, more than 10 searches per minute; robots.txt also disallows `/edocs/lexdocs/`.
- Conclusion: **automated download: prohibited**. Loi 90-11 from WIPO Lex must be downloaded by hand, once, and its origin recorded in `data/raw/SOURCES.md`.

### Summary

| Source | robots.txt | Terms found | Automated download |
| --- | --- | --- | --- |
| JORADP | absent (404) | none | permitted (Lead decision, no rules found) |
| UpGrowth index | allows `/datasets/` | CC BY 4.0 on the index only | permitted (index file) |
| WIPO Lex | `Disallow: /edocs/lexdocs/` | explicit ban on automated queries, bulk download, scraping | prohibited (manual only) |

### Dated HTTP Header Captures (2026-12-04, Stage 4)

- `https://www.joradp.dz/robots.txt` -> `HTTP 404 Not Found` (`Date: Fri, 04 Dec 2026 22:55:04 GMT`, full headers + IIS 404 body): `docs/results/joradp_robots_2026-12-04.txt`
- `https://www.joradp.dz/HFR/Index.htm` -> `HTTP 200 OK` (`Date: Fri, 04 Dec 2026 22:55:11 GMT`, full headers + frameset HTML showing no "Mentions légales" or "Conditions d'utilisation" frame): `docs/results/joradp_legal_notice_2026-12-04.txt`
- `https://www.joradp.dz/HFR/Adresse.htm` -> `HTTP 200 OK` (SGG contact frame, full headers + body): `docs/results/joradp_adresse_2026-12-04.txt`
