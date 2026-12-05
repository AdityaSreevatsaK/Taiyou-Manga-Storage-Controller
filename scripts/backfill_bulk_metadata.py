"""Owner-authorised metadata-only backfill using a pinned Retriever review bundle."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener

from scripts.prepare_five_metadata_handover import _nested_artifact
from scripts.prepare_quarantined_bulk import opaque
from taiyou_manga.domain import ControllerError
from taiyou_manga.hf_metadata import _api, _snapshot, apply, preview
from taiyou_manga.images import check_bytes
from taiyou_manga.metadata import MAX_COVER_BYTES, load_candidates

BASE = "466be7d68ca81a74c6eef1e6fceec601bfa4c7ec"
ARTIFACT_SHA = "d2019a9c25546bb78d71a93a9a06410d29071cd7a854678ec0c51ebdb9daee40"
SOURCES = {
    "kimi-no-iru-machi": ("8f6c0971-2add-4a63-b238-74c033064502", "Kimi no Iru Machi", 266, 5158),
    "love-hina": ("b3fe7c22-0045-439a-9b74-82d43a19eeb4", "Love Hina", 123, 2661),
    "lovely-complex": ("7a1c6e41-6c2d-401e-90fe-baccb637a63e", "Lovely Complex", 68, 3090),
    "mado-kara-madoka-chan": ("1d8d129f-8566-49b8-8d81-feda6444cc7b", "Mado kara Madoka-chan", 75, 761),
    "nisekoi": ("ce16b1c3-d6bb-41e0-8671-d8b065248ba2", "Nisekoi", 239, 4715),
}
FIELDS = ("aliases", "creators", "creatorRoles", "tags", "synopsis", "publicationStatus")


def require(condition, message):
    if not condition:
        raise ControllerError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_bundle(path):
    require(path.is_file() and path.stat().st_size < 100_000, "Invalid review artefact size")
    require(digest(path.read_bytes()) == ARTIFACT_SHA, "Review artefact checksum mismatch")
    files = _nested_artifact(path, "manga-publication-metadata.zip")
    manifest = json.loads(files.pop("manifest.json"))
    require(
        manifest["records"] == 11
        and manifest["complete"] is True
        and manifest["imageBytesDownloaded"] == 0
        and manifest["privateCatalogueModified"] is False,
        "Unexpected Retriever manifest",
    )
    expected = {row["path"]: (row["bytes"], row["sha256"]) for row in manifest["files"]}
    require(
        expected == {name: (len(data), digest(data)) for name, data in files.items()},
        "Review bundle manifest mismatch",
    )
    return {slug: json.loads(files[f"candidates/{slug}.json"]) for slug in SOURCES}


def cover_url(record, source_id):
    cover = record["coverCandidate"]
    url = cover["sourceUrl"]
    require(
        cover["assetDownloaded"] is False
        and cover["rightsClearedForRedistribution"] is False
        and cover["status"] == "reference-only"
        and isinstance(url, str)
        and re.fullmatch(
            rf"https://uploads\.mangadex\.org/covers/{re.escape(source_id)}/"
            r"[A-Za-z0-9_-]{1,130}\.(jpg|jpeg|png|webp)",
            url,
        )
        is not None,
        "Invalid pinned cover reference",
    )
    return url


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ControllerError("Unexpected cover redirect")


def fetch_cover(url, destination):
    # URL is restricted to the pinned HTTPS MangaDex cover reference by cover_url.
    request = Request(  # noqa: S310
        url, headers={"User-Agent": "Taiyou-Manga-Controller/0.1 private-cover-backfill"}
    )
    with build_opener(NoRedirect()).open(request, timeout=30) as response:
        require(response.status == 200 and response.geturl() == url, "Unexpected cover response")
        data = response.read(MAX_COVER_BYTES + 1)
    require(len(data) <= MAX_COVER_BYTES, "Cover exceeds byte limit")
    checked = check_bytes(data, destination.name)
    destination.write_bytes(data)
    return checked


def select_fields(incoming, existing):
    fields = {}
    skipped = []
    for key in FIELDS:
        value = incoming.get(key)
        if key == "creatorRoles" and value:
            value = [{"name": row["name"], "role": row["role"]} for row in value]
        if not value or value == "unknown":
            continue
        old = existing.get(key)
        if old and not (key == "publicationStatus" and old == "unknown"):
            if old != value:
                skipped.append(key)
        else:
            fields[key] = value
    return fields, skipped


def run(token, artefact, root):
    api = _api(token)
    before_sha, before_paths, _, before = _snapshot(api, token)
    require(before_sha == BASE and len(before) == 12, "Dataset changed since approved batch")
    records = read_bundle(artefact)
    by_id = {entry["id"]: entry for entry in before}
    candidates = []
    skipped = {}
    (root / "covers").mkdir(parents=True, mode=0o700)
    target_ids = set()
    for index, (slug, (source_id, title, chapters, pages)) in enumerate(SOURCES.items(), 1):
        sid = opaque("mng", slug + "/series")
        target_ids.add(sid)
        entry = by_id[sid]
        require(
            entry["title"] == title
            and len(entry["chapters"]) == chapters
            and sum(ch["pageCount"] for ch in entry["chapters"]) == pages
            and not entry.get("cover"),
            "Unexpected private target identity or existing cover",
        )
        record = records[slug]
        origin = record["provenance"]
        require(
            record["schemaVersion"] == 1
            and record["candidateType"] == "publication-metadata"
            and record["match"]["source"] == "MangaDex"
            and record["match"]["sourceMangaId"] == source_id
            and record["match"]["canonicalTitle"] == title
            and record["metadata"]["title"] == title
            and origin["sourceEditionMatched"] is True
            and origin["operatorReviewRequired"] is True
            and origin["replaceManualMetadata"] is False
            and origin["sourceUrl"] == f"https://mangadex.org/title/{source_id}",
            "Unexpected source identity or provenance",
        )
        url = cover_url(record, source_id)
        extension = Path(url).suffix
        if extension == ".jpeg":
            extension = ".jpg"
        relative = f"covers/{slug}{extension}"
        checked = fetch_cover(url, root / relative)
        fields, excluded = select_fields(record["metadata"], entry)
        skipped[str(index)] = excluded
        fields["cover"] = {
            "file": relative,
            "rightsEvidence": "Owner authorised private-library retention; redistribution rights unverified.",
            "attribution": "Original creators and rights holders; cover reference supplied by MangaDex.",
        }
        when = datetime.fromisoformat(origin["retrievedAtUtc"])
        require(when.tzinfo is not None, "Missing retrieval timezone")
        candidates.append(
            {
                "mangaId": sid,
                "title": title,
                "source": {
                    "provider": "mangadex",
                    "sourceId": source_id,
                    "sourceUrl": origin["sourceUrl"],
                    "retrievedAt": when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                },
                "metadata": fields,
            }
        )
        print(
            json.dumps(
                {
                    "index": index,
                    "coverValidated": True,
                    "width": checked.width,
                    "height": checked.height,
                    "protectedFieldsSkipped": excluded,
                }
            ),
            flush=True,
        )
    candidate_path = root / "candidates.json"
    candidate_path.write_text(
        json.dumps({"schemaVersion": 1, "mediaKind": "manga-metadata-candidates", "candidates": candidates}),
        encoding="utf-8",
    )
    validated, _ = load_candidates(candidate_path)
    require({row["mangaId"] for row in validated} == target_ids, "Unexpected candidate scope")
    plan = preview(api, token, candidate_path)
    require(
        plan["status"] == "ready"
        and not plan["conflicts"]
        and plan["expectedRevision"] == BASE
        and {row["mangaId"] for row in plan["changes"]} == target_ids
        and len(plan["coverUploads"]) == len(plan["coverRights"]) == 5
        and plan["chapterOrPageWrites"] == plan["deleteOperations"] == 0
        and all(not row["missing"] for row in plan["after"]["entries"] if row["id"] in target_ids),
        "Preview outside approved scope or incomplete",
    )
    approved = root / "approved-plan.json"
    approved.write_text(json.dumps(plan, sort_keys=True), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "metadata-preview-verified",
                "revision": BASE,
                "fields": len(plan["changes"]),
                "covers": 5,
                "conflicts": 0,
                "chapterOrPageWrites": 0,
                "protectedFieldsSkipped": skipped,
            }
        ),
        flush=True,
    )
    # The owner explicitly approved this exact conditional five-title operation.
    # Existing apply recalculates and compares the entire preview before committing.
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        result = apply(api, token, candidate_path, approved, approve=True)
    after_sha, after_paths, _, after = _snapshot(api, token)
    require(result["status"] == "complete" and after_sha == result["revision"], "Apply not verified")
    expected_new = {row["path"] for row in plan["coverUploads"] + plan["coverRights"]}
    expected_new.add(plan["backupPath"])
    require(after_paths == before_paths | expected_new, "Unexpected private path change")
    require({row["id"] for row in after} == set(by_id), "Catalogue identities changed")
    for row in after:
        prior = by_id[row["id"]]
        if row["id"] not in target_ids:
            require(row == prior, "Unrelated catalogue record changed")
        else:
            require(
                all(
                    row.get(k) == v
                    for k, v in prior.items()
                    if k not in {*FIELDS, "cover", "metadataSources"}
                ),
                "Non-publication data changed",
            )
    for index, slug in enumerate(SOURCES, 1):
        row = next(item for item in after if item["id"] == opaque("mng", slug + "/series"))
        print(
            json.dumps(
                {
                    "index": index,
                    "cover": bool(row.get("cover")),
                    "synopsis": bool(row.get("synopsis")),
                    "creators": len(row["creators"]),
                    "creatorRoles": len(row.get("creatorRoles", [])),
                    "tags": len(row["tags"]),
                    "aliases": len(row["aliases"]),
                    "publicationStatus": row["publicationStatus"],
                    "provenanceFields": sorted(row.get("metadataSources", {})),
                }
            ),
            flush=True,
        )
    print(
        json.dumps(
            {
                "status": "verified-five-publication-backfill",
                "revision": after_sha,
                "previousRevision": BASE,
                "coversAdded": result["coversAdded"],
                "fieldsUpdated": result["changes"],
                "rightsSidecars": result["coverRightsStored"],
                "chapterOrPageWrites": 0,
                "unrelatedRecordsPreserved": 7,
                "originalPathsPreserved": True,
                "publicMediaArtifacts": 0,
            }
        ),
        flush=True,
    )


def main():
    try:
        root = Path(os.environ["RUNNER_TEMP"]) / "five-bulk-metadata"
        run(os.environ["HF_TOKEN"], root / "metadata.zip", root / "candidates")
        return 0
    except Exception as exc:
        print(f"PRIVATE_METADATA_BACKFILL_REFUSED: {type(exc).__name__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
