from collections.abc import Callable, Iterable
from copy import deepcopy
from dataclasses import MISSING as _DC_MISSING
from dataclasses import Field as _DC_Field
from dataclasses import dataclass, make_dataclass
from dataclasses import field as _dc_field
from typing import TYPE_CHECKING, Annotated, Any, ClassVar, ForwardRef, TypeVar, dataclass_transform, get_args, get_origin
from typing_extensions import Doc

from tarina.signature import merge_cls_and_parent_ns, parent_frame_namespace

from .args import MISSING, Arg, Args, ArgsData, Field, Trigger, arg
from .args.model import _is_classvar
from .exceptions import InvalidArgs


def flatten(default=None, init: bool = True) -> Any:
    return _dc_field(default=default, metadata={"flatten": True})


def subcommand(default=None, init: bool = True) -> Any:
    return _dc_field(default=default, metadata={"subcommand": True})


@dataclass(slots=True)
class CommandConfig:
    """子命令, 次于主命令

    与命令节点不同, 子命令可以包含多个命令选项与相对于自己的子命令
    """

    name: str
    """触发器名称"""
    prefixes: Iterable[str] = _dc_field(default_factory=tuple)
    """命令节点前缀"""
    aliases: Iterable[str] = _dc_field(default_factory=tuple)
    """命令节点别名"""
    args: ArgsData | None = None
    """命令节点参数"""
    soft_keyword: bool = False
    "是否为软关键字"
    compact_header: bool = False
    """是否为紧凑模式"""
    enter_instantly: bool = True
    """是否立即进入子命令"""
    separators: str = " "
    """命令节点分隔符"""
    help_text: str = ""
    """命令节点帮助信息"""


