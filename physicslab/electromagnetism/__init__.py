"""Electromagnetism experiment package for Physics-Lab-AR."""

from .elements import *
from .experiment import *

# Do not leak the `elements` submodule name to star importers: `circuit` and
# `electromagnetism` both provide an `elements` submodule, so a star-imported
# top-level `elements` would be an ambiguous binding. Access it explicitly as
# `physicslab.electromagnetism.elements`.
# Explicit exports preserve legacy bindings and are readable by type checkers.
__all__ = [
    "BarMagnet",
    "CameraMode",
    "CameraSave",
    "Category",
    "Compass",
    "ElectromagnetismBase",
    "ElectromagnetismExperiment",
    "ElectromagnetismStatusSave",
    "NegativeCharge",
    "NegativeTestCharge",
    "PositiveCharge",
    "PositiveTestCharge",
    "Self",
    "Summary",
    "TYPE_TAG_ELECTROMAGNETISM",
    "UniformMagneticField",
    "User",
    "anonymous_login",
    "construct_summary_from_plsav_dict",
    "coordinate_system",
    "crt_electromagnetism_experiment",
    "enums",
    "errors",
    "experiment",
    "find_path_of_sav_name",
    "json",
    "load_electromagnetism_experiment_by_file_path",
    "load_electromagnetism_experiment_by_sav_name",
    "load_electromagnetism_experiment_from_app",
    "pathlib",
    "time",
    "uuid",
]
