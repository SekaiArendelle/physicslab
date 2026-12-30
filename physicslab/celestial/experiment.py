"""CelestialExperiment class and factory functions for Physics-Lab-AR celestial experiments."""

import time
import json
import pathlib
from physicslab import errors
from physicslab import enums
from physicslab.utils import find_path_of_sav_name
from physicslab import coordinate_system
from physicslab.enums import Category
from physicslab.web import User, anonymous_login
from physicslab._summary import Summary, construct_summary_from_plsav_dict
from physicslab._experiment import (
    TYPE_TAG_CELESTIAL,
)
from . import planets
from ._status_save import CelestialStatusSave
from ._base import CelestialBase
from physicslab._typing import Self, Optional, Tuple, Set
from physicslab._camera_save import CameraMode, CameraSave


class CelestialExperiment:
    """Manages a celestial experiment with elements and camera settings."""

    __status_save: CelestialStatusSave
    __camera_save: CameraSave
    __summary: Summary

    def __init__(
        self,
        name: Optional[str],
        camera_save: CameraSave = CameraSave(
            CameraMode.celestial_mode,
            4.52230835,
            coordinate_system.Position(0, 0, 1.083),
            coordinate_system.Rotation(90, 0, 0),
        ),
        introduction: Optional[str] = None,
        tags: Optional[Set[enums.Tag]] = None,
    ) -> None:
        self.status_save = CelestialStatusSave()
        self.camera_save = camera_save
        self.summary = Summary(
            experiment_type=3,
            subject=name,
            description=introduction,
            tags=set() if tags is None else tags,
            type_tag=TYPE_TAG_CELESTIAL,
            parent_id=None,
            parent_name=None,
            parent_category=None,
            content_id=None,
            editor=None,
            coauthors=[],
            localized_description=None,
            model_id=None,
            model_name=None,
            model_tags=[],
            version=0,
            language=None,
            visits=0,
            stars=0,
            supports=0,
            remixes=0,
            comments=0,
            price=0,
            popularity=0,
            creation_date=int(time.time() * 1000),
            update_date=0,
            sorting_date=0,
            summary_id=None,
            category=None,
            localized_subject=None,
            image=0,
            image_region=0,
            user={
                "ID": None,
                "Nickname": None,
                "Signature": None,
                "Avatar": 0,
                "AvatarRegion": 0,
                "Decoration": 0,
                "Verification": None,
            },
            visibility=0,
            settings={},
            multilingual=False,
        )

    def __enter__(self) -> Self:
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        pass

    @property
    def name(self) -> Optional[str]:
        """Returns the experiment name."""
        return self.summary.subject

    @name.setter
    def name(self, name: Optional[str]) -> None:
        self.summary.subject = name

    @property
    def status_save(self) -> CelestialStatusSave:
        """Returns the status save containing all celestial elements."""
        return self.__status_save

    @status_save.setter
    def status_save(self, status_save: CelestialStatusSave) -> None:
        if not isinstance(status_save, CelestialStatusSave):
            raise TypeError(
                f"status_save must be of type `CelestialStatusSave`, but got value {status_save} of type {type(status_save).__name__}"
            )

        self.__status_save = status_save

    @property
    def camera_save(self) -> CameraSave:
        """Returns the camera save configuration."""
        return self.__camera_save

    @camera_save.setter
    def camera_save(self, camera_save: CameraSave) -> None:
        if not isinstance(camera_save, CameraSave):
            raise TypeError(
                f"camera_save must be of type `CameraSave`, but got value {camera_save} of type {type(camera_save).__name__}"
            )

        self.__camera_save = camera_save

    @property
    def introduction(self) -> Optional[str]:
        """Returns the experiment introduction (may be ``None``)."""
        return self.summary.description

    @introduction.setter
    def introduction(self, introduction: Optional[str]) -> None:
        self.summary.description = introduction

    @property
    def tags(self) -> Set[enums.Tag]:
        """Community tags of this experiment."""
        return self.summary.tags

    @tags.setter
    def tags(self, tags: Set[enums.Tag]) -> None:
        self.summary.tags = tags

    @property
    def summary(self) -> Summary:
        """Summary metadata of this experiment."""
        return self.__summary

    @summary.setter
    def summary(self, summary: Summary) -> None:
        if not isinstance(summary, Summary):
            raise TypeError(
                f"summary must be of type `Summary`, but got value {summary} of type {type(summary).__name__}"
            )
        self.__summary = summary

    def crt_a_element(self, element: CelestialBase) -> Self:
        """Adds a single celestial element to the experiment."""
        self.status_save.append_element(element)

        return self

    def crt_elements(self, *elements: CelestialBase) -> Self:
        """Adds multiple celestial elements to the experiment."""
        for element in elements:
            self.crt_a_element(element)

        return self

    def del_a_element(self, element: CelestialBase) -> Self:
        """Removes a celestial element from the experiment."""
        self.status_save.remove_element(element)

        return self

    def get_elements_count(self) -> int:
        """Returns the number of celestial elements in the experiment."""
        return len(self.status_save.elements)

    def get_element_by_index(self, index: int) -> CelestialBase:
        """Returns the celestial element at the given index."""
        return self.status_save.get_element_by_index(index)

    def get_element_by_id(self, identifier: str) -> CelestialBase:
        """Returns the celestial element with the given identifier."""
        return self.status_save.get_element_by_id(identifier)

    def get_element_by_position(
        self, position: coordinate_system.Position
    ) -> CelestialBase:
        """Returns the celestial element at the given position."""
        return self.status_save.get_element_by_position(position)

    def as_plsav_dict(self) -> dict:
        """Returns the full .plsav dict representation of this experiment."""
        return {
            "Type": 3,
            "Experiment": {
                "ID": None,
                "Type": 3,
                "Components": self.get_elements_count(),
                "StatusSave": self.status_save.as_str_in_plsav(),
                "CameraSave": self.camera_save.as_str_in_plsav(),
                "Version": 2405,
                "CreationDate": int(time.time() * 1000),
                "Paused": False,
                "Summary": None,
                "Plots": None,
            },
            "ID": None,
            "Summary": self.summary.as_dict(),
            "CreationDate": 0,
            "InternalName": self.name,
            "Speed": 1.0,
            "SpeedMinimum": 0.1,
            "SpeedMaximum": 10.0,
            "SpeedReal": 0.0,
            "Paused": False,
            "Version": 0,
            "CameraSnapshot": None,
            "Plots": [],
            "Widgets": [],
            "WidgetGroups": [],
            "Bookmarks": {},
            "Interfaces": {"Play-Expanded": False, "Chart-Expanded": False},
        }

    def save_to(self, path: pathlib.Path) -> None:
        """Saves the experiment to a .plsav file at the given path.

        Args:
            path: The filesystem path of the target .plsav file.

        Raises:
            TypeError: If path is not a pathlib.Path instance.

        """
        if not isinstance(path, pathlib.Path):
            raise TypeError(
                f"path must be of type `Path`, but got value {path} of type {type(path).__name__}"
            )

        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(self.as_plsav_dict(), f, ensure_ascii=True)

    def merge(self, other: "CelestialExperiment") -> Self:
        """Merges another CelestialExperiment's elements into this one.

        Args:
            other: The CelestialExperiment whose elements to merge in.

        Returns:
            Self, to allow method chaining.

        Raises:
            TypeError: If other is not a CelestialExperiment instance.

        """
        if not isinstance(other, CelestialExperiment):
            raise TypeError(
                f"parameter other must be of type `CelestialExperiment`, but got value {other} of type {type(other).__name__}"
            )

        self.status_save.append_range(other.status_save)

        return self


