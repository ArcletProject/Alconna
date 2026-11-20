from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from arclet.alconna.args import Rx
from arclet.alconna.utils import Some

from .capture import Capture, SimpleCapture


@dataclass(slots=True)
class _Fragment:
    name: str
    variadic: bool = False
    default: Some[Any] = None
    # export: bool = False

    separators: str | None = None
    hybrid_separators: bool = True

    capture: Capture = SimpleCapture()
    receiver: Rx[Any] = Rx()
    validator: Callable[[Any], bool] | None = None
    transformer: Callable[[Any], Any] | None = None


def assert_fragments_order(fragments: Iterable[_Fragment]):
    default_exists = False
    variadic_exists = False

    for frag in fragments:
        if variadic_exists:
            raise ValueError("Found fragment after a variadic fragment, which is not allowed.")

        if frag.default is not None:
            default_exists = True
        elif default_exists and not frag.variadic:
            raise ValueError("Found a required fragment after an optional fragment, which is not allowed.")

        if frag.variadic:
            if frag.default is not None:
                raise ValueError("A variadic fragment cannot have a default value.")

            variadic_exists = True
