"""Preserve one owner-authorised, digest-pinned bulk source in private quarantine only."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import urllib.request
import zipfile
from pathlib import Path

from scripts.fetch_relife_actions_artifacts import _NoRedirect, _signed_download_url, _valid_blob_url
from scripts.github_manga_ingest import sha256_file
from taiyou_manga.domain import ControllerError
from taiyou_manga.hf_manage import normalized_title, snapshot
from taiyou_manga.hf_upload import DATASET
from taiyou_manga.relife_intake import _check_archive_info

RUN = 47285895161
ARTIFACT = 15825235281
SIZE = 4119036597
SHA = "657373c01e28ee1bf02baf7e482281a7cf4bbe263551235a24cf36579e5e174e"
SOURCE_COMMIT = "098386ba7fc9e0e1982c6b675ff09a18b88c7ee1"
PREFIX = f"ingest/source-quarantine/{RUN}"
EXPECTED = {
    "kimi-no-iru-machi": (261, ("Kimi no Iru Machi", "A Town Where You Live")),
    "love-hina": (120, ("Love Hina",)),
    "lovely-complex": (66, ("Lovely Complex", "Love Com", "Love Complex", "Love★Com")),
    "mado-kara-madoka-chan": (74, ("Mado kara Madoka-chan", "Madoka from the Window")),
    "nisekoi": (229, ("Nisekoi", "Nisekoi: False Love")),
}


def require(condition, message):
    if not condition:
        raise ControllerError(message)


def download(path: Path, token: str) -> None:
    require(bool(token), "Missing source Actions read token")
    url = _signed_download_url(token, ARTIFACT)
    require(_valid_blob_url(url), "Invalid source download host")
    request = urllib.request.Request(  # noqa: S310 - validated HTTPS GitHub-owned blob origin
        url, headers={"User-Agent": "Taiyou-private-source-preservation"}
    )
    digest = hashlib.sha256()
    size = 0
    source_context = urllib.request.build_opener(_NoRedirect).open(request, timeout=120)
    with source_context as stream, path.open("xb") as output:
        while block := stream.read(1024 * 1024):
            size += len(block)
            require(size <= SIZE, "Source exceeds pinned size")
            digest.update(block)
            output.write(block)
    require(size == SIZE and digest.hexdigest() == SHA, "Source byte identity mismatch")


def read_report(zf: zipfile.ZipFile, members: dict, name: str) -> dict:
    require(name in members and 0 < members[name].file_size <= 4_000_000, "Missing or oversized report")
    result = json.loads(zf.read(members[name]))
    require(isinstance(result, dict) and result.get("schemaVersion") == 1, "Invalid source report")
    return result


def inspect(path: Path, expected: dict = EXPECTED, expected_pages: int = 16385) -> list[dict]:
    """Validate the outer archive and every reported CBZ checksum before quarantine."""
    with zipfile.ZipFile(path) as zf:
        members = {}
        seen = set()
        total = 0
        for info in zf.infolist():
            _check_archive_info(info, is_dir=info.is_dir())
            key = info.filename.rstrip("/").casefold()
            require(key not in seen, "Duplicate source member")
            seen.add(key)
            if info.is_dir():
                continue
            total += info.file_size
            require(0 < info.file_size and total <= 5_000_000_000, "Source exceeds archive budget")
            members[info.filename] = info
            require(len(members) <= 3000, "Too many source members")
        bulk = read_report(zf, members, "manga-bulk-status.json")
        require(
            bulk.get("mode") == "full"
            and bulk.get("status") == "verified-local-batches"
            and bulk.get("ownerConfirmedEnglishForFull") is True,
            "Source report lacks successful full selection and English attestation",
        )
        titles = bulk.get("titles")
        require(isinstance(titles, list) and len(titles) == len(expected), "Unexpected title count")
        require({row.get("slug") for row in titles} == set(expected), "Unexpected title selection")
        used = {"manga-bulk-status.json"}
        inventory = []
        for title in titles:
            slug = title["slug"]
            count, names = expected[slug]
            require(
                title.get("title") == names[0]
                and title.get("status") == "passed"
                and title.get("expectedMainChapters") == count,
                "Title report conflicts with pinned selection",
            )
            expected_ranges = [
                str(start) if start == count else f"{start}-{min(start + 19, count)}"
                for start in range(1, count + 1, 20)
            ]
            batches = title.get("batches")
            require(
                isinstance(batches, list) and [row.get("selection") for row in batches] == expected_ranges,
                "Missing or unexpected chapter ranges",
            )
            pages = chapters = review_batches = 0
            for batch in batches:
                folder = f"{slug}/chapters-{batch['selection']}/"
                name = folder + "download-report.json"
                report = read_report(zf, members, name)
                used.add(name)
                require(
                    report.get("slug") == slug
                    and report.get("selectedChapters") == batch["selection"]
                    and report.get("rightsCheckedByUserNotIndependentlyVerified") is True,
                    "Batch identity or owner rights attestation missing",
                )
                archive_rows = report.get("archives")
                require(
                    isinstance(archive_rows, list)
                    and 1 <= len(archive_rows) <= 22
                    and report.get("verifiedArchiveCount") == len(archive_rows),
                    "Invalid chapter archive inventory",
                )
                batch_pages = 0
                for record in archive_rows:
                    filename = record.get("filename")
                    require(isinstance(filename, str) and filename.casefold().endswith(".cbz"), "Invalid CBZ")
                    matches = [
                        member
                        for member in members
                        if member.startswith(folder) and member.rsplit("/", 1)[-1] == filename
                    ]
                    require(len(matches) == 1 and matches[0] not in used, "Ambiguous source chapter")
                    member = matches[0]
                    info = members[member]
                    require(record.get("bytes") == info.file_size, "CBZ size mismatch")
                    digest = hashlib.sha256()
                    with zf.open(info) as source:
                        while block := source.read(1024 * 1024):
                            digest.update(block)
                    require(digest.hexdigest() == record.get("sha256"), "CBZ checksum mismatch")
                    page_count = record.get("pages")
                    require(type(page_count) is int and 1 <= page_count <= 1000, "Invalid page count")
                    batch_pages += page_count
                    used.add(member)
                require(
                    batch_pages == report.get("verifiedPages") == batch.get("pages"),
                    "Batch page count mismatch",
                )
                pages += batch_pages
                chapters += len(archive_rows)
                review_batches += int(report.get("requiresManualEnglishReview") is not False)
            require(pages == title.get("verifiedPages"), "Title page count mismatch")
            inventory.append(
                {
                    "slug": slug,
                    "title": names[0],
                    "mainChaptersExpected": count,
                    "sourceCBZs": chapters,
                    "reportedPages": pages,
                    "languageReviewBatches": review_batches,
                }
            )
        require(used == set(members), "Unrecognised source archive members")
        require(sum(row["reportedPages"] for row in inventory) == expected_pages, "Bulk page mismatch")
        return inventory


def stage(path: Path, token: str) -> dict:
    from huggingface_hub import CommitOperationAdd, hf_hub_download

    require(path.stat().st_size == SIZE and sha256_file(path) == SHA, "Source identity mismatch")
    inventory = inspect(path)
    api, revision, files, catalogue, entries = snapshot(token)
    info = api.dataset_info(DATASET, revision=revision, token=token)
    require(info.private is True, "Destination must remain private")
    archive_name = PREFIX + "/source.zip"
    receipt_name = PREFIX + "/receipt.json"
    require(archive_name not in files and receipt_name not in files, "Source quarantine already exists")
    existing = {
        normalized_title(name) for entry in entries for name in [entry["title"], *entry.get("aliases", [])]
    }
    for row in inventory:
        row["possibleExistingTitle"] = any(
            normalized_title(name) in existing for name in EXPECTED[row["slug"]][1]
        )
    receipt = {
        "schemaVersion": 1,
        "kind": "private-source-quarantine-not-candidate",
        "sourceRun": RUN,
        "artifactId": ARTIFACT,
        "sourceCommit": SOURCE_COMMIT,
        "sourceSha256": SHA,
        "sourceBytes": SIZE,
        "catalogueRevisionBefore": revision,
        "inventory": inventory,
        "canonicalPublicationApproved": False,
        "independentPageDecodeComplete": False,
    }
    receipt_bytes = (json.dumps(receipt, sort_keys=True) + "\n").encode()
    result = api.create_commit(
        repo_id=DATASET,
        repo_type="dataset",
        revision="main",
        parent_commit=revision,
        token=token,
        operations=[
            CommitOperationAdd(path_in_repo=archive_name, path_or_fileobj=str(path)),
            CommitOperationAdd(path_in_repo=receipt_name, path_or_fileobj=receipt_bytes),
        ],
        commit_message=f"Preserve verified source run {RUN} in private quarantine",
        num_threads=2,
    )
    new_revision = result.oid
    _, actual, new_files, new_catalogue, _ = snapshot(token)
    require(actual == new_revision and new_catalogue == catalogue, "Canonical snapshot changed")
    require(new_files == files | {archive_name, receipt_name}, "Unexpected private file changes")
    remote = Path(
        hf_hub_download(DATASET, archive_name, repo_type="dataset", revision=new_revision, token=token)
    )
    require(remote.stat().st_size == SIZE and sha256_file(remote) == SHA, "Private read-back mismatch")
    private_receipt = Path(
        hf_hub_download(DATASET, receipt_name, repo_type="dataset", revision=new_revision, token=token)
    )
    require(private_receipt.read_bytes() == receipt_bytes, "Private receipt read-back mismatch")
    return {
        "status": "private-source-quarantine-verified",
        "revision": new_revision,
        "titles": len(inventory),
        "sourceCBZs": sum(row["sourceCBZs"] for row in inventory),
        "reportedPages": sum(row["reportedPages"] for row in inventory),
        "possibleDuplicateTitles": sum(row["possibleExistingTitle"] for row in inventory),
        "languageReviewBatches": sum(row["languageReviewBatches"] for row in inventory),
        "canonicalCatalogueChanged": False,
    }


def main() -> int:
    try:
        path = Path(os.environ["RUNNER_TEMP"]) / "bulk-source-pinned.zip"
        if sys.argv[1:] == ["download"]:
            download(path, os.environ["GITHUB_TOKEN"])
            print("Pinned source download verified")
        elif sys.argv[1:] == ["stage"]:
            print(json.dumps(stage(path, os.environ["HF_TOKEN"]), sort_keys=True))
        else:
            raise ControllerError("Unsupported phase")
        return 0
    except Exception:
        # Do not print private inventory, exception URLs, paths, tokens or response bodies.
        print("Private source preservation failed closed; inspect authorised configuration", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
