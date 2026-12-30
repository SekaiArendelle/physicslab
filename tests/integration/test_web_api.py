"""Live tests for community async APIs."""

import unittest

from physicslab import Category, GetUserMode, Tag, web
from tests.integration._session import get_user


class TestWebApi(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = get_user()

    @staticmethod
    async def test_get_start_page():
        await web.async_get_start_page()

    async def test_get_avatar(self):
        await web.async_get_avatar(
            target_id="5ce629e157035932b52f9315",
            index=1,
            category="users",
            size_category="small.round",
        )

    async def test_get_library(self):
        await self.user.async_get_library()

    async def test_query_experiments(self):
        await self.user.async_query_experiments(
            tags=[Tag.Featured], category=Category.Experiment
        )

    async def test_get_experiment(self):
        await self.user.async_get_experiment(
            content_id="6317fabebfd18200013c710c", category=Category.Experiment
        )

    async def test_get_comments(self):
        await self.user.async_get_comments(
            target_id="6317fabebfd18200013c710c", target_type="Experiment"
        )

    async def test_get_summary(self):
        await self.user.async_get_summary(
            content_id="6317fabebfd18200013c710c", category=Category.Experiment
        )

    async def test_get_derivatives(self):
        await self.user.async_get_derivatives(
            content_id="6317fabebfd18200013c710c", category=Category.Experiment
        )

    async def test_get_user(self):
        await self.user.async_get_user("5ce629e157035932b52f9315", GetUserMode.by_id)

    async def test_get_profile(self):
        await self.user.async_get_profile()


if __name__ == "__main__":
    unittest.main()
