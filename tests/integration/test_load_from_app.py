"""Live tests for downloading experiments from the community."""

import os
import pathlib
import unittest

from physicslab import (
    Category,
    load_celestial_experiment_from_app,
    load_circuit_experiment_from_app,
    load_electromagnetism_experiment_from_app,
)
from tests.integration._session import get_user


class TestLoadFromApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = get_user()

    def test_load_circuit_experiment_from_app(self):
        with load_circuit_experiment_from_app(
            "6774ffb4c45f930f41ccedf8", Category.Discussion, user=self.user
        ) as expe:
            self.assertEqual(expe.get_elements_count(), 91)
            expe.save_to(pathlib.Path(os.devnull))

    def test_load_celestial_experiment_from_app(self):
        with load_celestial_experiment_from_app(
            "677500138c54132a83289f9c", Category.Discussion, user=self.user
        ) as expe:
            self.assertTrue(expe.get_elements_count() == 27)
            expe.save_to(pathlib.Path(os.devnull))

    def test_load_electromagnetism_experiment_from_app(self):
        with load_electromagnetism_experiment_from_app(
            "67750037c45f930f41ccee02", Category.Discussion, self.user
        ) as expe:
            self.assertEqual(expe.get_elements_count(), 7)


if __name__ == "__main__":
    unittest.main()
