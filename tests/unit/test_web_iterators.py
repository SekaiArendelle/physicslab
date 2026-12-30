"""Regression tests for supported API pagination and iterator termination."""

import unittest
from unittest import mock

from physicslab import Category, web
from physicslab.web import webutils


class TestWebIteratorPagination(unittest.TestCase):
    def rows(self, amount):
        return [{"ID": str(index)} for index in range(amount)]

    def page(self, rows, skip, take):
        # The backend rejects the old negative Take pagination workaround.
        self.assertEqual(take, 20)
        self.assertGreaterEqual(skip, 0)
        return rows[skip : skip + take]

    def notifications_user(self, rows):
        user = mock.Mock(spec=web.User)

        def get_messages(category_id, skip, take, no_templates):
            self.assertEqual(category_id, 5)
            self.assertTrue(no_templates)
            return {"Data": {"Messages": self.page(rows, skip, take)}}

        user.get_messages.side_effect = get_messages
        return user

    def test_notifications_full_partial_and_empty_pages(self):
        for amount in (0, 1, 20, 21, 40, 41):
            with self.subTest(amount=amount):
                rows = self.rows(amount)
                user = self.notifications_user(rows)
                actual = list(web.NotificationsIter(user, category_id=5, max_workers=1))
                self.assertEqual(actual, rows)
                self.assertEqual(
                    [call.kwargs["skip"] for call in user.get_messages.call_args_list],
                    list(range(0, amount + 1, 20)),
                )

    def test_notifications_respects_start_offset(self):
        rows = self.rows(45)
        user = self.notifications_user(rows)
        self.assertEqual(
            list(web.NotificationsIter(user, 5, start_skip=5, max_workers=1)),
            rows[5:],
        )
        self.assertEqual(
            [call.kwargs["skip"] for call in user.get_messages.call_args_list],
            [5, 25, 45],
        )

    def test_notifications_bounds_prefetch_and_cancels_when_closed(self):
        user = mock.Mock(spec=web.User)
        with mock.patch.object(webutils, "ThreadPool") as pool:
            executor = pool.return_value.__enter__.return_value
            executor.submit.return_value.result.return_value = {
                "Data": {"Messages": self.rows(20)}
            }
            iterator = iter(web.NotificationsIter(user, 5, max_workers=3))
            self.assertEqual(next(iterator), {"ID": "0"})
            self.assertEqual(executor.submit.call_count, 3)
            iterator.close()
            executor.cancel_all_pending_tasks.assert_called_once_with()

    def test_notifications_cancels_when_request_fails(self):
        user = mock.Mock(spec=web.User)
        with mock.patch.object(webutils, "ThreadPool") as pool:
            executor = pool.return_value.__enter__.return_value
            executor.submit.return_value.result.side_effect = RuntimeError(
                "page failed"
            )
            with self.assertRaisesRegex(RuntimeError, "page failed"):
                list(web.NotificationsIter(user, 5, max_workers=2))
            executor.cancel_all_pending_tasks.assert_called_once_with()

    def test_experiments_full_partial_and_empty_pages(self):
        for amount in (0, 1, 20, 21, 40, 41):
            with self.subTest(amount=amount):
                rows = self.rows(amount)
                user = mock.Mock(spec=web.User)

                def query_experiments(_rows=rows, **kwargs):
                    page = self.page(_rows, kwargs["skip"], kwargs["take"])
                    return {"Data": {"$values": page}}

                user.query_experiments.side_effect = query_experiments
                self.assertEqual(
                    list(web.ExperimentsIter(user, Category.Experiment)), rows
                )
                calls = user.query_experiments.call_args_list
                self.assertEqual(
                    [call.kwargs["skip"] for call in calls],
                    list(range(0, amount + 1, 20)),
                )
                for index, call in enumerate(calls):
                    self.assertEqual(call.kwargs["category"], Category.Experiment)
                    expected_cursor = None if index == 0 else rows[index * 20 - 1]["ID"]
                    self.assertEqual(call.kwargs["from_skip"], expected_cursor)

    def test_experiments_respects_initial_cursor_and_offset(self):
        user = mock.Mock(spec=web.User)
        user.query_experiments.return_value = {"Data": {"$values": []}}
        self.assertEqual(
            list(
                web.ExperimentsIter(
                    user, Category.Discussion, start_skip=40, from_skip="cursor"
                )
            ),
            [],
        )
        kwargs = user.query_experiments.call_args.kwargs
        self.assertEqual(kwargs["skip"], 40)
        self.assertEqual(kwargs["from_skip"], "cursor")
        self.assertEqual(kwargs["take"], 20)

    def test_relations_uses_supported_take_without_missing_rows(self):
        for amount in (0, 1, 20, 21, 40, 41):
            for display_type in ("Follower", "Following"):
                with self.subTest(amount=amount, display_type=display_type):
                    rows = self.rows(amount)
                    user = mock.Mock(spec=web.User)
                    user.get_user.return_value = {
                        "Data": {
                            "Statistic": {
                                "FollowerCount": amount,
                                "FollowingCount": amount,
                            }
                        }
                    }

                    def get_relations(
                        user_id, display_type, skip, take, query, _rows=rows
                    ):
                        self.assertEqual(user_id, "user-id")
                        self.assertEqual(query, "filter")
                        return {"Data": {"$values": self.page(_rows, skip, take)}}

                    user.get_relations.side_effect = get_relations
                    self.assertEqual(
                        list(
                            web.RelationsIter(
                                user,
                                "user-id",
                                display_type=display_type,
                                query="filter",
                                max_workers=1,
                            )
                        ),
                        rows,
                    )
                    for call in user.get_relations.call_args_list:
                        self.assertEqual(call.kwargs["display_type"], display_type)

    def test_ban_records_paginate_and_filter_time_range(self):
        rows = [
            {
                "ID": str(index),
                "Timestamp": (140 - index) * 1000,
                "TemplateID": (
                    web.BannedMsgIter.banned_template["ID"]
                    if index % 3 == 0
                    else "another-template"
                ),
                "Users": ["target-user"],
            }
            for index in range(45)
        ]
        user = self.notifications_user(rows)
        expected = [
            row
            for row in rows
            if 100_000 <= row["Timestamp"] < 125_000
            and row["TemplateID"] == web.BannedMsgIter.banned_template["ID"]
        ]
        actual = list(
            web.BannedMsgIter(
                user,
                start_time=100,
                end_time=125,
                user_id="target-user",
                max_workers=1,
            )
        )
        self.assertEqual(actual, expected)
        self.assertGreater(user.get_messages.call_count, 1)


if __name__ == "__main__":
    unittest.main()
