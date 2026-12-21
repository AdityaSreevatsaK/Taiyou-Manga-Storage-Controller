"""Offline regressions for GitHub-agent private manga staging and ingestion."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from scripts.github_manga_ingest import (
    _preflight,
    _read_stage,
    execute,
    extract_private_package,
    parse_event,
    sha256_file,
    verify_new_originals,
)
from scripts.stage_manga_for_github import source_paths, write_package
from taiyou_manga.builder import build, load_json, verify_bundle
from taiyou_manga.domain import ControllerError
from taiyou_manga.hf_layout import canonical_library
from taiyou_manga.metadata import load_candidates

OWNER = "AdityaSreevatsaK"
ISSUE = "Private manga import queue"
ISSUE_NUMBER = 36
TICKET = "a" * 32
REVISION = "b" * 40
FINGERPRINT = "c" * 64


class PrivateGitHubImportTests(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name)
        self.source = self.root / "source"
        self.source.mkdir()
        for page in range(3):
            Image.new("RGB", (40, 70), (30 + page * 60, 50, 70)).save(
                self.source / f"1_{page}.jpg", format="JPEG"
            )
        self.rights = self.root / "rights.json"
        self.rights.write_text(
            json.dumps(
                {
                    "schemaVersion": 1,
                    "sourceType": "original",
                    "title": "Synthetic Test Manga",
                    "permissionEvidence": "All synthetic page images were created by this automated test",
                    "attribution": "Synthetic fixture",
                    "recordedAt": "2026-11-20T00:00:00Z",
                }
            ),
            encoding="utf-8",
        )
        self.bundle = self.root / "bundle"
        build(
            self.source,
            self.bundle,
            self.root / "ids.json",
            "Synthetic Test Manga",
            "vertical",
            self.rights,
            allow_duplicate_pages=False,
            flat_numbered=True,
            manga_key="synthetic-remote-fixture",
        )
        self.entry = load_json(self.bundle / "catalogue.json")[0]
        self.meta = self.root / "meta"
        (self.meta / "covers").mkdir(parents=True)
        Image.new("RGB", (50, 80), (10, 120, 50)).save(self.meta / "covers" / "synthetic.jpg", format="JPEG")
        candidates = {
            "schemaVersion": 1,
            "mediaKind": "manga-metadata-candidates",
            "candidates": [
                {
                    "mangaId": self.entry["id"],
                    "title": self.entry["title"],
                    "source": {
                        "provider": "synthetic",
                        "sourceId": "synthetic-test",
                        "sourceUrl": "https://example.org/synthetic-test",
                        "retrievedAt": "2026-11-20T00:00:00Z",
                    },
                    "metadata": {
                        "creators": ["Fixture artist"],
                        "tags": ["Synthetic"],
                        "synopsis": "A synthetic test.",
                        "publicationStatus": "completed",
                        "cover": {
                            "file": "covers/synthetic.jpg",
                            "rightsEvidence": "Image was created by this test",
                            "attribution": "Synthetic test fixtures",
                        },
                    },
                }
            ],
        }
        self.candidates = self.meta / "candidates.json"
        self.candidates.write_text(json.dumps(candidates), encoding="utf-8")

    @staticmethod
    def event(body: str) -> dict[str, object]:
        return {
            "issue": {"title": ISSUE, "number": ISSUE_NUMBER},
            "comment": {"body": body, "user": {"login": OWNER}},
        }

    def synthetic_stage(self) -> tuple[Path, dict[str, object]]:
        """Build a complete owner-free stage receipt without any remote write."""
        package = self.root / "synthetic-stage.zip"
        write_package(package, source_paths(self.bundle, self.candidates))
        return package, {
            "schemaVersion": 1,
            "kind": "private-manga-github-stage",
            "ticket": TICKET,
            "mangaId": self.entry["id"],
            "chapters": 1,
            "pages": 3,
            "metadataSha256": sha256_file(self.candidates),
            "packageBytes": package.stat().st_size,
            "packageSha256": sha256_file(package),
        }

    def test_private_stage_read_checks_visibility_revision_and_original_bytes(self) -> None:
        package, receipt = self.synthetic_stage()
        manifest_file = self.root / "receipt.json"
        manifest_file.write_text(json.dumps(receipt), encoding="utf-8")
        downloaded: list[dict[str, object]] = []

        def download(**kwargs: object) -> str:
            downloaded.append(kwargs)
            self.assertEqual(kwargs["revision"], REVISION)
            self.assertEqual(kwargs["repo_type"], "dataset")
            return str(manifest_file if str(kwargs["filename"]).endswith("manifest.json") else package)

        fake_hub = types.ModuleType("huggingface_hub")
        fake_hub.hf_hub_download = download
        info = types.SimpleNamespace(private=True, sha=REVISION)
        api = types.SimpleNamespace(dataset_info=lambda *_args, **_kwargs: info)
        with (
            patch.dict(sys.modules, {"huggingface_hub": fake_hub}),
            patch("scripts.github_manga_ingest._api", return_value=api),
        ):
            original, loaded, revision = _read_stage("synthetic-token", TICKET)
            self.assertEqual(original, package)
            self.assertEqual(loaded, receipt)
            self.assertEqual(revision, REVISION)
            self.assertEqual(len(downloaded), 2)

            info.private = False
            downloaded.clear()
            with self.assertRaisesRegex(ControllerError, "not private"):
                _read_stage("synthetic-token", TICKET)
            self.assertEqual(downloaded, [])

            info.private = True
            with package.open("ab") as stream:
                stream.write(b"synthetic-tamper")
            with self.assertRaisesRegex(ControllerError, "bytes do not match"):
                _read_stage("synthetic-token", TICKET)

    def test_synthetic_full_preview_is_read_only_and_returns_only_safe_fields(self) -> None:
        package, receipt = self.synthetic_stage()
        snapshot = (
            object(),
            REVISION,
            {"data/library.json"},
            json.dumps(canonical_library([])).encode("utf-8"),
            [],
        )
        values = {"ticket": TICKET, "phase": "preview", "revision": "", "fingerprint": ""}
        with (
            patch("scripts.github_manga_ingest._read_stage", return_value=(package, receipt, REVISION)),
            patch("scripts.github_manga_ingest.snapshot", return_value=snapshot),
            patch("scripts.github_manga_ingest.upload") as upload,
            patch("scripts.github_manga_ingest.apply_metadata") as metadata_write,
            patch("scripts.github_manga_ingest.preview_metadata") as metadata_preview,
        ):
            preview = execute("synthetic-token", values)
            self.assertEqual(preview["status"], "preview-ready")
            self.assertEqual(preview["expectedRevision"], REVISION)
            self.assertEqual(preview["newManga"], 1)
            self.assertEqual((preview["chapters"], preview["pages"]), (1, 3))
            self.assertEqual(preview["metadataFieldsToAdd"], 5)
            self.assertTrue(preview["sourceRightsRecordValidated"])
            self.assertEqual(preview["publicArtifacts"], 0)
            self.assertRegex(preview["approvalFingerprint"], r"^[0-9a-f]{64}$")
            self.assertNotIn(self.entry["title"], json.dumps(preview))
            upload.assert_not_called()
            metadata_write.assert_not_called()
            metadata_preview.assert_not_called()

    def test_stale_preview_approval_refuses_upload_before_any_remote_write(self) -> None:
        package, receipt = self.synthetic_stage()
        snapshot = (
            object(),
            REVISION,
            {"data/library.json"},
            json.dumps(canonical_library([])).encode("utf-8"),
            [],
        )
        values = {
            "ticket": TICKET,
            "phase": "apply",
            "revision": REVISION,
            "fingerprint": FINGERPRINT,
        }
        with (
            patch.dict(os.environ, {"MANGA_APPLY_ENABLED": "true"}),
            patch("scripts.github_manga_ingest._read_stage", return_value=(package, receipt, REVISION)),
            patch("scripts.github_manga_ingest.snapshot", return_value=snapshot),
            patch("scripts.github_manga_ingest.upload") as upload,
            patch("scripts.github_manga_ingest.apply_metadata") as metadata_write,
        ):
            with self.assertRaisesRegex(ControllerError, "fingerprint"):
                execute("synthetic-token", values)
            upload.assert_not_called()
            metadata_write.assert_not_called()

    def test_protected_workflow_keeps_preview_and_apply_fenced(self) -> None:
        workflows = Path(__file__).resolve().parents[1] / ".github" / "workflows"
        workflow = (workflows / "private-agent-manga-ingest.yml").read_text(encoding="utf-8")
        for required in (
            "environment: hf-manga-upload",
            "github.actor == 'AdityaSreevatsaK'",
            "github.ref == 'refs/heads/master'",
            "github.event.issue.number == 36",
            "github.event.comment.user.login == 'AdityaSreevatsaK'",
            "cancel-in-progress: false",
            "MANGA_APPLY_ENABLED: ${{ vars.MANGA_APPLY_ENABLED }}",
        ):
            with self.subTest(required=required):
                self.assertIn(required, workflow)
        self.assertNotIn("\nconcurrency:", workflow)
        self.assertIn("\n    concurrency:\n      group: manga-canonical-hf-commits", workflow)
        self.assertNotIn("actions/upload-artifact", workflow)
        self.assertNotIn("contents: write", workflow)

    def test_only_owner_exact_issue_command_can_trigger_private_ingest(self) -> None:
        preview = parse_event(
            self.event(f"/manga-import {TICKET} preview"),
            "issue_comment",
            OWNER,
            "refs/heads/master",
        )
        self.assertEqual(preview["ticket"], TICKET)
        self.assertEqual(preview["phase"], "preview")
        apply = parse_event(
            self.event(f"/manga-import {TICKET} apply {REVISION} {FINGERPRINT}"),
            "issue_comment",
            OWNER,
            "refs/heads/master",
        )
        self.assertEqual(apply["fingerprint"], FINGERPRINT)

        with self.assertRaises(ControllerError):
            parse_event(
                self.event(f"/manga-import {TICKET} preview"),
                "issue_comment",
                "outsider",
                "refs/heads/master",
            )
        with self.assertRaises(ControllerError):
            parse_event(
                self.event(f"/manga-import {TICKET} apply"),
                "issue_comment",
                OWNER,
                "refs/heads/master",
            )
        with self.assertRaises(ControllerError):
            parse_event(
                self.event(f"/manga-import {TICKET} preview"), "issue_comment", OWNER, "refs/heads/feature"
            )
        wrong_number = self.event(f"/manga-import {TICKET} preview")
        wrong_number["issue"]["number"] = ISSUE_NUMBER + 1
        with self.assertRaises(ControllerError):
            parse_event(wrong_number, "issue_comment", OWNER, "refs/heads/master")
        wrong_issue = self.event(f"/manga-import {TICKET} preview")
        wrong_issue["issue"] = {"title": "Some other issue"}
        with self.assertRaises(ControllerError):
            parse_event(wrong_issue, "issue_comment", OWNER, "refs/heads/master")
        wrong_user = self.event(f"/manga-import {TICKET} preview")
        wrong_user["comment"] = {"body": f"/manga-import {TICKET} preview", "user": {"login": "outsider"}}
        with self.assertRaises(ControllerError):
            parse_event(wrong_user, "issue_comment", OWNER, "refs/heads/master")
        with self.assertRaises(ControllerError):
            parse_event(
                {"inputs": {"ticket": TICKET, "phase": "apply"}},
                "workflow_dispatch",
                OWNER,
                "refs/heads/master",
            )

    def test_verified_private_package_extracts_with_no_schema_change(self) -> None:
        include = source_paths(self.bundle, self.candidates)
        self.assertTrue(any(name.endswith("/rights.json") for _, name in include))
        self.assertTrue(any(name == "metadata/covers/synthetic.jpg" for _, name in include))
        package = self.root / "package.zip"
        write_package(package, include)
        self.assertTrue(sha256_file(package))
        bundle, candidates = extract_private_package(package, self.root / "extracted")
        self.assertEqual(verify_bundle(bundle)["pages"], 3)
        records, _ = load_candidates(candidates)
        self.assertEqual(records[0]["mangaId"], self.entry["id"])
        self.assertEqual(records[0]["metadata"]["cover"]["file"], "covers/synthetic.jpg")

    def test_preview_pin_changes_when_staged_media_or_dataset_changes(self) -> None:
        include = source_paths(self.bundle, self.candidates)
        package = self.root / "package.zip"
        write_package(package, include)
        bundle, candidates = extract_private_package(package, self.root / "extracted")
        receipt = {
            "mangaId": self.entry["id"],
            "chapters": 1,
            "pages": 3,
            "metadataSha256": sha256_file(candidates),
            "packageSha256": sha256_file(package),
        }
        raw_catalogue = json.dumps(canonical_library([])).encode("utf-8")
        plan, fingerprint, extra = _preflight(
            bundle, candidates, receipt, REVISION, {"data/library.json"}, raw_catalogue, []
        )
        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["new"], 1)
        self.assertEqual(extra["coverCount"], 1)
        self.assertEqual(extra["metadataChanges"], 5)
        self.assertEqual(
            extra["metadataFieldNames"],
            ["cover", "creators", "publicationStatus", "synopsis", "tags"],
        )
        _, different_revision, _ = _preflight(
            bundle, candidates, receipt, "d" * 40, {"data/library.json"}, raw_catalogue, []
        )
        self.assertNotEqual(fingerprint, different_revision)
        receipt["packageSha256"] = "0" * 64
        _, different_package, _ = _preflight(
            bundle, candidates, receipt, REVISION, {"data/library.json"}, raw_catalogue, []
        )
        self.assertNotEqual(fingerprint, different_package)

    def test_public_source_archive_path_traversal_is_rejected(self) -> None:
        package = self.root / "evil.zip"
        with zipfile.ZipFile(package, "w") as archive:
            archive.writestr("bundle/../anything.txt", b"bad")
        with self.assertRaisesRegex(ControllerError, "Unsafe private manga staging ZIP path"):
            extract_private_package(package, self.root / "extracted")

    def test_noncanonical_zip_components_and_control_characters_are_rejected(self) -> None:
        for name in ("bundle/./page.jpg", "bundle//page.jpg", "bundle/control\x01.jpg"):
            with self.subTest(name=repr(name)):
                package = self.root / "unsafe.zip"
                with zipfile.ZipFile(package, "w") as archive:
                    archive.writestr(name, b"unsafe")
                with self.assertRaisesRegex(ControllerError, "Unsafe private manga staging ZIP path"):
                    extract_private_package(package, self.root / "extracted")

    def test_only_new_title_pages_need_deep_remote_checksum_verification(self) -> None:
        entry = self.entry
        sid = entry["id"]
        files = {
            f"data/manga/{sid}/ch_aaaaaaaaaaaa/pg_aaaaaaaaaaaa.jpg",
            "data/manga/mng_other123456/ch_bbbbbbbbbbbb/pg_bbbbbbbbbbbb.jpg",
        }
        expected = sum(chapter["pageCount"] for chapter in entry["chapters"])
        report = {
            "complete": True,
            "verifiedPages": expected,
            "verifiedImageBytes": expected * 10,
        }
        with patch("scripts.github_manga_ingest.verified_integrity", return_value=report) as check:
            verified = verify_new_originals(
                object(), "private-token", REVISION, files, entry, newly_published=True
            )
            self.assertEqual(verified, expected)
            args, kwargs = check.call_args
            self.assertTrue(kwargs["deep"])
            self.assertEqual(args[4], [entry])
            self.assertNotIn(
                "data/manga/mng_other123456/ch_bbbbbbbbbbbb/pg_bbbbbbbbbbbb.jpg",
                args[3],
            )
            self.assertEqual(
                verify_new_originals(
                    object(), "private-token", REVISION, files, entry, newly_published=False
                ),
                0,
            )
            self.assertEqual(check.call_count, 1)
        with patch(
            "scripts.github_manga_ingest.verified_integrity",
            return_value={"complete": False, "verifiedPages": expected, "verifiedImageBytes": expected * 10},
        ):
            with self.assertRaisesRegex(ControllerError, "deep remote verification"):
                verify_new_originals(object(), "private-token", REVISION, files, entry, newly_published=True)

    def test_apply_is_fail_closed_without_loading_private_staging(self) -> None:
        values = {
            "ticket": TICKET,
            "phase": "apply",
            "revision": REVISION,
            "fingerprint": FINGERPRINT,
        }
        for enabled in ("", "false", "TRUE"):
            with self.subTest(enabled=enabled):
                with patch.dict(os.environ, {"MANGA_APPLY_ENABLED": enabled}):
                    with patch("scripts.github_manga_ingest._read_stage") as private_read:
                        with self.assertRaisesRegex(ControllerError, "disabled"):
                            execute("synthetic-token", values)
                        private_read.assert_not_called()

    def test_apply_rechecks_remote_media_before_metadata(self) -> None:
        values = {
            "ticket": TICKET,
            "phase": "apply",
            "revision": REVISION,
            "fingerprint": FINGERPRINT,
        }
        source = self.root / "package.zip"
        source.write_bytes(b"synthetic")
        entries = [self.entry]
        files = {"data/library.json"}
        initial = (object(), REVISION, files, b"{}", [])
        published = (object(), "d" * 40, files, b"{}", entries)
        after_metadata = (object(), "e" * 40, files, b"{}", entries)
        order: list[str] = []

        def remote_check(*args: object, **kwargs: object) -> int:
            order.append("deep-remote")
            self.assertTrue(kwargs["newly_published"])
            self.assertEqual(args[4], self.entry)
            return 3

        def metadata_preview(*args: object, **kwargs: object) -> dict[str, str]:
            order.append("metadata-preview")
            return {"status": "no-op"}

        with (
            patch.dict(os.environ, {"MANGA_APPLY_ENABLED": "true"}),
            patch(
                "scripts.github_manga_ingest._read_stage",
                return_value=(
                    source,
                    {"mangaId": self.entry["id"], "chapters": 1, "pages": 3},
                    REVISION,
                ),
            ),
            patch(
                "scripts.github_manga_ingest.extract_private_package",
                return_value=(self.bundle, self.candidates),
            ),
            patch(
                "scripts.github_manga_ingest._preflight",
                return_value=(
                    {"status": "ready", "new": 1, "unchanged": 0},
                    FINGERPRINT,
                    {"metadataChanges": 0, "metadataFieldNames": [], "coverCount": 0},
                ),
            ),
            patch("scripts.github_manga_ingest.snapshot", side_effect=[initial, published, after_metadata]),
            patch("scripts.github_manga_ingest.upload", return_value={"uploaded": 1}),
            patch("scripts.github_manga_ingest._api", return_value=object()),
            patch("scripts.github_manga_ingest.verify_new_originals", side_effect=remote_check),
            patch("scripts.github_manga_ingest.preview_metadata", side_effect=metadata_preview),
            patch("scripts.github_manga_ingest.quick_integrity", return_value={"complete": True}),
        ):
            actual = execute("synthetic-token", values)
        self.assertEqual(actual["status"], "private-canonical-upload-verified")
        self.assertEqual(actual["deepVerifiedNewPages"], 3)
        self.assertEqual(order, ["deep-remote", "metadata-preview"])

    def test_zip_member_symlinks_are_rejected(self) -> None:
        package = self.root / "symlinks.zip"
        with zipfile.ZipFile(package, "w") as archive:
            member = zipfile.ZipInfo("bundle/unsafe.jpg")
            member.create_system = 3
            member.external_attr = 0o120777 << 16
            archive.writestr(member, b"spoof")
        with self.assertRaisesRegex(ControllerError, "symlink"):
            extract_private_package(package, self.root / "extracted")

    def test_tampered_immutable_manga_identity_is_rejected(self) -> None:
        include = source_paths(self.bundle, self.candidates)
        package = self.root / "package.zip"
        write_package(package, include)
        bundle, candidates = extract_private_package(package, self.root / "extracted")
        receipt = {
            "mangaId": "mng_ffffffffffffffff",
            "chapters": 1,
            "pages": 3,
            "metadataSha256": sha256_file(candidates),
            "packageSha256": sha256_file(package),
        }
        with self.assertRaisesRegex(ControllerError, "identity"):
            _preflight(
                bundle,
                candidates,
                receipt,
                REVISION,
                {"data/library.json"},
                json.dumps(canonical_library([])).encode(),
                [],
            )


if __name__ == "__main__":
    unittest.main()