@dataclass_transform(field_specifiers=(arg, flatten, subcommand), kw_only_default=True)
class Command:
    __args_data__: ClassVar[ArgsData] = ArgsData()
    __args_extra__: ClassVar[dict[str, _DC_Field]] = {}
    __subcommands__: ClassVar[list[type["Command"]]] = []
    __command__: ClassVar[CommandConfig | None] = None

    if not TYPE_CHECKING:

        def __init__(self, **kwargs):
            for k, v in kwargs.items():
                setattr(self, k, v)

    def __init_subclass__(
        cls
        ,
        name: str | None = None,
        prefixes: Iterable[str] = (),
        aliases: Iterable[str] = (),
        soft_keyword: bool = False,
        compact_header: bool = False,
        enter_instantly: bool = True,
        separators: str = " ",
        help_text: str = "",
        # **kwargs,
    ):
        """初始化子类

        Args:
            name (str | None): 子命令名称, 默认为类名小写
            prefixes (Iterable[str]): 子命令前缀, 默认为空
            aliases (Iterable[str]): 子命令别名, 默认为空
            soft_keyword (bool): 是否为软关键字, 默认为 False
            compact_header (bool): 是否为紧凑模式, 默认为 False
            enter_instantly (bool): 是否立即进入子命令, 默认为 True
            separators (str): 子命令分隔符, 默认为空格
            help_text (str): 子命令帮助信息, 默认为空字符串
        """
        data_args = []
        data_args_extra = {}
        data_commands = []
        for b in cls.__mro__[-1:0:-1]:
            base_args: ArgsData | None = b.__dict__.get("__args_data__")
            if base_args is not None:
                data_args.extend(base_args)
            base_args_extra: dict[str, _DC_Field] | None = b.__dict__.get("__args_extra__")
            if base_args_extra is not None:
                data_args_extra.update(base_args_extra)
            base_commands: list[type[Command]] | None = b.__dict__.get("__subcommands__")
            if base_commands is not None:
                data_commands.extend(base_commands)
        data_args = deepcopy(data_args)
        data_commands = deepcopy(data_commands)
        types_namespace = merge_cls_and_parent_ns(cls, parent_frame_namespace())
        cls_annotations = cls.__dict__.get("__annotations__", {})
        cls_args: list[Arg] = []
        cls_args_extra: dict[str, _DC_Field] = {}
        cls_commands: list[type[Command]] = []
        for _name, typ in cls_annotations.items():
            if isinstance(typ, str):  # future annotations
                typ = ForwardRef(typ, is_class=True)._evaluate(types_namespace, types_namespace, recursive_guard=frozenset())
                if not typ:
                    raise TypeError(f"Cannot resolve type annotation for {_name!r} in {cls.__name__}")
            if _is_classvar(typ):
                continue
            annotations = []
            if get_origin(typ) is Annotated:
                typ, *annotations = get_args(typ)
            if _name in cls.__dict__:
                value = cls.__dict__[_name]
                if isinstance(value, _DC_Field):
                    value.type = typ
                    value.name = _name
                    if value.metadata and "flatten" in value.metadata:
                        if not isinstance(typ, type) or not issubclass(typ, Args):
                            raise TypeError(f"Flattened types for {_name!r} must be subclasses of Args")
                        cls_args.extend(typ.__args_data__)
                        cls_args_extra[_name] = value
                        # handle flatten args
                        continue
                    if value.metadata and "subcommand" in value.metadata:
                        typs = get_args(typ) or (typ,)
                        typs = [t for t in typs if t is not None]
                        if not all(isinstance(subcommand_type, type) and issubclass(subcommand_type, Command) for subcommand_type in typs):
                            raise TypeError(f"Subcommand types for {_name!r} must be subclasses of Command")
                        cls_args_extra[_name] = value
                        cls_commands.extend(typs)
                        continue
                    if value.default is not _DC_MISSING:
                        field = Field(default=value.default)
                    elif value.default_factory is not _DC_MISSING:
                        field = Field(default_factory=value.default_factory)
                    else:
                        raise ValueError(f"Dataclass Field {_name!r} must have a default value or default factory")
                elif isinstance(value, Field):
                    field = value
                else:
                    field = Field(value)
                if field.default is MISSING and field.default_factory is MISSING:
                    delattr(cls, _name)
            else:
                field = Field()
            for annotation in annotations:
                if isinstance(annotation, Doc):
                    field.description = annotation.documentation
                elif isinstance(annotation, Field):
                    field = annotation
                elif isinstance(annotation, Trigger):
                    field.trigger = annotation
            if field.multiple is not False:
                # if not field.kw_only:
                if get_origin(typ) is tuple:
                    typ = get_args(typ)[0]
                elif field.multiple != "str" or typ is not str:
                    raise TypeError(f"{_name!r} is a varpos but does not have a tuple type annotation")
                # elif get_origin(typ) is not dict:
                #     raise TypeError(f"{name!r} is a varkey but does not have a dict type annotation")
            cls_args.append(Arg(_name, typ, field))
        for _name, value in cls.__dict__.items():
            if isinstance(value, (Field, _DC_Field)) and _name not in cls_annotations:
                raise TypeError(f"{_name!r} is a Field but has no type annotation")
        all_args = data_args + cls_args
        all_commands = data_commands + cls_commands
        all_args_extra = {**data_args_extra, **cls_args_extra}
        for _arg in all_args:
            # if kw_only is not None:
            #     arg.field.kw_only = kw_only
            if separators is not None:
                _arg.field.seps = separators
        cls.__args_data__ = ArgsData(all_args, origin=cls)
        cls.__args_extra__ = all_args_extra
        cls.__subcommands__ = all_commands
        cls.__command__ = CommandConfig(
            name=name or cls.__name__.lower(),
            prefixes=prefixes,
            aliases=aliases,
            args=cls.__args_data__,
            soft_keyword=soft_keyword,
            compact_header=compact_header,
            enter_instantly=enter_instantly,
            separators=separators,
            help_text=help_text,
        )
        try:
            dcls = make_dataclass(
                cls.__name__,
                [(arg.name, arg.type_, arg.field.to_dc_field()) for arg in cls.__args_data__]
                + [(name, _DC_Field) for name in cls.__args_extra__],
                namespace=types_namespace,
                repr=True,
                kw_only=True,
            )
        except TypeError as e:
            raise TypeError(f"cannot create Args Model: {e}") from None
        cls.__init__ = dcls.__init__  # type: ignore
        if "__repr__" not in cls.__dict__:
            cls.__repr__ = dcls.__repr__  # type: ignore

    def dump(self):
        keys = {arg.name for arg in self.__args_data__} | set(self.__args_extra__.keys())
        return {k: getattr(self, k) for k in keys}

    @classmethod
    def load(cls, data: dict):
        data = data.copy()
        for _arg in cls.__args_data__:
            if _arg.name not in data:
                if not _arg.field.optional:
                    raise InvalidArgs(f"missing required argument: {_arg.name}")
                data[_arg.name] = None
        for _arg in cls.__args_extra__:
            if _arg not in data:
                data[_arg] = None
        return cls(**data)

    @classmethod
    def parse(cls, args: list[str] | None = None):
        from .main import alconna
        return alconna(cls).parse(args)


TS = TypeVar("TS", bound=Command)


def command(
    name: str | None = None,
    prefixes: Iterable[str] = (),
    aliases: Iterable[str] = (),
    soft_keyword: bool = False,
    compact_header: bool = False,
    enter_instantly: bool = True,
    separators: str = " ",
    help_text: str = "",
) -> Callable[[type[TS]], type[TS]]:
    """为子命令类添加命令配置

    Args:
        cls (type[TS]): Subcommand 类
        name (str | None): 子命令名称, 默认为类名小写
        prefixes (Iterable[str]): 子命令前缀, 默认为空
        aliases (Iterable[str]): 子命令别名, 默认为空
        soft_keyword (bool): 是否为软关键字, 默认为 False
        compact_header (bool): 是否为紧凑模式, 默认为 False
        enter_instantly (bool): 是否立即进入子命令, 默认为 True
        separators (str): 子命令分隔符, 默认为空格
        help_text (str): 子命令帮助信息, 默认为空字符串

    Returns:
        Callable[[type[TS]], type[TS]]: 返回一个装饰器函数
    """

    def decorator(cls: type[TS], /) -> type[TS]:
        cmd_name = name or cls.__name__.lower()
        cmd = CommandConfig(
            name=cmd_name,
            prefixes=prefixes,
            aliases=aliases,
            args=cls.__args_data__,
            soft_keyword=soft_keyword,
            compact_header=compact_header,
            enter_instantly=enter_instantly,
            separators=separators,
            help_text=help_text,
        )
        setattr(cls, "__command__", cmd)
        return cls

    return decorator
