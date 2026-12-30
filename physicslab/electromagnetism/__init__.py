"""Public electromagnetism experiment API."""

from ._base import (
    ElectromagnetismBase,
)

from ._status_save import (
    ElectromagnetismStatusSave,
)

from .elements import (
    NegativeCharge,
    PositiveCharge,
    NegativeTestCharge,
    PositiveTestCharge,
    BarMagnet,
    Compass,
    UniformMagneticField,
)

from .experiment import (
    ElectromagnetismExperiment,
    crt_electromagnetism_experiment,
    load_electromagnetism_experiment_by_file_path,
    load_electromagnetism_experiment_by_sav_name,
    load_electromagnetism_experiment_from_app,
)

# Keep public exports explicit; implementation dependencies are not API.
__all__ = [
    "BarMagnet",
    "Compass",
    "ElectromagnetismBase",
    "ElectromagnetismExperiment",
    "ElectromagnetismStatusSave",
    "NegativeCharge",
    "NegativeTestCharge",
    "PositiveCharge",
    "PositiveTestCharge",
    "UniformMagneticField",
    "crt_electromagnetism_experiment",
    "load_electromagnetism_experiment_by_file_path",
    "load_electromagnetism_experiment_by_sav_name",
    "load_electromagnetism_experiment_from_app",
]
