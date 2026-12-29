import io
import json
import os
import pathlib
import tempfile
import threading
import unittest
from unittest.mock import mock_open, patch

from physicslab import (
    constant,
    errors,
    load_celestial_experiment_by_file_path,
    load_circuit_experiment_by_file_path,
    load_electromagnetism_experiment_by_file_path,
    quantum_physics,
    utils,
)
from physicslab.version import _Version
from physicslab.web._threadpool import CanceledError, ThreadPool


class TestUtils(unittest.TestCase):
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

    def test_find_path_of_sav_name_skips_invalid_save_structures(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            directory = pathlib.Path(tmp_dir)
            with patch.object(constant, "QUANTAM_PHYSICS_EXPERIMENT_DIR", directory):
                for data in (None, [], {"Summary": []}):
                    with self.subTest(data=data):
                        (directory / "bad.sav").write_text(
                            json.dumps(data), encoding="utf-8"
                        )
                        self.assertIsNone(utils.find_path_of_sav_name("target-name"))

    def test_load_invalid_sav(self):
        loaders = (
            (0, load_circuit_experiment_by_file_path),
            (3, load_celestial_experiment_by_file_path),
            (4, load_electromagnetism_experiment_by_file_path),
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = pathlib.Path(tmp_dir) / "invalid.sav"
            for kind, load in loaders:
                save = {"Type": kind, "Summary": None, "Subject": "test"}
                wrong_elements = [] if kind == 3 else {}
                for content in (
                    "{",
                    "null",
                    "[]",
                    "{}",
                    json.dumps({**save, "Type": False}),
                    json.dumps({"Type": kind}),
                    json.dumps({**save, "Summary": []}),
                    json.dumps({**save, "StatusSave": "{"}),
                    json.dumps({**save, "Experiment": {"StatusSave": "{}"}}),
                    json.dumps(
                        {**save, "StatusSave": json.dumps({"Elements": wrong_elements})}
                    ),
                ):
                    with self.subTest(loader=load.__name__, content=content):
                        path.write_text(content, encoding="utf-8")
                        with self.assertRaises(errors.InvalidSavError):
                            load(path)

    def test_load_invalid_circuit_elements_and_wires(self):
        fixture = pathlib.Path(__file__).parent / "data" / "All-Circuit-Elements.sav"
        save = json.loads(fixture.read_text(encoding="utf-8"))
        experiment = save["Experiment"]
        element = json.loads(experiment["StatusSave"])["Elements"][0]
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = pathlib.Path(tmp_dir) / "bad.sav"
            for status in (
                {"Elements": {}, "Wires": []},
                {"Elements": [], "Wires": {}},
                {"Elements": [dict(element, ModelID="unknown")], "Wires": []},
                {"Elements": [element, element], "Wires": []},
                {"Elements": [], "Wires": [{"Source": "missing"}]},
            ):
                with self.subTest(status=status):
                    experiment["StatusSave"] = json.dumps(status)
                    path.write_text(json.dumps(save), encoding="utf-8")
                    with self.assertRaises(errors.InvalidSavError):
                        load_circuit_experiment_by_file_path(path)

    def test_load_preserves_argument_and_experiment_type_errors(self):
        path = pathlib.Path(__file__).parent / "data" / "All-Celestial-Elements.sav"
        with self.assertRaises(TypeError):
            load_circuit_experiment_by_file_path(str(path))
        with self.assertRaises(errors.ExperimentTypeError):
            load_circuit_experiment_by_file_path(path)
