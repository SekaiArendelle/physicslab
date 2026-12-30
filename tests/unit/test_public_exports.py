"""Public facades expose domain APIs, not their implementation imports."""

import ast
import importlib
import inspect
import unittest

import physicslab
from physicslab import celestial, circuit, electromagnetism
from physicslab.circuit import elements


class TestPublicExports(unittest.TestCase):
    facades = (physicslab, circuit, elements, celestial, electromagnetism)

    def test_exports_are_explicit_unique_and_bound(self):
        for facade in self.facades:
            with self.subTest(facade=facade.__name__):
                tree = ast.parse(inspect.getsource(facade))
                self.assertFalse(
                    any(
                        isinstance(node, ast.ImportFrom)
                        and any(alias.name == "*" for alias in node.names)
                        for node in ast.walk(tree)
                    )
                )
                self.assertEqual(len(facade.__all__), len(set(facade.__all__)))
                namespace = {}
                exec(f"from {facade.__name__} import *", namespace)
                self.assertEqual(set(namespace) - {"__builtins__"}, set(facade.__all__))
                for name in facade.__all__:
                    self.assertIs(namespace[name], getattr(facade, name))

    def test_implementation_dependencies_are_not_reexported(self):
        forbidden = {
            "json",
            "pathlib",
            "time",
            "uuid",
            "abc",
            "os",
            "platform",
            "base64",
            "datetime",
            "Self",
            "final",
            "cast",
            "Iterator",
            "NoReturn",
            "num_type",
            "CircuitElementData",
            "BUG_REPORT",
            "construct_summary_from_plsav_dict",
            "TYPE_TAG_CIRCUIT",
            "TYPE_TAG_ELECTROMAGNETISM",
            "TYPE_TAG_CELESTIAL",
        }
        for facade in self.facades:
            with self.subTest(facade=facade.__name__):
                self.assertFalse(forbidden.intersection(facade.__all__))
                for name in forbidden:
                    self.assertFalse(hasattr(facade, name), name)
                if facade is not physicslab:
                    self.assertNotIn("elements", facade.__all__)
                    self.assertNotIn("User", facade.__all__)
                    self.assertNotIn("anonymous_login", facade.__all__)

    def test_all_element_constructors_remain_available(self):
        groups = (
            (
                circuit,
                [
                    "physicslab.circuit.elements." + name
                    for name in (
                        "basic_circuit",
                        "logic_circuit",
                        "artificial_circuit",
                        "other_circuit",
                        "sensor",
                    )
                ],
            ),
            (celestial, ["physicslab.celestial.planets"]),
            (electromagnetism, ["physicslab.electromagnetism.elements"]),
        )
        for facade, modules in groups:
            for module_name in modules:
                module = importlib.import_module(module_name)
                for name, constructor in inspect.getmembers(module, inspect.isclass):
                    if name.startswith("_") or constructor.__module__ != module_name:
                        continue
                    with self.subTest(module=module_name, name=name):
                        self.assertIn(name, facade.__all__)
                        self.assertIn(name, physicslab.__all__)
                        self.assertIs(getattr(facade, name), constructor)
                        self.assertIs(getattr(physicslab, name), constructor)
                        if facade is circuit:
                            self.assertIs(getattr(elements, name), constructor)

    def test_supported_entry_points_keep_their_identity(self):
        for facade, prefix in (
            (circuit, "circuit"),
            (celestial, "celestial"),
            (electromagnetism, "electromagnetism"),
        ):
            for name in (
                f"crt_{prefix}_experiment",
                f"load_{prefix}_experiment_by_file_path",
                f"load_{prefix}_experiment_by_sav_name",
                f"load_{prefix}_experiment_from_app",
            ):
                with self.subTest(name=name):
                    self.assertIs(getattr(physicslab, name), getattr(facade, name))
        self.assertIs(physicslab.web, importlib.import_module("physicslab.web"))
        self.assertIs(
            circuit.WireInfo,
            importlib.import_module("physicslab.circuit.wire").WireInfo,
        )
        self.assertIs(
            physicslab.CameraSave,
            importlib.import_module("physicslab._camera_save").CameraSave,
        )
