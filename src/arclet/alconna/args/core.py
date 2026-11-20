import dataclasses as dc
import re
import warnings
from collections.abc import Callable, Iterable
from typing import Any, Generic, Literal, TypeAlias, TypeVar
from typing_extensions import Sentinel

from nepattern import NONE, Pattern, RawStr, UnionPattern, parser
from tarina.trie import CharTrie, Trie

from ..exceptions import InvalidArgs
from ..i18n import i18n
from .receiver import Rx

_T = TypeVar("_T")
T = TypeVar("T")

TAValue: TypeAlias = Pattern[T] | type[T] | T | Callable[..., T] | dict[Any, T] | list[T]

MISSING = Sentinel("MISSING")


@dc.dataclass(slots=True)
class Trigger:
    """触发器, 用于标识参数单元的触发方式"""

    name: str
    """触发器名称"""
    alias: dc.InitVar[str | Iterable[str] | None] = dc.field(default=None)
    """触发器别名, 可以是字符串或字符串列表"""
    aliases: Trie | frozenset[str] = dc.field(init=False)
    """触发器别名"""
    seps: str = " "
    """触发器分隔符, 默认为空格"""
    compact: bool = False
    """触发器是否为紧凑模式, 默认为 False"""
    # integrate: bool = False
    # """是否为集成触发器, 默认为 False
    #
    # 若为 True, 则触发器的解析结果即为参数单元的输入。
    # """

    def __post_init__(self, alias: str | Iterable[str] | None = None):
        aliases = list(alias or [])
        if "|" in self.name:
            _aliases = self.name.split("|")
            _aliases.sort(key=len, reverse=True)
            self.name = _aliases[0]
            aliases.extend(_aliases[1:])
        if self.compact:
            self.aliases = CharTrie.fromkeys([self.name, *aliases])
        else:
            self.aliases = frozenset([self.name, *aliases])


@dc.dataclass(slots=True)
class Field(Generic[_T]):
    """标识参数单元字段"""

    default: _T | MISSING = MISSING
    """参数单元的默认值"""
    default_factory: Callable[[], _T] | MISSING = MISSING
    """参数单元的默认值工厂"""
    trigger: Trigger | None = None
    """参数单元的触发器。若参数单元设置了触发器，则该参数单元需要先满足触发器"""
    show: str | None = dc.field(default=None)
    """参数单元默认值的别名"""
    completion: Callable[[], str | list[str] | None] | None = dc.field(default=None, repr=False)
    """参数单元的补全"""
    unmatch_tips: Callable[[Any], str] | None = dc.field(default=None, repr=False)
    """参数单元的错误提示"""
    missing_tips: Callable[[], str] | None = dc.field(default=None, repr=False)
    """参数单元的缺失提示"""
    description: str | None = dc.field(default=None, compare=False, hash=False)
    """参数单元的注释"""
    seps: str = dc.field(default=" ", compare=False, hash=False)
    """参数单元使用的分隔符"""
    optional: bool = dc.field(default=False, compare=False, hash=False)
    """参数单元是否可选"""
    hidden: bool = dc.field(default=False, compare=False, hash=False)
    """参数单元是否隐藏类型"""
    multiple: bool | int | Literal["+", "*", "str"] = dc.field(default=False, compare=False, hash=False)
    """参数单元是否为多值参数, 可以是布尔值, 整数, 或者标识符"""
    wildcard: bool = dc.field(default=False, compare=False, hash=False)
    """参数单元是否为通配符参数, 通常用于匹配任意值"""
    action: Rx[_T] | None = dc.field(default=None, compare=False, hash=False)
    """参数单元的动作, 用于处理参数值"""

    def __post_init__(self):
        if not self.no_default:
            self.optional = True

    @property
    def display(self):
        """返回参数单元的显示值"""
        return self.show or self.get_default()

    @property
    def no_default(self):
        return self.default is MISSING and self.default_factory is MISSING

    def get_default(self) -> _T | MISSING:
        """返回参数单元的默认值"""
        return self.default_factory() if self.default_factory is not MISSING else self.default

    def get_completion(self):
        """返回参数单元的补全"""
        return self.completion() if self.completion else None

    def get_unmatch_tips(self, value: Any, fallback: str):
        """返回参数单元的错误提示"""
        if not self.unmatch_tips:
            return fallback
        gen = self.unmatch_tips(value)
        return gen or fallback

    def get_missing_tips(self, fallback: str):
        """返回参数单元的缺失提示"""
        if not self.missing_tips:
            return fallback
        gen = self.missing_tips()
        return gen or fallback

    def to_dc_field(self):
        if self.default_factory is not MISSING:
            return dc.field(default_factory=self.default_factory)
        if self.default is not MISSING:
            return dc.field(default=self.default)
        return dc.field()