def _dict_to_element(element_dict: dict) -> CelestialBase:
    model_id = element_dict["Model"]
    identifier = element_dict["Identifier"]
    position = coordinate_system.construct_position_from_plsav_str(
        element_dict["Position"]
    )
    velocity = coordinate_system.construct_velocity_from_plsav_str(
        element_dict["Velocity"]
    )
    acceleration = coordinate_system.construct_acceleration_from_plsav_str(
        element_dict["Acceleration"]
    )

    if model_id == "Mercury":
        return planets.Mercury(position, velocity, acceleration, identifier)
    elif model_id == "Venus":
        return planets.Venus(position, velocity, acceleration, identifier)
    elif model_id == "Earth":
        return planets.Earth(position, velocity, acceleration, identifier)
    elif model_id == "Mars":
        return planets.Mars(position, velocity, acceleration, identifier)
    elif model_id == "Jupiter":
        return planets.Jupiter(position, velocity, acceleration, identifier)
    elif model_id == "Saturn":
        return planets.Saturn(position, velocity, acceleration, identifier)
    elif model_id == "Uranus":
        return planets.Uranus(position, velocity, acceleration, identifier)
    elif model_id == "Neptune":
        return planets.Neptune(position, velocity, acceleration, identifier)
    elif model_id == "Pluto":
        return planets.Pluto(position, velocity, acceleration, identifier)
    elif model_id == "Sun":
        return planets.Sun(position, velocity, acceleration, identifier)
    elif model_id == "Blue Giant":
        return planets.BlueGiant(position, velocity, acceleration, identifier)
    elif model_id == "Red Giant":
        return planets.RedGiant(position, velocity, acceleration, identifier)
    elif model_id == "Red Dwarf":
        return planets.RedDwarf(position, velocity, acceleration, identifier)
    elif model_id == "White Dwarf":
        return planets.WhiteDwarf(position, velocity, acceleration, identifier)
    elif model_id == "Blackhole":
        return planets.Blackhole(position, velocity, acceleration, identifier)
    elif model_id == "Fantasy Star":
        return planets.FantasyStar(position, velocity, acceleration, identifier)
    elif model_id == "Moon":
        return planets.Moon(position, velocity, acceleration, identifier)
    elif model_id == "Chocolate Ball":
        return planets.ChocolateBall(position, velocity, acceleration, identifier)
    elif model_id == "Continential":
        return planets.Continential(position, velocity, acceleration, identifier)
    elif model_id == "Arctic":
        return planets.Arctic(position, velocity, acceleration, identifier)
    elif model_id == "Arid":
        return planets.Arid(position, velocity, acceleration, identifier)
    elif model_id == "Barren":
        return planets.Barren(position, velocity, acceleration, identifier)
    elif model_id == "Desert":
        return planets.Desert(position, velocity, acceleration, identifier)
    elif model_id == "Jungle":
        return planets.Jungle(position, velocity, acceleration, identifier)
    elif model_id == "Toxic":
        return planets.Toxic(position, velocity, acceleration, identifier)
    elif model_id == "Lava":
        return planets.Lava(position, velocity, acceleration, identifier)
    elif model_id == "Ocean":
        return planets.Ocean(position, velocity, acceleration, identifier)
    else:
        errors.unreachable()


