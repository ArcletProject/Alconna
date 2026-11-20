from dataclasses import dataclass
from typing import (
    Generic,
    TypeVar,
)

T = TypeVar("T")


@dataclass
class Value(Generic[T]):
    value: T


Some = Value[T] | None
