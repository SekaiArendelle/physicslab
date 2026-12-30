"""Static-only examples checked by Pyright, never collected as live tests."""

from typing import assert_type

from physicslab import Earth, Position, Resistor
from physicslab.celestial import Earth as CelestialEarth
from physicslab.circuit import Resistor as CircuitResistor
from physicslab.circuit.elements import Resistor as ElementResistor
from physicslab.electromagnetism import PositiveCharge
from physicslab.enums import GetUserMode
from physicslab.web.api import (
    User,
    _async_wrapper,
    async_anonymous_login,
    async_get_avatar,
)
from physicslab.web.webutils import _run_task


def add(left: int, *, right: int) -> int:
    return left + right


def check_facade_contracts(position: Position) -> None:
    assert_type(Resistor(position), CircuitResistor)
    assert_type(ElementResistor(position), CircuitResistor)
    assert_type(Earth(position), CelestialEarth)
    assert_type(PositiveCharge(position), PositiveCharge)


def mode_key(mode: GetUserMode) -> str:
    match mode:
        case GetUserMode.by_id:
            return "ID"
        case GetUserMode.by_name:
            return "Name"


async def check_contracts(user: User) -> None:
    assert_type(_run_task(0, add, 1, right=2), int)
    assert_type(await _async_wrapper(add, 1, right=2), int)
    assert_type(await async_get_avatar("test-id", 0, "users", "full"), bytes)
    assert_type(await async_anonymous_login(), User)
    assert_type(await user.async_get_user_by_id("test-id"), dict)
