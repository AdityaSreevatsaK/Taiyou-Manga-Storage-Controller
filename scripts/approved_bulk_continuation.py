"""One explicitly owner-authorised, immutable bulk continuation; not a general auto-apply."""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

from scripts.github_manga_ingest import (
    OWNER,
    QUEUE_ISSUE_NUMBER,
    QUEUE_ISSUE_TITLE,
    _preflight,
    _read_stage,
    execute,
    extract_private_package,
)
from taiyou_manga.builder import load_json
from taiyou_manga.domain import ControllerError
from taiyou_manga.hf_layout import CANONICAL_CATALOGUE, MAX_LIBRARY_BYTES, validate_library
from taiyou_manga.hf_manage import snapshot
from taiyou_manga.hf_metadata import _read_file
from taiyou_manga.hf_upload import DATASET
from taiyou_manga.metadata import load_candidates, reconcile

# The five reviewed previews are bound to their original immutable dataset
# revision. No arbitrary ticket or approval fingerprint can be supplied.
BASE = "4f3fe375c3e2e7d991d25a7fbd612d64a48eb464"
ITEMS = (
    (
        "427b7a0fe51b6d2e294143b320f83dc7",
        "5690192688421867c446f3e1f3a4548c7756fac228cbce313c8a89cd4e7bf562",
        266,
        5158,
    ),
    (
        "d89492598e34d5e9ee7e3606afbd1607",
        "b4f7b711a340c2cad3afb40944c2808666fecbe9dcb8295acd2695ce5acab936",
        123,
        2661,
    ),
    (
        "b9b0de3980936f859b28e6d4c641ceaf",
        "9c65070f1cffb8b0870d8189cc1ebbc4a9eae3a2b597616f3e10221adfb72422",
        68,
        3090,
    ),
    (
        "6e53d94fe176af2abd6b651824615ecf",
        "6f7b7da6b0a0e1e1547fd10c644a4ed2feef7b64bc52b72aa52d6be63d326af7",
        75,
        761,
    ),
    (
        "352d0eacdcbb5f2ba3e9aef8fbbacc97",
        "2c12e5b2119cc996af38e9a3efa9192fe83dbc882184a1c198e34e0d3daa3a6c",
        239,
        4715,
    ),
)
COMMAND = re.compile(r"^/manga-approved-batch ([0-9a-f]{40})$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ControllerError(message)


def parse_command(event: dict, name: str, actor: str, ref: str) -> str:
    require(
        actor == OWNER and ref == "refs/heads/master" and name == "issue_comment",
        "Owner command on master required",
    )
    issue, comment = event.get("issue", {}), event.get("comment", {})
    require(
        issue.get("number") == QUEUE_ISSUE_NUMBER
        and issue.get("title") == QUEUE_ISSUE_TITLE
        and issue.get("pull_request") is None
        and comment.get("user", {}).get("login") == OWNER,
        "Dedicated owner import queue required",
    )
    match = COMMAND.fullmatch(comment.get("body", ""))
    if match is None:
        raise ControllerError("Invalid bounded batch command")
    return match.group(1)


def entries_by_id(entries: list[dict]) -> dict:
    return {entry["id"]: entry for entry in entries}


def check_head(
    expected_revision: str,
    expected_entries: list[dict],
    baseline_paths: set[str],
    revision: str,
    entries: list[dict],
    paths: set[str],
) -> None:
    require(revision == expected_revision, "Unexpected private dataset revision")
    require(entries_by_id(entries) == entries_by_id(expected_entries), "Unexpected catalogue change")
    require(baseline_paths.issubset(paths), "Previously existing private files missing")


def check_plan(original: dict, extra: dict, plan: dict, actual_extra: dict) -> None:
    # Only revision and catalogue hash may change between authorised steps.
    ignored = {"expectedRevision", "catalogueSha256"}
    require(
        {k: v for k, v in original.items() if k not in ignored}
        == {k: v for k, v in plan.items() if k not in ignored}
        and extra == actual_extra,
        "Approved candidate scope changed",
    )
    require(plan["status"] == "ready" and plan["new"] == 1, "Expected one new conflict-free title")


def projected_entry(bundle: Path, candidate: Path, existing: list[dict], paths: set[str]) -> dict[str, Any]:
    entry = load_json(bundle / "catalogue.json")[0]
    rows, _ = load_candidates(candidate)
    merged, covers, _, conflicts = reconcile([*existing, entry], rows, candidate.parent, paths)
    require(not covers and not conflicts, "Scope allows only previously previewed metadata")
    return next(row for row in merged if row["id"] == entry["id"])


def run(token: str, approved_head: str) -> None:
    require(os.environ.get("MANGA_APPLY_ENABLED") == "true", "Protected apply disabled")
    require(bool(HEX40.fullmatch(approved_head)), "Invalid predecessor revision")
    api, head, paths, _, current = snapshot(token)
    require(head == approved_head and head != BASE, "Verified first import revision required")
    info = api.dataset_info(DATASET, revision=BASE, token=token)
    require(info.private is True and info.sha == BASE, "Original private preview revision unavailable")
    base_paths = set(api.list_repo_files(DATASET, repo_type="dataset", revision=BASE, token=token))
    raw = _read_file(CANONICAL_CATALOGUE, BASE, token, MAX_LIBRARY_BYTES)
    old = validate_library(json.loads(raw))
    require(len(old) == 7, "Unexpected original catalogue scope")
    plans = []
    # Reproduce every original fingerprint before the first additional write.
    # The original input hashes, rights, IDs, counts and metadata are bound
    # by these fingerprints. Current packages must still match exactly.
    for ticket, fingerprint, chapters, pages in ITEMS:
        package, manifest, _ = _read_stage(token, ticket)
        with tempfile.TemporaryDirectory(prefix="approved-batch-preflight-") as directory:
            bundle, candidate = extract_private_package(package, Path(directory))
            plan, signature, extra = _preflight(bundle, candidate, manifest, BASE, base_paths, raw, old)
            require(
                signature == fingerprint
                and plan["new"] == 1
                and manifest["chapters"] == chapters
                and manifest["pages"] == pages
                and extra["coverCount"] == 0,
                "Immutable owner-approved preview no longer matches",
            )
            entry = projected_entry(bundle, candidate, old, base_paths)
            plans.append((ticket, package, manifest, plan, extra, entry))
    require(len({record[-1]["id"] for record in plans}) == 5, "Duplicate approved identities")
    expected = [*old, plans[0][-1]]
    check_head(approved_head, expected, base_paths, head, current, paths)
    print(
        json.dumps({"status": "approved-batch-preflight-passed", "remaining": 4, "revision": head}),
        flush=True,
    )

    for ticket, package, manifest, original, extra, entry in plans[1:]:
        _, revision, paths, catalogue, current = snapshot(token)
        check_head(head, expected, base_paths, revision, current, paths)
        with tempfile.TemporaryDirectory(prefix="approved-batch-live-") as directory:
            bundle, candidate = extract_private_package(package, Path(directory))
            plan, signature, actual_extra = _preflight(
                bundle, candidate, manifest, revision, paths, catalogue, current
            )
            check_plan(original, extra, plan, actual_extra)
            require(
                projected_entry(bundle, candidate, current, paths) == entry,
                "Projected catalogue record changed",
            )
        # Exact live revision and fingerprint still enforced by the original
        # execute path. This limited batch consent permits ONLY known changes
        # from the preceding approved imports, not arbitrary fresh previews.
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            result = execute(
                token,
                {"ticket": ticket, "phase": "apply", "revision": revision, "fingerprint": signature},
            )
        require(
            result["status"] == "private-canonical-upload-verified"
            and result["uploadedNew"] == 1
            and result["deepVerifiedNewPages"] == manifest["pages"]
            and result["chapters"] == manifest["chapters"]
            and result["preExistingMangaPreserved"] == len(expected),
            "Approved import not fully verified",
        )
        head = result["revision"]
        expected.append(entry)
        _, current_head, current_paths, _, current = snapshot(token)
        check_head(head, expected, base_paths, current_head, current, current_paths)
        print(json.dumps(result, sort_keys=True), flush=True)
    print(
        json.dumps(
            {
                "status": "approved-batch-complete",
                "revision": head,
                "catalogueCount": len(expected),
                "newlyVerifiedPages": sum(item[3] for item in ITEMS[1:]),
                "newChapters": sum(item[2] for item in ITEMS[1:]),
                "publicArtifacts": 0,
                "mediaDeleted": 0,
            }
        ),
        flush=True,
    )


def main() -> int:
    try:
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
        head = parse_command(
            event, os.environ["GITHUB_EVENT_NAME"], os.environ["GITHUB_ACTOR"], os.environ["GITHUB_REF"]
        )
        run(os.environ["HF_TOKEN"], head)
        return 0
    except Exception as exc:
        print(f"PRIVATE_APPROVED_BATCH_REFUSED: {type(exc).__name__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