def crt_celestial_experiment(name: Optional[str]) -> CelestialExperiment:
    """Creates and returns a new CelestialExperiment with the given name.

    Args:
        name: The name for the new experiment, or None.

    Returns:
        A new CelestialExperiment instance.

    """
    return CelestialExperiment(name)


def load_celestial_experiment_by_file_path(
    path: pathlib.Path,
) -> CelestialExperiment:
    """Loads a CelestialExperiment from a .plsav file path.

    Args:
        path: The filesystem path to the .plsav file.

    Returns:
        A CelestialExperiment populated with elements from the file.

    Raises:
        TypeError: If path is not a pathlib.Path instance.
        ExperimentNotExistError: If the file does not exist.
        ExperimentTypeError: If the file does not contain a celestial experiment.

    """
    if not isinstance(path, pathlib.Path):
        raise TypeError(
            f"path must be of type `Path`, but got value {path} of type {type(path).__name__}"
        )
    if not path.exists() or not path.is_file():
        raise errors.ExperimentNotExistError(f'File "{path}" does not exist')

    with open(path, "r", encoding="utf-8") as f:
        plasv_dict = json.load(f)
    if plasv_dict["Type"] != 3:
        raise errors.ExperimentTypeError(
            f'"{path}" does not contain a celestial experiment'
        )

    summary = construct_summary_from_plsav_dict(
        plasv_dict["Summary"], experiment_type=3, type_tag=TYPE_TAG_CELESTIAL
    )
    result = CelestialExperiment(
        summary.subject, introduction=summary.description, tags=summary.tags
    )

    if "Experiment" in plasv_dict.keys():
        status_save_list = json.loads(plasv_dict["Experiment"]["StatusSave"])[
            "Elements"
        ]
        for element_dict in status_save_list.values():
            result.crt_a_element(_dict_to_element(element_dict))

        return result
    else:
        status_save_list = json.loads(plasv_dict["StatusSave"])["Elements"]
        for element_dict in status_save_list.values():
            result.crt_a_element(_dict_to_element(element_dict))

        return result


