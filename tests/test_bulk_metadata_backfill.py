"""Synthetic tests for the pinned metadata-only handover."""

import unittest

from scripts.backfill_bulk_metadata import cover_url, select_fields
from taiyou_manga.domain import ControllerError


class BulkMetadataTests(unittest.TestCase):
    def test_protected_fields(self):
        fields, skipped = select_fields(
            {"aliases": ["New"], "publicationStatus": "completed", "synopsis": "New"},
            {"aliases": ["Original"], "publicationStatus": "unknown", "synopsis": "Manual"},
        )
        self.assertEqual(fields, {"publicationStatus": "completed"})
        self.assertEqual(skipped, ["aliases", "synopsis"])

    def test_cover_reference_scope(self):
        source = "fixture"
        record = {
            "coverCandidate": {
                "sourceUrl": "https://uploads.mangadex.org/covers/fixture/cover.jpg",
                "assetDownloaded": False,
                "rightsClearedForRedistribution": False,
                "status": "reference-only",
            }
        }
        self.assertTrue(cover_url(record, source).endswith("/cover.jpg"))
        for url in (
            "https://other.example/covers/fixture/cover.jpg",
            "https://uploads.mangadex.org/covers/other/cover.jpg",
            "https://uploads.mangadex.org/covers/fixture/cover.jpg?token=x",
        ):
            record["coverCandidate"]["sourceUrl"] = url
            with self.assertRaises(ControllerError):
                cover_url(record, source)
