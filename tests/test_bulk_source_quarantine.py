"""Synthetic checks for the source quarantine boundary."""

import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.quarantine_bulk_source import inspect
from taiyou_manga.domain import ControllerError


class SourceQuarantineTests(unittest.TestCase):
    def test_rejects_unsafe_archive_path(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "source.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("../escape.cbz", b"fixture")
            with self.assertRaises(ControllerError):
                inspect(path)

    def test_rejects_missing_report(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "source.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("unrecognised.cbz", b"fixture")
            with self.assertRaises(ControllerError):
                inspect(path)

    def test_pinned_inventory_and_checksum(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "source.zip"
            payload = b"synthetic chapter bytes; raw quarantine does not decode images"
            report = {
                "schemaVersion": 1,
                "slug": "fixture",
                "selectedChapters": "1",
                "rightsCheckedByUserNotIndependentlyVerified": True,
                "requiresManualEnglishReview": True,
                "verifiedArchiveCount": 1,
                "verifiedPages": 2,
                "archives": [
                    {
                        "filename": "Chapter 1.cbz",
                        "bytes": len(payload),
                        "pages": 2,
                        "sha256": hashlib.sha256(payload).hexdigest(),
                    }
                ],
            }
            bulk = {
                "schemaVersion": 1,
                "mode": "full",
                "status": "verified-local-batches",
                "ownerConfirmedEnglishForFull": True,
                "titles": [
                    {
                        "slug": "fixture",
                        "title": "Fixture",
                        "status": "passed",
                        "expectedMainChapters": 1,
                        "batches": [{"selection": "1", "pages": 2}],
                        "verifiedPages": 2,
                    }
                ],
            }
            for valid in (True, False):
                with zipfile.ZipFile(path, "w") as archive:
                    archive.writestr("manga-bulk-status.json", json.dumps(bulk))
                    archive.writestr("fixture/chapters-1/download-report.json", json.dumps(report))
                    archive.writestr(
                        "fixture/chapters-1/Chapter 1.cbz", payload if valid else b"!" * len(payload)
                    )
                if valid:
                    result = inspect(path, {"fixture": (1, ("Fixture",))}, 2)
                    self.assertEqual(result[0]["sourceCBZs"], 1)
                    self.assertEqual(result[0]["reportedPages"], 2)
                    self.assertEqual(result[0]["languageReviewBatches"], 1)
                else:
                    with self.assertRaises(ControllerError):
                        inspect(path, {"fixture": (1, ("Fixture",))}, 2)
