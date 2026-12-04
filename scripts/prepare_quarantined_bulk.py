"""Prepare independently verified one-title candidates from the preserved bulk source."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import zipfile
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from scripts.github_manga_ingest import _read_stage, execute
from scripts.quarantine_bulk_source import (
    ARTIFACT,
    EXPECTED,
    PREFIX,
    RUN,
    SHA,
    SIZE,
    inspect,
    sha256_file,
)
from scripts.stage_manga_for_github import MAX_FILES, ROOT, stage
from taiyou_manga.builder import build, load_json, verify_bundle, write_json
from taiyou_manga.domain import ControllerError
from taiyou_manga.hf_manage import normalized_title, snapshot
from taiyou_manga.hf_upload import DATASET
from taiyou_manga.images import DEFAULT_LIMITS, check_bytes
from taiyou_manga.sources import natural_key, read_archive

SOURCE_REVISION = "ac769b04dafc4a081713f0db9bb9be5df3b95831"
SOURCE_IDS = {
    "kimi-no-iru-machi": "2162",
    "love-hina": "4545",
    "lovely-complex": "6103",
    "mado-kara-madoka-chan": "21642",
    "nisekoi": "553",
}
CHAPTER = re.compile(r"(?i)\bch(?:apter)?[ ._-]*(\d{1,4}(?:\.\d+)?)\b")


class CandidateError(ControllerError):
    """Safe, fixed candidate validation failure reason."""


def require(condition, reason):
    if not condition:
        raise CandidateError(reason)


def label(filename: str, names: tuple[str, ...], maximum: int) -> str:
    """Use the structured leading chapter identifier, never numbers in a descriptive title."""
    stem = Path(filename).stem
    aliases = {normalized_title(name) for name in names}
    prefix_numbers = set()
    for match in re.finditer(r"(?<!\d)\d{1,4}(?:\.\d+)?(?=$|[\s_:\-\]])", stem):
        prefix = stem[: match.start()]
        prefix = re.sub(r"(?i)\bch(?:apter)?[ ._:\-\[]*$", "", prefix)
        if normalized_title(prefix) in aliases:
            prefix_numbers.add((Decimal(match.group()), match.end()))
    if len(prefix_numbers) == 1:
        number, stop = prefix_numbers.pop()
        suffix = stem[stop:].lstrip(" \t_-:–—]")
        # An explicit chapter label immediately following the source identifier
        # must agree; later chapter references in descriptive prose are not IDs.
        explicit = CHAPTER.match(suffix)
        if explicit:
            require(Decimal(explicit.group(1)) == number, "Conflicting leading chapter labels")
    else:
        require(not prefix_numbers, "Conflicting title-prefixed chapter labels")
        leading = CHAPTER.match(stem)
        if leading:
            number = Decimal(leading.group(1))
        else:
            numbers = {Decimal(n) for n in CHAPTER.findall(stem)}
            if not numbers:
                match = re.fullmatch(r"(\d{1,4}(?:\.\d+)?)", stem)
                if match:
                    numbers.add(Decimal(match.group(1)))
            require(len(numbers) == 1, "Ambiguous chapter number")
            number = numbers.pop()
    require(0 <= number < maximum + 1, "Chapter number outside authorised source range")
    return format(number.normalize(), "f")


def opaque(prefix: str, key: str) -> str:
    return prefix + "_" + hashlib.sha256(("taiyou-manga/v1/mangakatana/" + key).encode()).hexdigest()[:24]


def ticket_for(slug: str) -> str:
    return hashlib.sha256(f"bulk-stage-v1/{RUN}/{SHA}/{slug}".encode()).hexdigest()[:32]


def checked_archive(path: Path, reported_pages: int) -> tuple[tuple[str, ...], int]:
    """Validate every original page before reconciling duplicate chapters."""
    pages = read_archive(path)
    require(len(pages) == reported_pages, "CBZ decoded page count disagrees with source")
    keys = [natural_key(p.name) for p in pages]
    require(all(a != b for a, b in zip(keys, keys[1:], strict=False)), "Ambiguous page order")
    digests = tuple(check_bytes(p.data, p.name).checksum for p in pages)
    return digests, len(digests) - len(set(digests))


def prepare_one(
    source: Path, root: Path, slug: str, expected_row: dict, max_main: int, names: tuple[str, ...]
) -> dict:
    """Build a complete deterministic candidate; never pick between different duplicate chapters."""
    root.mkdir()
    title = names[0]
    series_dir = root / "source" / title
    series_dir.mkdir(parents=True)
    seen: dict[str, tuple[str, ...]] = {}
    duplicates = repeated_pages = decoded_pages = page_order_warnings = 0
    review_batches = 0
    with zipfile.ZipFile(source) as zf:
        bulk = json.loads(zf.read("manga-bulk-status.json"))
        row = next(t for t in bulk["titles"] if t["slug"] == slug)
        files = {x.filename: x for x in zf.infolist() if not x.is_dir()}
        for batch in row["batches"]:
            prefix = f"{slug}/chapters-{batch['selection']}/"
            report = json.loads(zf.read(prefix + "download-report.json"))
            review_batches += int(report.get("requiresManualEnglishReview") is not False)
            start, _, stop = batch["selection"].partition("-")
            first, last = int(start), int(stop or start)
            found = set()
            for record in report["archives"]:
                name = record["filename"]
                try:
                    number = label(name, names, max_main)
                except CandidateError as exc:
                    # Only bounded numeric diagnostics, never private filenames or page contents.
                    shape = re.sub(r"[^0-9.]+", "x", Path(name).stem)[:100]
                    raise CandidateError(f"{exc}; range={first}-{last}; numeric-shape={shape}") from None
                value = Decimal(number)
                if value == value.to_integral_value() and first <= value <= last:
                    found.add(int(value))
                member = next(n for n in files if n.startswith(prefix) and n.rsplit("/", 1)[-1] == name)
                info = files[member]
                require(info.file_size <= DEFAULT_LIMITS.max_archive_bytes, "Chapter archive too large")
                with tempfile.TemporaryDirectory(dir=root) as temp:
                    cbz = Path(temp) / "chapter.cbz"
                    digest = hashlib.sha256()
                    copied = 0
                    with zf.open(info) as inp, cbz.open("xb") as out:
                        while block := inp.read(1024 * 1024):
                            copied += len(block)
                            require(copied <= info.file_size, "Chapter archive grew")
                            digest.update(block)
                            out.write(block)
                    require(
                        copied == info.file_size and digest.hexdigest() == record["sha256"],
                        "Chapter archive checksum changed",
                    )
                    checks, repeats = checked_archive(cbz, record["pages"])
                    decoded_pages += len(checks)
                    if number in seen:
                        require(checks == seen[number], "Conflicting chapter releases")
                        duplicates += 1
                        continue
                    seen[number] = checks
                    repeated_pages += repeats
                    cbz.replace(series_dir / f"Chapter {number}.cbz")
            require(found == set(range(first, last + 1)), "Batch missing main chapter labels")
    require(decoded_pages == expected_row["reportedPages"], "Decoded page count mismatch")
    require(
        set(str(n) for n in range(1, max_main + 1)).issubset(seen),
        "Incomplete main chapter coverage",
    )
    require(len(seen) + duplicates == expected_row["sourceCBZs"], "Chapter reconciliation mismatch")
    registry = {f"series:{title}": opaque("mng", slug + "/series")}
    for n in sorted(seen, key=Decimal):
        registry[f"chapter:{title}/Chapter {n}.cbz"] = opaque("ch", slug + "/chapter/" + n)
    ids = root / "ids.json"
    write_json(ids, registry)
    rights = root / "rights.json"
    write_json(
        rights,
        {
            "schemaVersion": 1,
            "sourceType": "licensed",
            "title": title,
            "permissionEvidence": (
                "Owner attested authorisation to retain and privately import this source. "
                "The Retriever records owner-confirmed local rights. "
                "Licence documentation has not been independently verified; no redistribution authorised."
            ),
            "attribution": "Original creators and rights holders; preserved Retriever source record.",
            "recordedAt": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    )
    bundle = root / "bundle"
    inventory = build(
        root / "source", bundle, ids, direction="vertical", rights_path=rights, allow_duplicate_pages=True
    )
    catalogue = load_json(bundle / "catalogue.json")
    entry = catalogue[0]
    require(entry["id"] == registry[f"series:{title}"], "Stable manga identity mismatch")
    for chapter in entry["chapters"]:
        require(
            chapter["id"] == registry[f"chapter:{title}/{chapter['label']}.cbz"],
            "Stable chapter identity mismatch",
        )
    # Decimal chapter labels must use numeric order, not filename natural sort.
    entry["chapters"].sort(key=lambda ch: Decimal(ch["label"].removeprefix("Chapter ")))
    for i, chapter in enumerate(entry["chapters"]):
        chapter["sequence"] = i
    write_json(bundle / "catalogue.json", catalogue)
    verified = verify_bundle(bundle)
    require(
        verified["chapters"] == len(seen)
        and verified["pages"] == sum(map(len, seen.values()))
        and inventory["pages"] == verified["pages"],
        "Candidate totals differ from independently decoded media",
    )
    page_order_warnings = sum("page numbers" in warning for warning in verified.get("warnings", []))
    require(page_order_warnings == 0, "Source page numbering requires reconciliation")
    require(verified["pages"] + verified["chapters"] + 4 <= MAX_FILES, "Staging file limit exceeded")
    meta = root / "metadata" / "candidates.json"
    meta.parent.mkdir()
    write_json(
        meta,
        {
            "schemaVersion": 1,
            "mediaKind": "manga-metadata-candidates",
            "candidates": [
                {
                    "mangaId": entry["id"],
                    "title": title,
                    "source": {
                        "provider": "mangakatana",
                        "sourceId": SOURCE_IDS[slug],
                        "sourceUrl": f"https://mangakatana.com/manga/{slug}.{SOURCE_IDS[slug]}",
                        "retrievedAt": datetime.fromisoformat(report["retrievedAt"])
                        .astimezone(UTC)
                        .strftime("%Y-%m-%dT%H:%M:%SZ"),
                    },
                    "metadata": {"aliases": list(names[1:])},
                }
            ],
        },
    )
    return {
        "mainChapters": max_main,
        "chapters": verified["chapters"],
        "pages": verified["pages"],
        "decodedSourcePages": decoded_pages,
        "duplicateChapterArchives": duplicates,
        "repeatedPagesRetained": repeated_pages,
        "languageReviewBatches": review_batches,
        "languageIndependentlyVerified": False,
        "coverIncluded": False,
    }


def run(token: str) -> int:
    from huggingface_hub import hf_hub_download

    api, _, _, original_catalogue, old = snapshot(token)
    info = api.dataset_info(DATASET, revision=SOURCE_REVISION, token=token)
    require(info.private is True and info.sha == SOURCE_REVISION, "Preserved private revision missing")
    source = Path(
        hf_hub_download(
            DATASET, PREFIX + "/source.zip", repo_type="dataset", revision=SOURCE_REVISION, token=token
        )
    )
    receipt_path = Path(
        hf_hub_download(
            DATASET, PREFIX + "/receipt.json", repo_type="dataset", revision=SOURCE_REVISION, token=token
        )
    )
    receipt = load_json(receipt_path)
    require(
        receipt.get("artifactId") == ARTIFACT
        and receipt.get("sourceSha256") == SHA
        and source.stat().st_size == SIZE
        and sha256_file(source) == SHA,
        "Preserved source and receipt mismatch",
    )
    inventory = {row["slug"]: row for row in inspect(source)}
    existing = {normalized_title(n) for entry in old for n in [entry["title"], *entry.get("aliases", [])]}
    staged = []
    failed = 0
    for index, (slug, (maximum, names)) in enumerate(EXPECTED.items(), start=1):
        ticket = ticket_for(slug)
        try:
            if any(normalized_title(n) in existing for n in names):
                print(json.dumps({"index": index, "status": "possible-duplicate-skipped"}), flush=True)
                continue
            _, _, paths, unchanged, _ = snapshot(token)
            require(unchanged == original_catalogue, "Canonical catalogue changed during staging")
            prefix = f"{ROOT}/{ticket}"
            if f"{prefix}/manifest.json" in paths or f"{prefix}/package.zip" in paths:
                # Immutable tickets: validate existing stage again; never overwrite it.
                _, manifest, _ = _read_stage(token, ticket)
                summary = {"chapters": manifest["chapters"], "pages": manifest["pages"], "reused": True}
            else:
                with tempfile.TemporaryDirectory(prefix="bulk-candidate-") as tmp:
                    work = Path(tmp) / "work"
                    summary = prepare_one(source, work, slug, inventory[slug], maximum, names)
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        stage(work, token, ticket=ticket)
            staged.append((index, ticket))
            print(
                json.dumps({"index": index, "ticket": ticket, "status": "candidate-staged", **summary}),
                flush=True,
            )
        except Exception as exc:
            failed += 1
            failure = {"index": index, "status": "candidate-refused", "errorType": type(exc).__name__}
            if isinstance(exc, CandidateError):
                failure["reason"] = str(exc)
            print(json.dumps(failure), flush=True)
    # All staging writes precede previews so every preview uses the same live revision.
    _, revision, _, unchanged, _ = snapshot(token)
    require(unchanged == original_catalogue, "Canonical catalogue changed during staging")
    for index, ticket in staged:
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                result = execute(
                    token, {"ticket": ticket, "phase": "preview", "revision": "", "fingerprint": ""}
                )
            require(result["expectedRevision"] == revision, "Stale preview")
            print(json.dumps({"index": index, **result}), flush=True)
        except Exception as exc:
            failed += 1
            print(json.dumps({"index": index, "status": "preview-refused", "errorType": type(exc).__name__}))
    print(
        json.dumps(
            {
                "status": "candidate-previews-finished",
                "staged": len(staged),
                "failures": failed,
                "revision": revision,
                "canonicalCatalogueChanged": False,
                "independentLanguageReviewComplete": False,
            }
        ),
        flush=True,
    )
    return int(failed != 0)


def main() -> int:
    try:
        return run(os.environ["HF_TOKEN"])
    except Exception as exc:
        print(f"PRIVATE_BULK_PREPARATION_REFUSED: {type(exc).__name__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
