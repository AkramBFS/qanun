# Database Migrations

This directory contains the database schema definitions and numbered migration files.

## Rules

- **Numbered migration files**: Migration files must strictly follow the format `0001_name.sql`, `0002_name.sql`, etc. Versions run sequentially from `0001` upwards with no gaps and no duplicate version prefixes.
- **Never edit an applied migration**: Once a migration is applied or committed, its contents and SHA-256 hash are recorded in the `schema_migrations` tracking table. Modifying an applied migration script will cause a `MigrationChecksumError`.
- **Every schema change is a new file**: Schema evolutions, new tables, alters, and index adjustments must be placed in a new sequentially numbered migration file.
- **How to run migrations**: Run `python tools/run.py db-init` (or `make db-init`) to apply all pending migrations against the configured SQLite database.
- **Generated ER diagram**: The entity-relationship diagram at `docs/diagrams/er.mmd` is generated directly from these migration files via `python tools/gen_er.py`. Do not edit `er.mmd` by hand.