@dc.dataclass(init=False, eq=True, unsafe_hash=True, slots=True)
class Arg(Generic[_T]):
    """参数单元"""

    name: str = dc.field(compare=True, hash=True)
    """参数单元的名称"""
    type_: Pattern[_T] = dc.field(compare=False, hash=True)
    """参数单元的类型"""
    field: Field[_T] = dc.field(compare=False, hash=False)
    """参数单元的字段"""

    def __init__(
        self,
        name: str,
        type_: TAValue[_T] | None = None,
        field: Field[_T] | _T | MISSING = MISSING,
        **kwargs,
    ):
        if not isinstance(name, str) or name.startswith("$"):
            raise InvalidArgs(i18n.require("args.name_error"))
        if not name.strip():
            raise InvalidArgs(i18n.require("args.name_empty"))
        self.name = name
        _value = parser(type_ or RawStr(name))  # type: ignore
        _field = field if isinstance(field, Field) else Field(field)
        if isinstance(_value, UnionPattern) and _value.optional:
            _field.default = None if _field.default is MISSING else _field.default  # type: ignore
        if _value == NONE:
            raise InvalidArgs(i18n.require("args.value_error").format(target=name))
        self.type_ = _value  # type: ignore
        self.field = _field

        if res := re.match(r"^(?P<name>.+?)#(?P<notice>[^;?/#]+)", name):
            self.field.description = res["notice"]
            self.name = res["name"]
        if res := re.match(r"^(?P<name>.+?)(;)?(?P<flag>[?/]+)", self.name):
            if "?" in res["flag"]:
                self.field.optional = True
            if "/" in res["flag"]:
                self.field.hidden = True
            self.name = res["name"]

        if kwargs:
            for k, v in kwargs.items():
                if hasattr(self.field, k):
                    warnings.warn(f"Arg(..., {k}={v}) is deprecated, use Field({k}={v}) instead", DeprecationWarning, stacklevel=2)
                    setattr(self.field, k, v)

        # self.__fullname__ = self.name

    def __str__(self):
        if self.field.wildcard:
            v = n = f"...{self.name}"
        else:
            n, v = f"'{self.name_display}'", self.type_display
        return (n if n == v else f"{n}: {v}") + (f" = '{self.field.display}'" if self.field.display is not MISSING else "")

    def __iter__(self):
        return iter((self.name, self.type_, self.field))

    @property
    def separators(self):
        return self.field.seps

    @property
    def name_display(self):
        n = self.name
        if self.field.optional:
            n = f"{n}?"
        if self.field.description:
            n = f"{n}#{self.field.description}"
        return n

    @property
    def type_display(self):
        if self.field.hidden:
            return "***"
        v = str(self.type_)
        if self.field.multiple is not False:
            if self.field.multiple is True:
                v = f"({v}+)"
            elif self.field.multiple == "str":
                v = f"{v}+"
            elif isinstance(self.field.multiple, int):
                v = f"({v}+)[:{self.field.multiple}]"
            else:
                v = f"({v}{self.field.multiple})"
        return v