def load_celestial_experiment_by_sav_name(
    sav_name: str,
) -> Tuple[CelestialExperiment, pathlib.Path]:
    """Finds and loads a CelestialExperiment by its save name.

    Args:
        sav_name: The save name to search for.

    Returns:
        A tuple of (CelestialExperiment, Path) for the located experiment.

    Raises:
        ExperimentNotExistError: If no experiment with that name is found.

    """
    file = find_path_of_sav_name(sav_name)
    if file is None:
        raise errors.ExperimentNotExistError(
            f'Experiment with name "{sav_name}" does not exist'
        )

    return load_celestial_experiment_by_file_path(file), file


def load_celestial_experiment_from_app(
    content_id: str, category: Category, user: Optional[User] = None
) -> CelestialExperiment:
    """Downloads and loads a CelestialExperiment from the Physics-Lab-AR app server.

    Args:
        content_id: The content ID of the experiment on the server.
        category: The Category enum value for the experiment.
        user: Authenticated session; None logs in anonymously when called.

    Returns:
        A CelestialExperiment populated with elements from the server.

    Raises:
        TypeError: If content_id, category, or user have incorrect types.
        ExperimentTypeError: If the server content is not a celestial experiment.

    """
    if not isinstance(content_id, str):
        raise TypeError(
            f"content_id must be of type `str`, but got value {content_id} of type {type(content_id).__name__}`"
        )
    if not isinstance(category, Category):
        raise TypeError(
            f"category must be of type `Category`, but got value {category} of type {type(category).__name__}`"
        )
    if user is None:
        user = anonymous_login()
    if not isinstance(user, User):
        raise TypeError(
            f"user must be of type `User`, but got value {user} of type {type(user).__name__}`"
        )

    _summary = user.get_summary(content_id, category)["Data"]
    _experiment = user.get_experiment(_summary["ContentID"])["Data"]

    if _experiment["Type"] != 3:
        raise errors.ExperimentTypeError(
            f'Content ID "{content_id}" does not correspond to a celestial experiment'
        )

    summary = construct_summary_from_plsav_dict(
        _summary, experiment_type=3, type_tag=TYPE_TAG_CELESTIAL
    )
    result = CelestialExperiment(
        summary.subject, introduction=summary.description, tags=summary.tags
    )

    status_save_dict = json.loads(_experiment["StatusSave"])
    elements_list = status_save_dict["Elements"]
    for element_dict in elements_list.values():
        result.crt_a_element(_dict_to_element(element_dict))

    return result
