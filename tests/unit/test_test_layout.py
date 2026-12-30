"""Regressions for side-effect-free collection and shared test fixtures."""

import pathlib
import subprocess
import sys
import unittest
from functools import cache
from unittest import mock

from physicslab import constant
from tests import support
from tests.integration import _session


class TestCollection(unittest.TestCase):
    def test_discovery_does_not_log_in_or_change_search_path(self):
        code = """
import os
import sys
import unittest
from unittest import mock

with (
    mock.patch('urllib.request.urlopen', side_effect=AssertionError('network')),
    mock.patch('urllib3.PoolManager.request', side_effect=AssertionError('network')),
    mock.patch('socket.socket.connect', side_effect=AssertionError('network')),
    mock.patch('physicslab.web.anonymous_login', side_effect=AssertionError('login')),
):
    original_path = sys.path.copy()
    # Discovery may prepend its explicit top-level directory.
    root = os.path.abspath('.')
    if root not in original_path:
        original_path.insert(0, root)
    loader = unittest.TestLoader()
    for directory in ('tests/unit', 'tests/integration'):
        suite = loader.discover(directory, top_level_dir='.')
        assert suite.countTestCases() > 0, directory
        assert not loader.errors, loader.errors
    assert sys.path == original_path
    assert '_user' not in sys.modules
    assert 'tests._user' not in sys.modules
"""
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=pathlib.Path(__file__).resolve().parents[2],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


class TestIntegrationSession(unittest.TestCase):
    def setUp(self):
        # Do not clear or replace a session already used by the live suite.
        self.enterContext(
            mock.patch.object(
                _session, "get_user", cache(_session.get_user.__wrapped__)
            )
        )

    def test_login_is_lazy_and_shared(self):
        user = object()
        with mock.patch.object(
            _session.web, "anonymous_login", return_value=user
        ) as login:
            login.assert_not_called()
            self.assertIs(_session.get_user(), user)
            self.assertIs(_session.get_user(), user)
            login.assert_called_once_with()

    def test_login_failure_propagates_without_being_cached(self):
        user = object()
        with mock.patch.object(
            _session.web,
            "anonymous_login",
            side_effect=[RuntimeError("login failed"), user],
        ) as login:
            with self.assertRaisesRegex(RuntimeError, "login failed"):
                _session.get_user()
            self.assertIs(_session.get_user(), user)
            self.assertEqual(login.call_count, 2)


class TestSaveDirectoryFixture(unittest.TestCase):
    def test_save_directory_is_isolated_and_cleaned_up(self):
        original = constant.QUANTAM_PHYSICS_EXPERIMENT_DIR
        case = support.SaveDirectoryTestCase()
        try:
            case.setUp()
            temporary = constant.QUANTAM_PHYSICS_EXPERIMENT_DIR
            self.assertNotEqual(temporary, original)
            self.assertTrue(temporary.is_dir())
            (temporary / "test.sav").write_text("test", encoding="utf-8")
        finally:
            case.doCleanups()
        self.assertEqual(constant.QUANTAM_PHYSICS_EXPERIMENT_DIR, original)
        self.assertFalse(temporary.exists())
