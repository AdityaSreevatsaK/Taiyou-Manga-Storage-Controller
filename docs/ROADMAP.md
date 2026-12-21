# Manga Storage Controller roadmap

Reviewed 22 December 2026. [Project state](PROJECT_STATE.md) records completed and verified work; this roadmap grants no live-write permission.

| Priority | Remaining work | Acceptance / dependency |
|---|---|---|
| P0 | Verify current protected import readiness ([#39](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/issues/39)) | Owner verifies environment reviewers, branch scope, token and current private snapshot; independently verified full-media backup and isolated restore before risking existing originals. Prior successful uploads do not close the readiness checklist. |
| P0 | Reconcile management smoke's historical fixed five-title expectation | Review overlapping PR #47 against current master; make checks inventory-based, manual and read-only, preserve completeness/identity checks; no private dispatch without approval. |
| P0 | Recovery from partial publication | Exercise interrupted uploads, stale parent, metadata-only follow-up and restore with synthetic/private authorised fixtures. Never purge original objects. |
| P1 | Resolve publication status semantics and Library correction recovery ([#38](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/issues/38)) | Shared producer/consumer fixture and explicit distinction between publication and personal reading status. Review Library backup behaviour. |
| P1 | Improve reusable imports and operational UX | Generic stage handover for supported formats, bounded resume/progress, source edition matching and exception reports; no hardcoded per-title jobs or automatic approvals. |
| P1 | Verify reader integration | Owner-authenticated catalogue refresh, covers, ordered chapters and progress preservation; no public proof of private UX. |
| P2 | Improve download/backup and sync verification | Byte equality vs catalogue equality, independent full-media backup and restore cadence, format/AVIF portability and cross-repo contract tests. |
| P2 | Sustainable maintenance | Apply housekeeping policy, verify administrative retention when accessible; update docs and Control Centre on material changes. |

Non-goals: scraper, public hosting, personal reading state, EPUB schema, silent metadata replacement, whole-dataset deletion or irreversible purge. Prefer synthetic evidence over risky live writes. No paid services.
