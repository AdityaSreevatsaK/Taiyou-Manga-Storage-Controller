# Tests and evidence

**Updated context (22 December 2026):** The exact 21 December master CI run [50867989834](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/50867989834) passed all four jobs; its Ubuntu 3.12 job reported 189 tests. See [Project state](PROJECT_STATE.md) for production receipts and limitations. Historical counts below are not current requirements.

Offline tests cover valid and corrupt PNGs, MIME mismatch, decoded size limits, natural ordering, ZIP/CBZ traversal, ordinary directory entries, case-insensitive duplicates and compressed size quotas, symlinks, suspicious compression, non-images, aggregate folder/import quotas, incremental chapter processing, stable IDs after title updates, idempotent rebuilds, guarded cross-process registry writes, duplicate/case-colliding ID rejection, pre-publish verification and failed-publish recovery, strict manifest validation, missing assets, duplicate pages, revision conflicts, no-op mock reruns, unapproved mock write rejection, full-media backup integrity and non-destructive restoration. Mock revisions detect rights/catalogue/manifest edits and refuse modified or missing snapshots. Private CSV reports are tested for formula injection, idempotent refusal, corrupt input and accurate chapter aggregates.

At PR #4 (18 November 2026), the matrix passed **38 tests** on each of Windows/Linux and Python 3.11/3.12, plus Ruff formatting/linting, mypy and pip-audit. The actual workflow run is the source of truth for newer changes. `hf-health` validation has no live CI invocation. No credentials or private content are needed.

Run `python -m unittest discover -s tests -v` with Pillow installed. Then `python -m ruff format --check .`, `python -m ruff check .`, `python -m mypy src/taiyou_manga`, `python -m pip_audit`. CI matrix: Windows/Linux, Python 3.11/3.12. Do not claim that hosted CI passed until the actual PR workflows complete.

**Unverified pending work:** multi-process mock revision race, realistic interrupted remote uploads, private HF authorisation failures, AVIF portability on the four CI runners, full browser/reader compatibility and cloud restore. These require additional dedicated tests before any live writes.

The `tests/test_identity_migration.py` suite covers full series-folder renames, immutable series/chapter/page identities, preview-only mode, stale revision rejection, mandatory backups, incomplete plans, case collisions, failed atomic writes, concurrent locks, and reverse-plan recovery.

Source traversal tests also cover limiting nested source directory depth, maximum discovered filesystem entries, fail-closed partial imports, and CLI validation of out-of-range limits.

CI's Checkout and Setup Python actions use their Node 24-compatible major releases, pinned to immutable commit SHAs. The full Python 3.11/3.12 × Windows/Linux matrix must pass before every merge.

The offline ReLIFE synthetic tests validate CBZ ComicInfo metadata, 12-artefact chapter integrity assumptions, chapter-number reconciliation, missing ranges, tampering, full image checksum verification and read-only source handling. Real pages are never included in CI.

The ReLIFE artefact fetcher is tested without network access for expected batch membership, signed download redirect trust, size limits and partial-file cleanup. The dedicated historical source workflow was retired; do not reacquire real source files during routine testing.

Current regression suites include flat source parsing, corrupt JPEG diagnostics, private staging and owner-event validation, exact preview fingerprints, deep verification and fail-closed apply, bounded source quarantine/continuation, and metadata-only backfill. Historical batch suites test the preserved scripts, not active deployment entry points. Validate current CI job logs for exact counts and dependency audit outcomes. No private credentials are needed for normal CI.
