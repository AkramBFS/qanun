# Corpus Manifests

This directory stores human-verified metadata manifests describing ingested corpus files.

## Purpose

A manifest provides authoritative metadata about a corpus document:
- **Source metadata**: Origin name, base URL, licensing terms, and web-robot policies.
- **Document metadata**: Ingestion classification (`jo_issue`, `consolidated_text`, `other`), language, and extraction method (`text_layer`, `ocr`, `manual`).
- **Texts metadata**: Statutory identity and hierarchy ranking for texts embedded in the document (`main` statutory text, optional `front` constitutional matter).
- **Amending texts**: Known amending or modifying enactments reflected in the consolidated text.

## Rules

- Manifests are committed to git and tracked as versioned repository assets.
- Metadata values must strictly derive from the document itself or the course specification (CDC), never invented or recalled from memory.
- `manifest_version` must be 1.
- All date values must strictly adhere to ISO-8601 `YYYY-MM-DD` format.
- `ref_key` values must be unique and match the regex `^[a-z0-9][a-z0-9-]*$`.

## Collector Source Configs and Local Files

- `joradp.sources.json`: Production source configuration used by `python tools/run.py collect`. Kept with `FILL` placeholders and `"automatic_download_ok": false` until the Lead records the verified URLs and terms check.
- `joradp.sources.example.json`: Complete **FAKE** source configuration (`https://example.invalid`) used by automated tests and offline `--dry-run` checks.
- `local_files.json`: Metadata mapping for non-issue PDFs already stored in `data/raw/` (used by `python tools/run.py register-local` alongside standard `A<YYYY><NNN>.pdf` / `F<YYYY><NNN>.pdf` files).

### How to fill `joradp.sources.json` (Lead only)

1. Open the official JORADP issue PDF link in your browser and copy the PDF URL.
2. Set `base_url` to the `https://<host>` origin, and set `url_template_ar` / `url_template_fr` by replacing the year and PDF filename parts with `{year}` and `{filename}` (or `{number3}` / `{number}`).
3. Read the site's terms of use and `robots.txt`, record `licence`, `terms_url`, `terms_summary`, and `terms_checked_on` (`YYYY-MM-DD`), then set `automatic_download_ok` to `true`.
4. Set `COLLECT_CONTACT` in your local `.env` before running a real download.

## Sources

Index of Journal officiel issues: UpGrowth (2026), Algerian Official Journal index: 5,288 issues, 1962 to 2026, upgrowth.dz/en/datasets/journal-officiel-1962-2026, CC BY 4.0. The licence covers the index, not the PDFs; the PDFs are published by the Secretariat general du Gouvernement on joradp.dz and are not hosted by UpGrowth.
