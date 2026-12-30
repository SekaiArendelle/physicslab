"""Shared typing aliases and TypedDict definitions used across physicslab."""

# Python >= 3.14 provides everything that ``typing_extensions`` used to
# backport for older interpreters (``Self``, ``TypeAlias``, ``TypedDict``,
# ...), so the backport import is no longer needed.
from typing import (
    Any as Any,
    Awaitable as Awaitable,
    Callable as Callable,
    Dict as Dict,
    Generator as Generator,
    Iterator as Iterator,
    List as List,
    NoReturn as NoReturn,
    Optional as Optional,
    Self as Self,
    Set as Set,
    Tuple as Tuple,
    Type as Type,
    TypeAlias as TypeAlias,
    TypedDict,
    Union as Union,
    cast as cast,
    final as final,
)

num_type: TypeAlias = Union[int, float]


class CircuitElementData(TypedDict):
    """TypedDict representing the raw JSON structure of a circuit element."""

    ModelID: str
    IsBroken: bool
    IsLocked: bool
    Identifier: str
    Properties: Dict[Any, Any]
    Statistics: Dict[Any, Any]
    Position: str
    Rotation: str
    DiagramCached: bool
    DiagramPosition: Dict[Any, Any]
    DiagramRotation: int
    Label: Optional[str]
