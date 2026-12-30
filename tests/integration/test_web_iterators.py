"""Live tests for community synchronous iterators."""

import unittest
from datetime import datetime, timezone

from physicslab import Category, web
from tests.integration._session import get_user


class TestWebIterators(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = get_user()

    def test_notifications_msg_iter(self):
        counter = 0
        start_timestamp = datetime(2026, 12, 29, tzinfo=timezone.utc).timestamp() * 1000
        end_timestamp = datetime(2026, 12, 30, tzinfo=timezone.utc).timestamp() * 1000
        for msg in web.NotificationsIter(self.user, max_retry=2, category_id=5):
            self.assertIsInstance(msg["Timestamp"], (int, float))
            if msg["Timestamp"] < start_timestamp:
                break
            if msg["Timestamp"] < end_timestamp:
                self.assertIsInstance(msg["ID"], str)
                counter += 1
        self.assertEqual(counter, 9)

    def test_banned_msg_iter(self):
        counter = 0
        # Use the most recent day with a confirmed ban record.
        start_time = datetime(2026, 12, 19, tzinfo=timezone.utc)
        end_time = datetime(2026, 12, 20, tzinfo=timezone.utc)
        for msg in web.BannedMsgIter(
            self.user,
            start_time=start_time.timestamp(),
            end_time=end_time.timestamp(),
            max_retry=4,
        ):
            self.assertGreaterEqual(msg["Timestamp"], start_time.timestamp() * 1000)
            self.assertLess(msg["Timestamp"], end_time.timestamp() * 1000)
            self.assertEqual(msg["TemplateID"], web.BannedMsgIter.banned_template["ID"])
            counter += 1
        self.assertEqual(counter, 1)

    def test_comments_iter(self):
        for _ in web.CommentsIter(
            self.user, content_id="677d5c6c826568de4e9896c5", category="Discussion"
        ):
            pass

    def test_relations_iter(self):
        for _ in web.RelationsIter(
            self.user,
            user_id="62d3fd092f3a2a60cc8ccc9e",
            display_type="Following",
            max_retry=4,
        ):
            pass

    def test_avatars_iter(self):
        for _ in web.AvatarsIter(
            self.user,
            target_id="5ce629e157035932b52f9315",
            category="User",
            size_category="small.round",
            max_retry=4,
        ):
            pass

    def test_experiments_iter(self):
        counter = 0
        start_timestamp = datetime(2026, 12, 27, tzinfo=timezone.utc).timestamp() * 1000
        end_timestamp = datetime(2026, 12, 28, tzinfo=timezone.utc).timestamp() * 1000
        for msg in web.ExperimentsIter(
            self.user, category=Category.Experiment, max_retry=3
        ):
            self.assertIsInstance(msg["CreationDate"], (int, float))
            if msg["CreationDate"] < start_timestamp:
                break
            if msg["CreationDate"] < end_timestamp:
                self.assertIsInstance(msg["ID"], str)
                counter += 1
        self.assertEqual(counter, 2)


if __name__ == "__main__":
    unittest.main()
