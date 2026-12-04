"""Synthetic tests of the preserved bulk chapter validation boundary."""

import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image

from scripts.prepare_quarantined_bulk import checked_archive, label, opaque, ticket_for
from taiyou_manga.domain import ControllerError


class BulkCandidateTests(unittest.TestCase):
    def test_explicit_and_title_prefixed_labels(self):
        self.assertEqual(label("Fixture 01 - Chapter 1.cbz", ("Fixture",), 20), "1")
        self.assertEqual(label("Fixture 1.50 - Extra.cbz", ("Fixture",), 20), "1.5")
        self.assertEqual(label("Chapter 20.5.cbz", ("Fixture",), 20), "20.5")
        self.assertEqual(label("Fix★ture 3 - Chapter 3: Chapter 2 recap.cbz", ("Fixture",), 20), "3")
        self.assertEqual(label("Fixture Chapter 4 - A reference to Chapter 2.cbz", ("Fixture",), 20), "4")
        self.assertEqual(label("Fixture [5] - Extra.cbz", ("Fixture",), 20), "5")
        for bad in ("Fixture 1 - Chapter 2.cbz", "Chapter 21.cbz", "Unknown.cbz"):
            with self.subTest(bad=bad), self.assertRaises(ControllerError):
                label(bad, ("Fixture",), 20)

    def test_stable_namespaced_ids(self):
        self.assertEqual(ticket_for("fixture"), ticket_for("fixture"))
        self.assertNotEqual(ticket_for("fixture"), ticket_for("other"))
        self.assertNotEqual(opaque("ch", "fixture/chapter/1"), opaque("ch", "fixture/chapter/2"))

    def test_archive_decodes_original_bytes_and_repeated_pages(self):
        buffer = io.BytesIO()
        Image.new("RGB", (40, 50), "white").save(buffer, "PNG")
        data = buffer.getvalue()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "chapter.cbz"
            with zipfile.ZipFile(path, "w") as zf:
                zf.writestr("001.png", data)
                zf.writestr("002.png", data)
            checks, repeats = checked_archive(path, 2)
            self.assertEqual(len(checks), 2)
            self.assertEqual(checks[0], checks[1])
            self.assertEqual(repeats, 1)
            with self.assertRaises(ControllerError):
                checked_archive(path, 1)
            with zipfile.ZipFile(path, "w") as zf:
                zf.writestr("001.png", b"broken")
            with self.assertRaises(ControllerError):
                checked_archive(path, 1)
