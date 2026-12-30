"""Regressions for finite API choices, async results, and external model IDs."""

import unittest
from unittest import mock

from physicslab import errors
from physicslab.celestial import experiment as celestial
from physicslab.circuit import experiment as circuit
from physicslab.electromagnetism import experiment as electromagnetism
from physicslab.enums import GetUserMode
from physicslab.web import api, webutils


class TestFiniteChoices(unittest.TestCase):
    def test_user_lookup_dispatches_each_mode(self):
        user = mock.create_autospec(api.User, instance=True)
        for mode, method in (
            (GetUserMode.by_id, user.get_user_by_id),
            (GetUserMode.by_name, user.get_user_by_name),
        ):
            with self.subTest(mode=mode):
                self.assertIs(
                    api.User.get_user(user, "target", mode), method.return_value
                )
                method.assert_called_once_with("target")

    def test_explicit_avatar_index_maps_each_category(self):
        user = mock.create_autospec(api.User, instance=True)
        for category, expected in (
            ("User", "users"),
            ("Experiment", "experiments"),
            ("Discussion", "experiments"),
        ):
            with (
                self.subTest(category=category),
                mock.patch.object(webutils, "get_avatar", return_value=b"image") as get,
            ):
                images = webutils.AvatarsIter(
                    user,
                    target_id="test-target",
                    category=category,
                    max_img_index=0,
                    max_workers=1,
                )
                self.assertEqual(list(images), [b"image"])
                get.assert_called_once_with("test-target", 0, expected, "full")
                user.get_user.assert_not_called()
                user.get_summary.assert_not_called()

    def test_automatic_avatar_index_discovers_each_category(self):
        user = mock.create_autospec(api.User, instance=True)
        user.get_user.return_value = {"Data": {"User": {"Avatar": 0}}}
        user.get_summary.return_value = {"Data": {"Image": 0}}
        for category, expected in (
            ("User", "users"),
            ("Experiment", "experiments"),
            ("Discussion", "experiments"),
        ):
            user.reset_mock()
            with (
                self.subTest(category=category),
                mock.patch.object(webutils, "get_avatar", return_value=b"image") as get,
            ):
                images = webutils.AvatarsIter(
                    user, target_id="test-target", category=category, max_workers=1
                )
                self.assertEqual(list(images), [b"image"])
                get.assert_called_once_with("test-target", 0, expected, "full")
                if category == "User":
                    user.get_user.assert_called_once_with(
                        "test-target", GetUserMode.by_id
                    )
                    user.get_summary.assert_not_called()
                else:
                    user.get_summary.assert_called_once_with(
                        "test-target", api.Category[category]
                    )
                    user.get_user.assert_not_called()

    def test_public_facades_export_existing_bindings_without_elements_collision(self):
        import physicslab
        import physicslab.circuit as circuit_facade
        import physicslab.electromagnetism as electromagnetism_facade

        for facade in (circuit_facade, electromagnetism_facade):
            self.assertNotIn("elements", facade.__all__)
            self.assertEqual(len(facade.__all__), len(set(facade.__all__)))
            for name in facade.__all__:
                with self.subTest(facade=facade.__name__, name=name):
                    self.assertTrue(hasattr(facade, name))
                    self.assertTrue(hasattr(physicslab, name))
        self.assertIs(physicslab.Resistor, circuit_facade.Resistor)
        self.assertIs(physicslab.PositiveCharge, electromagnetism_facade.PositiveCharge)

    def test_unknown_saved_models_are_invalid_data_not_unreachable(self):
        saved = {
            "Model": "Unknown future model",
            "ModelID": "Unknown future model",
            "Identifier": "test-identifier",
            "Position": "0,0,0",
            "Rotation": "0,0,0",
            "Velocity": "0,0,0",
            "Acceleration": "0,0,0",
            "IsLocked": False,
            "Properties": {},
        }
        for module in (celestial, circuit, electromagnetism):
            with (
                self.subTest(module=module.__name__),
                self.assertRaises(errors.InvalidSavError),
            ):
                module._dict_to_element(saved)


class TestAsyncContracts(unittest.IsolatedAsyncioTestCase):
    async def test_wrapper_forwards_arguments_and_returns_actual_value(self):
        def add(left: int, *, right: int) -> int:
            return left + right

        self.assertEqual(await api._async_wrapper(add, 2, right=3), 5)

    async def test_async_avatar_returns_bytes(self):
        with mock.patch.object(api, "get_avatar", return_value=b"image") as get:
            self.assertEqual(
                await api.async_get_avatar("test-target", 0, "users", "full"),
                b"image",
            )
            get.assert_called_once_with("test-target", 0, "users", "full")
