# GitHub Actions housekeeping and retention

Audit baseline: 21 December 2026, master 7282f8e0ddfc6e075d9b67c5335bbabafb0c756a. GitHub returned 250 distinct historical runs across five pages, including 187 ordinary CI runs (93 successful, 94 failed); all historical runs were completed. Repository Actions artefact inventory returned zero retained artefacts (0 bytes). Cache inventory and repository retention settings were not accessible via the connected API; do not report them as zero or modified. Historical run deletion is not available via that connector. No storage reclaimed is claimed.

## Active workflow policy

| Workflow | Purpose and trigger |
| --- | --- |
| ci.yml | Four synthetic Windows/Linux Python 3.11/3.12 jobs, PRs, master push, manual. Cancel superseded PR runs only. No artefacts or persistent cache. |
| private-agent-manga-ingest.yml | Existing owner-command/dispatch guarded private import; job-level shared concurrency after guard, no cancellation of running private operation. Exact approval and protected environment unchanged. |
| hf-private-health.yml | Existing protected read-only private health check; unchanged. |
| private-manga-management-smoke.yml | Manual protected read-only check of current counts, completeness and sample manifests. No fixed five-title baseline; missing metadata remains a failure. No private test is dispatched by this housekeeping change. |

No workflow uploads Actions artefacts or configures a persistent Actions cache. Keep routine CI artefact-free; if necessary, use 1 day retention for routine CI output, 7 days for diagnostics and deployment artefacts, longer only with a documented dependency. Never retain private source or HF caches in Actions. No paid services or additional token privileges.

## Retired executable workflows

All definitions remain available at the exact baseline Git commit; reusable scripts, tests, private storage and recovery branches are unchanged. The original historical runs are deliberately retained as evidence. The December batch source preservation, candidate preparation, continuation and metadata backfill were confirmed complete from their job logs. The November legacy recovery, preflight, migration, upload and metadata milestones have recorded successful runs and handbook evidence. The legacy uploader was already a deliberately blocked stub.

| Retired workflow | Historical successful run |
| --- | --- |
| [five-manga-private-metadata-update.yml](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/blob/7282f8e0ddfc6e075d9b67c5335bbabafb0c756a/.github/workflows/five-manga-private-metadata-update.yml) | [44709783893](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/44709783893) |
| [hf-legacy-recovery.yml](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/blob/7282f8e0ddfc6e075d9b67c5335bbabafb0c756a/.github/workflows/hf-legacy-recovery.yml) | [44682322328](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/44682322328) |
| [relife-canonical-migrate.yml](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/blob/7282f8e0ddfc6e075d9b67c5335bbabafb0c756a/.github/workflows/relife-canonical-migrate.yml) | [44688125929](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/44688125929) |
| [relife-private-hf-upload.yml](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/blob/7282f8e0ddfc6e075d9b67c5335bbabafb0c756a/.github/workflows/relife-private-hf-upload.yml) | [44676466533](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/44676466533) |
| [relife-source-preflight.yml](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/blob/7282f8e0ddfc6e075d9b67c5335bbabafb0c756a/.github/workflows/relife-source-preflight.yml) | [44598934601](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/44598934601) |
| [selected-manga-canonical-hf-upload.yml](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/blob/7282f8e0ddfc6e075d9b67c5335bbabafb0c756a/.github/workflows/selected-manga-canonical-hf-upload.yml) | [44695678186](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/44695678186) |
| [selected-manga-source-verify.yml](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/blob/7282f8e0ddfc6e075d9b67c5335bbabafb0c756a/.github/workflows/selected-manga-source-verify.yml) | [44684095074](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/44684095074) |
| [private-approved-bulk-continuation.yml](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/blob/7282f8e0ddfc6e075d9b67c5335bbabafb0c756a/.github/workflows/private-approved-bulk-continuation.yml) | [47410537204](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/47410537204) |
| [private-bulk-candidate-prepare.yml](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/blob/7282f8e0ddfc6e075d9b67c5335bbabafb0c756a/.github/workflows/private-bulk-candidate-prepare.yml) | [47398679173](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/47398679173) |
| [private-bulk-metadata-backfill.yml](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/blob/7282f8e0ddfc6e075d9b67c5335bbabafb0c756a/.github/workflows/private-bulk-metadata-backfill.yml) | [47504682956](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/47504682956) |
| [private-bulk-source-preserve.yml](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/blob/7282f8e0ddfc6e075d9b67c5335bbabafb0c756a/.github/workflows/private-bulk-source-preserve.yml) | [47394224082](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/actions/runs/47394224082) |

Do not rerun old approvals or recreate the obsolete workflows on master. Use the supported Controller CLI and protected generic import with a fresh operation-specific preview/approval. Recovery procedures and historic evidence remain intact; a historical HF ref does not prove an independent full-media backup.

## Repeatable housekeeping

Inventory all pages of workflows, runs, artefacts and caches; record retention settings, run status, age, dependencies, sizes, and deletion reasons. Keep production/import/recovery and security audit evidence, latest successful checks on active refs, active PR checks and unique failure diagnostics. Delete only explicitly identified resources after confirming no dependency or hold, and re-list to measure actual bytes removed. Do not bulk-delete by age or conclusion alone. Where administrative surfaces are unavailable, document the gap and use an authorised owner interface, not a new privileged cleanup job. Review at task start/end and periodically; no scheduled housekeeping runner is needed.
