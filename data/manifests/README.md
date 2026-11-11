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
