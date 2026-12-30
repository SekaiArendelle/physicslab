"""Project-specific aliases and serialized circuit element data."""

from typing import Any, TypedDict

type num_type = int | float


class CircuitElementData(TypedDict):
    """TypedDict representing the raw JSON structure of a circuit element."""

    ModelID: str
    IsBroken: bool
    IsLocked: bool
    Identifier: str
    Properties: dict[Any, Any]
    Statistics: dict[Any, Any]
    Position: str
    Rotation: str
    DiagramCached: bool
    DiagramPosition: dict[Any, Any]
    DiagramRotation: int
    Label: str | None
