import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import mock_open, patch

from physicslab import constant, quantum_physics, utils
from physicslab.version import _Version
from physicslab.web._threadpool import CanceledError, ThreadPool


class TestUtils(unittest.TestCase):
    def test_color_backend_platform_selection(self):
        module_path = pathlib.Path(utils.__file__).with_name("_color_print.py")
        # Isolate stream rewrapping and platform-dependent globals from the runner.
        script = """
import ctypes
import os
import platform
import runpy
import sys
from types import SimpleNamespace
from unittest.mock import Mock

name, build = sys.argv[2], int(sys.argv[3])
kernel32 = Mock()
ctypes.windll = SimpleNamespace(kernel32=kernel32)
if hasattr(sys, "getwindowsversion"):
    del sys.getwindowsversion
if name == "Windows":
    sys.getwindowsversion = lambda: SimpleNamespace(major=10, minor=0, build=build)
sys.platform = "win32" if name == "Windows" else "linux"
platform.system = lambda: name
os.environ.pop("NO_COLOR", None)
module = runpy.run_path(sys.argv[1])
expected_win32 = name == "Windows" and build < 22000
assert module["_USE_WIN32_COLOR_API"] == expected_win32
module["Red"]("warn").cprint(sys.stdout)
if expected_win32:
    assert kernel32.GetStdHandle.call_count == 2
    assert kernel32.GetConsoleScreenBufferInfo.call_count == 1
    assert kernel32.SetConsoleTextAttribute.call_count == 2
else:
    assert not kernel32.mock_calls
"""
        for platform_name, build, expected in (
            ("Linux", 0, "\033[31mwarn\033[0m"),
            ("Windows", 22000, "\033[31mwarn\033[0m"),
            ("Windows", 19045, "warn"),
        ):
            with self.subTest(platform=platform_name, build=build):
                result = subprocess.run(
                    [
                        sys.executable,
                        "-c",
                        script,
                        str(module_path),
                        platform_name,
                        str(build),
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=30,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, expected)

    def test_no_color(self):
        from physicslab._color_print import Red, cprint

        for value in ("1", "0", "true"):
            with (
                self.subTest(value=value),
                patch.dict(os.environ, {"NO_COLOR": value}),
                patch("sys.stdout", new_callable=io.StringIO) as output,
            ):
                cprint(Red("warn"), "!", end=".", file=output)
                self.assertEqual(output.getvalue(), "warn!.")

        with (
            patch.dict(os.environ, {"NO_COLOR": ""}),
            patch("physicslab._color_print._USE_WIN32_COLOR_API", False),
        ):
            stream = io.StringIO()
            Red("warn").cprint(stream)
            self.assertIn("\033[", stream.getvalue())

    def test_threadpool_cancel_pending_tasks_marks_task_as_cancelled(self):
        gate = threading.Event()

        def block():
            gate.wait(timeout=5)
            return "done"

        with ThreadPool(max_workers=1) as pool:
            running_task = pool.submit(block)
            pending_task = pool.submit(lambda: "pending")
            pool.cancel_all_pending_tasks()
            gate.set()

            self.assertEqual(running_task.result(), "done")
            with self.assertRaises(CanceledError):
                pending_task.result()

    def test_version_ne_uses_version_tuple(self):
        self.assertFalse(_Version(1, 2, 3) != _Version(1, 2, 3))
        self.assertTrue(_Version(1, 2, 3) != _Version(1, 2, 4))
        self.assertTrue(_Version(1, 2, 3) != object())

    @unittest.skipUnless(
        hasattr(constant, "WIN_QUANTAM_PHYSICS_STORAGE_STRING_DIR"),
        "Windows-only constant is unavailable",
    )
    def test_get_quantum_physics_version_parses_numeric_segments(self):
        with (
            patch("physicslab.quantum_physics.os.listdir", return_value=["a"]),
            patch(
                "builtins.open",
                mock_open(read_data=json.dumps({"app_ver": "1.2.3"})),
            ),
        ):
            self.assertEqual(
                quantum_physics.get_quantum_physics_version(),
                (1, 2, 3),
            )

    def test_find_path_of_sav_name_skips_invalid_json_files(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = pathlib.Path(tmp_dir)
            bad_file = tmp_path / "bad.sav"
            good_file = tmp_path / "good.sav"
            bad_file.write_text("{this is invalid", encoding="utf-8")
            good_file.write_text(
                json.dumps({"Summary": {"Subject": "target-name"}}),
                encoding="utf-8",
            )

            with patch.object(constant, "QUANTAM_PHYSICS_EXPERIMENT_DIR", tmp_path):
                found = utils.find_path_of_sav_name("target-name")

            self.assertEqual(found, good_file)
