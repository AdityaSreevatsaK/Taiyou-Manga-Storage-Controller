"""Synthetic regressions for the deliberately bounded owner-approved continuation."""

import unittest

from scripts.approved_bulk_continuation import ITEMS, check_head, check_plan, parse_command
from taiyou_manga.domain import ControllerError


class ApprovedBatchTests(unittest.TestCase):
    def test_owner_event_scope(self):
        head = "a" * 40
        event = {
            "issue": {"number": 36, "title": "Private manga import queue"},
            "comment": {"user": {"login": "AdityaSreevatsaK"}, "body": "/manga-approved-batch " + head},
        }
        self.assertEqual(
            parse_command(event, "issue_comment", "AdityaSreevatsaK", "refs/heads/master"), head
        )
        for actor, ref in (("other", "refs/heads/master"), ("AdityaSreevatsaK", "refs/heads/dev")):
            with self.assertRaises(ControllerError):
                parse_command(event, "issue_comment", actor, ref)
        event["comment"]["body"] += " extra-ticket"
        with self.assertRaises(ControllerError):
            parse_command(event, "issue_comment", "AdityaSreevatsaK", "refs/heads/master")

    def test_fixed_scope(self):
        self.assertEqual(len(ITEMS), 5)
        self.assertEqual(sum(row[3] for row in ITEMS), 16385)
        self.assertEqual(sum(row[2] for row in ITEMS), 771)

    def test_reject_changed_catalogue_revision_or_missing_files(self):
        old = [{"id": "fixture", "title": "Preserve"}]
        check_head("a", old, {"old"}, "a", old, {"old", "new"})
        for revision, entries, paths in (
            ("b", old, {"old"}),
            ("a", [{"id": "fixture", "title": "Changed"}], {"old"}),
            ("a", old, set()),
        ):
            with self.assertRaises(ControllerError):
                check_head("a", old, {"old"}, revision, entries, paths)

    def test_only_parent_and_catalogue_hash_may_change(self):
        plan = {"expectedRevision": "a", "catalogueSha256": "b", "new": 1, "status": "ready"}
        extra = {"candidateSha256": "original", "coverCount": 0}
        fresh = {**plan, "expectedRevision": "c", "catalogueSha256": "d"}
        check_plan(plan, extra, fresh, extra)
        with self.assertRaises(ControllerError):
            check_plan(plan, extra, {**fresh, "new": 0}, extra)
        with self.assertRaises(ControllerError):
            check_plan(plan, extra, fresh, {**extra, "candidateSha256": "changed"})
