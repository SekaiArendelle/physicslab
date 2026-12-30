"""Shared fixtures for isolated local experiment tests."""

import pathlib
import tempfile
import unittest
from unittest import mock

from physicslab import constant


class SaveDirectoryTestCase(unittest.TestCase):
    """Keep each test out of the real application save directory."""

    def setUp(self):
        super().setUp()
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(
            mock.patch.object(
                constant, "QUANTAM_PHYSICS_EXPERIMENT_DIR", pathlib.Path(directory)
            )
        )
