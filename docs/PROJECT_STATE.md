# Project state and evidence

**Reviewed:** 22 December 2026. **Source baseline:** [29d466a](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/commit/29d466a023a6059093aefde3070727dedb0d9c1f). Remote GitHub inspection, not a local checkout or new HF inspection. This page is a dated evidence index, not authorisation or a live inventory. Use [AGENTS.md](../AGENTS.md) for discovery and safeguards.

## Vision and architecture

The initial offline-first controller (18 November, PR #1) was designed to preserve original images and stable manga/chapter/page IDs, make imports auditable, and separate private media from public code. It evolved into a Windows-friendly Python CLI plus protected GitHub Actions intake for the existing private HF dataset. The Retriever acquires authorised inputs and proposes metadata; the Controller independently validates and owns canonical media/manifests/catalogue; the Library owns authenticated serving, reader UX and personal data. The Novel Controller is a UX reference, not a schema dependency. No Controller web server, public media distribution, paid service or separate deployment pipeline.

The [architecture](ARCHITECTURE.md), [data contract](DATA_CONTRACTS.md) and [handbook](REPOSITORY_HANDBOOK.md) own the technical details. Canonical data/library.json (schema v1), data/manifests/, data/manga/, data/covers/ and private control/ingest records; local candidate catalogue.json and legacy root catalogue are not reader entry points. Original bytes and IDs are invariant.

## Capability status

| Capability | Evidence level / limitation |
|---|---|
| Folder/ZIP/CBZ and flat numbered image intake, bounded decoding, hashing, stable registry, local verified backups/mock restore | Implemented, synthetic CI verified; production imports exercised the validated bundle pipeline. |
| Canonical HF migration and selected-title append-only imports | Production-write verified in November; legacy originals retained, historic workflows retired. |
| General bulk upload and owner-agent staging/preview/apply | Implemented and production-verified for specific staged imports in December; not proof of arbitrary future input, failure recovery or current environment readiness. |
| Source quarantine, multi-candidate preparation and bounded continuation | Completed fixed-scope production operation; executable workflows retired. Scripts/tests are historical, no future authorisation. |
| Metadata and original covers | Production-write verified for specific batches; generic direct cover ZIP path implemented/CI-tested, not independently exercised for every scenario. Manual values preserved; source rights/language limitations remain. |
| List, conflicts, inventory, quick/manifest/deep integrity, sync, reports, downloads, cover completeness, Retriever comparison | Implemented/CI-verified; historical read-only smoke verified selected operations. Quick inventory is not deep byte verification. |
| Reversible de-list/re-list, local .part cleanup, identity migration | Implemented/synthetic verified; no claim of comprehensive live mutation or remote disaster recovery validation. Whole-dataset wipe disabled. |
| Independent full-media off-platform backup and isolated cloud restore | Pending owner evidence; catalogue backup and HF ref alone are insufficient. |
| Private management smoke | Implemented/read-only historically verified; fixed five-title expectations stale. Overlapping PR #47 is unmerged; reconcile before dispatch. |
| Reader compatibility and authenticated UI | Canonical schema used by consumer; publication enum aligned in #37. Current authenticated visual verification and correction recovery review pending. |
| Actions housekeeping | Merged and executed; six workflow definitions, no artefacts/caches at last maintenance, ten skipped-only runs deleted; default retention setting inaccessible. |

## Evolution and dated evidence

| Date | Milestone / evidence |
|---|---|
| 18–19 Nov | Foundation #1; snapshot integrity #2, CSV #3, registry locking #4, streaming and bounded imports #6–7/#10, stable path migration #9; read-only HF health #12; archive preflight #13–17. |
| 20 Nov | Initial legacy upload #19; incompatible root layout superseded by #21/#24 canonical migration ([run 44688125929](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/44688125929)); four additional titles #25 ([44695678186](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/44695678186)), metadata/covers #26–27 ([44709783893](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/44709783893)). Management menu #28, read-only smoke #30 ([44721448011](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/44721448011)). Flat intake #32, diagnosed JPEG recovery #33–34. |
| 23–26 Nov | Status enum #37, owner-agent exact preview/apply #35 and synthetic safety rehearsal #40. |
| 4 Dec | Private source preservation #41 ([47394224082](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/47394224082)), preparation #42–43 ([47398679173](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/47398679173)), first protected import ([47400051337](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/47400051337)) and remaining approved sequence #44 ([47410537204](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/47410537204)). Five imported titles, 771 chapters and 16,385 pages verified across the sequence; resulting catalogue count 12. |
| 5 Dec | Metadata-only backfill #45 ([47504682956](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/47504682956)): five covers, 30 changed fields, five rights records, seven unrelated records preserved, zero chapter/page writes, two existing alias fields preserved. No unresolved preview conflicts. |
| 21 Dec | #48 retired ten one-off workflows and guarded housekeeping ([50868260517](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/50868260517)); four master CI jobs passed ([50867989834](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/50867989834)), 189 tests observed per Ubuntu 3.12 job. |

The last verified production write was 5 December, not a fresh private dataset read. Exact operational revisions belong in approved private evidence and existing run receipts; do not publish new private inventory details. Prior successful writes do not prove all current controls configured. The November five-title baseline is historical.

## Failure patterns and lessons

- Legacy catalogue shape broke consumer compatibility: use canonical envelope and relative paths, not renamed IDs.
- Concurrent registry writes and stale plans can corrupt identity or overwrite state: locks, atomic publication, expected parent, exact fingerprints and checkpoint reconciliation.
- Unsafe archives, misleading cover extensions and corrupted JPEGs: bounded traversal and actual decoding; visual review for damaged content, no fabricated repair or automatic transcoding.
- Expiring artefacts and ambiguous chapter labels: preserve authorised originals privately first; reject conflicting leading labels, distinguish narrative references; do not infer missing pages or language from metadata.
- Metadata enrichment may fail after media publication: preserve successful pages and replan metadata-only; never silently replace existing manual values.
- Unrelated issue comments previously occupied the import concurrency group: gate jobs first. Retain useful production evidence; no public media artefacts or repeated per-title workflows.
- Rights attestations and source-language evidence are not independent redistribution or English-page verification. The December batch retained documented review exceptions and repeated source pages; do not generalise those approvals.

## Workflows and next steps

Current definitions: ci.yml (Linux/Windows × Python 3.11/3.12; unittest/Ruff/mypy/pip-audit and shell syntax), private-agent-manga-ingest.yml (owner/master exact ticket), hf-legacy-recovery.yml (manual owner/master), hf-private-health.yml and private-manga-management-smoke.yml (protected read-only), actions-housekeeping.yml (reviewed repository-only cleanup). Read actual definitions for triggers; no scheduled destructive task. HF_TOKEN is a scoped secret; MANGA_APPLY_ENABLED must be exactly true for apply, independent environment approval remains required. Current values/reviewer policy not visible to this audit.

[Roadmap](ROADMAP.md) owns priorities, including #38 and #39, smoke reconciliation, recovery and authenticated reader checks. Update this page and the relevant private Engineering Control Centre record after material changes, with actual source/CI and operational evidence.
