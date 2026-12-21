# GitHub Actions housekeeping

## Standing policy

No paid compute/storage, no routine artefact or cache upload. Retention for a justified future CI artefact: 1 day; diagnostic/deployment artefact: 7 days; longer only with documented dependency, recovery or audit rationale. The existing workflows upload no artefacts and configure no cache. Repository default log/artefact retention is an administrative setting, not verified by the connector. Keep production evidence, recovery refs, branch checks, security results and unconsumed source artefacts. Never put private content in Actions storage.

## Baseline audit, 21 December 2026

At source commit 7282f8e0ddfc6e075d9b67c5335bbabafb0c756a: 15 workflow files, 250 runs, 187 CI runs, 0 stored repository artefacts, 0 active runs. Ten skipped-only issue-comment runs have no executed jobs; the exact reviewed IDs are in the maintenance script. Cache inventory and repository retention settings were not accessible via the connector.

## Retirement

Remove these completed/superseded workflow definitions from the executable directory. The exact originals remain in [Git history](https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller/tree/7282f8e0ddfc6e075d9b67c5335bbabafb0c756a/.github/workflows); no recovery implementation or private dataset files are removed.

- five-manga-private-metadata-update.yml
- private-approved-bulk-continuation.yml
- private-bulk-candidate-prepare.yml
- private-bulk-metadata-backfill.yml
- private-bulk-source-preserve.yml
- relife-canonical-migrate.yml
- relife-private-hf-upload.yml
- relife-source-preflight.yml
- selected-manga-canonical-hf-upload.yml
- selected-manga-source-verify.yml

Successful historical evidence to preserve: legacy recovery 44682322328; canonical migration 44688125929; selected import 44695678186; earlier metadata 44709783893; source quarantine 47394224082; candidate preview 47398679173; batch continuation 47410537204; metadata backfill 47504682956. Preserve all successful, failed and cancelled historical runs in this cleanup, including CI.

Retained: four-platform CI matrix, generic protected private ingest, manual legacy recovery (owner/master only, same write concurrency group), read-only health and management smoke. CI cancels obsolete PR checks, not running master checks. Move private-ingest concurrency to its gated job so unrelated issue comments do not occupy the private write queue.

## Guarded maintenance

The owner-only housekeeping workflow uses only the repository-scoped GitHub token with Actions write permission in its single job. No HF environment, secrets or network access to private media. Manual dispatch is inventory only; the exact reviewed issue #46 command is the bounded prune mode. It rechecks each skipped run and confirms zero artefacts and no executed steps before deletion. If no competing run is active, prune caches last accessed more than seven days ago; verify current last access before deletion and report exact counts/bytes. Keep all unknown artefacts. No schedule. Do not extend the allowlist without fresh evidence and reviewed authorisation. Report actual results, not estimated savings. Repository retention settings and any inaccessible API must be reported separately.
