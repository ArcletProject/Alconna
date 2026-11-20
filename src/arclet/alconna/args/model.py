import dataclasses as dc
import typing
from collections.abc import Callable
from copy import deepcopy
from typing import (
    TYPE_CHECKING,
    Annotated,
    Any,
    ClassVar,
    Concatenate,
    ForwardRef,
    Generic,
    ParamSpec,
    TypeVar,
    TypeVarTuple,
    dataclass_transform,
    get_args,
    get_origin,
)
from typing_extensions import Doc

from tarina.signature import merge_cls_and_parent_ns, parent_frame_namespace

from ..exceptions import InvalidArgs
from .core import MISSING, Arg, Field, TAValue, Trigger
from .receiver import Rx

_P = ParamSpec("_P")
_T = TypeVar("_T")
Ts = TypeVarTuple("Ts")
Ts1 = TypeVarTuple("Ts1")


def _arg_init_wrapper(func: Callable[_P, Field[_T]]):
    def _wrapper(builder: "ArgsData[*Ts1]", name: str) -> Callable[Concatenate[TAValue[_T], _P], "ArgsData[*Ts1, _T]"]:
        """Wrapper for creating Args with a specific name and type."""
        return lambda type_, *args, **kwargs: builder.__lshift__(Arg(name, type_, func(*args, **kwargs)))

    return _wrapper


wrapper = _arg_init_wrapper(Field)


def _arg_init_wrapper1(func: Callable[_P, Field[_T]]):
    def _wrapper(name: str) -> Callable[Concatenate[TAValue[_T], _P], "ArgsData[_T]"]:
        return lambda type_, *args, **kwargs: ArgsData([Arg(name, type_, func(*args, **kwargs))])

    return _wrapper


wrapper1 = _arg_init_wrapper1(Field)


class ArgsData(Generic[*Ts]):
    __slots__ = ("_optional_count", "_origin", "_data", "_count")

    def __init__(self, args: list[Arg[Any]] | None = None, origin: type | None = None):
        self._origin = origin
        self._optional_count = 0
        self._data: list[Arg[Any]] = args if args is not None else []
        self._count = len(self._data)
        self._fresh()

    def _fresh(self):
        normal = []
        vars_positional: list[Arg[Any]] = []
        self._optional_count = 0
        for arg in self._data:
            if arg.field.multiple is not False:
                vars_positional.append(arg)
            else:
                normal.append(arg)
            if arg.field.optional:
                self._optional_count += 1
            elif not arg.field.no_default:
                self._optional_count += 1
        normal.extend(vars_positional)
        self._data = normal

    def __iter__(self):
        return iter(self._data)

    def __bool__(self):
        return bool(self._data)

    def __str__(self):
        return f"Args({', '.join([f'{arg}' for arg in self._data])})" if self.data else "Empty"

    def __len__(self):
        return self._count

    def __eq__(self, value: object, /) -> bool:
        if not isinstance(value, ArgsData):
            return False
        return self._data == value._data

    def __repr__(self):
        return repr(self._data)

    def __lshift__(self: "ArgsData[*Ts1]", arg: Arg[_T]) -> "ArgsData[*Ts1, _T]":
        self._data.append(arg)
        self._fresh()
        return self  # type: ignore

    def __getattr__(self, item: str):
        return wrapper(self, item)


def _is_classvar(a_type):
    # This test uses a typing internal class, but it's the best way to
    # test if this is a ClassVar.
    return a_type is typing.ClassVar or (type(a_type) is typing._GenericAlias and a_type.__origin__ is typing.ClassVar)  # type: ignore


def arg(
    *,
    default: Any | MISSING = MISSING,
    default_factory: Any | MISSING = MISSING,
    init: bool = True,
    trigger: str | Trigger | None = None,
    show: str | None = None,
    completion: Callable[[], str | list[str] | None] | None = None,
    unmatch_tips: Callable[[Any], str] | None = None,
    missing_tips: Callable[[], str] | None = None,
    help_text: str | None = None,
    seps: str = " ",
    action: Rx[Any] | None = None,
    multiple: bool | int | typing.Literal["+", "*", "str"] = False,
    optional: bool = False,
    hidden: bool = False,
    wildcard: bool = False,
) -> "Any":
    trig = Trigger(trigger) if isinstance(trigger, str) else trigger
    return Field(
        default,
        default_factory,
        trig,
        show,
        completion,
        unmatch_tips,
        missing_tips,
        help_text,
        seps,
        optional,
        hidden,
        multiple,
        wildcard,
        action,
    )


@dataclass_transform(field_specifiers=(arg,), kw_only_default=True)
class ArgsMeta(type):
    def __new__(
        mcs,
        name: str,
        bases: tuple[type, ...],
        namespace: dict[str, Any],
        *,
        seps: str | None = None,
        **kwargs,
    ):
        cls: type[Args] = super().__new__(mcs, name, bases, namespace, **kwargs)  # type: ignore
        data_args = []
        for b in cls.__mro__[-1:0:-1]:
            base_args: ArgsData | None = b.__dict__.get("__args_data__")
            if base_args is not None:
                data_args.extend(base_args)
        data_args = deepcopy(data_args)
        types_namespace = merge_cls_and_parent_ns(cls, parent_frame_namespace())
        cls_annotations = cls.__dict__.get("__annotations__", {})
        cls_args: list[Arg] = []
        for name, typ in cls_annotations.items():
            if isinstance(typ, str):  # future annotations
                typ = ForwardRef(typ, is_class=True)._evaluate(types_namespace, types_namespace, recursive_guard=frozenset())
            if _is_classvar(typ):
                continue
            if name not in cls.__dict__:
                field = Field()
            else:
                field = cls.__dict__[name]
                if isinstance(field, dc.Field):
                    if field.default is not dc.MISSING:
                        field = Field(default=field.default)
                    elif field.default_factory is not dc.MISSING:
                        field = Field(default_factory=field.default_factory)
                    else:
                        raise ValueError(f"Dataclass Field {name!r} must have a default value or default factory")
                elif not isinstance(field, Field):
                    field = Field(field)
                if field.default is MISSING and field.default_factory is MISSING:
                    delattr(cls, name)
            if get_origin(typ) is Annotated:
                typ, *annotations = get_args(typ)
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
                    raise TypeError(f"{name!r} is a varpos but does not have a tuple type annotation")
                # elif get_origin(typ) is not dict:
                #     raise TypeError(f"{name!r} is a varkey but does not have a dict type annotation")
            cls_args.append(Arg(name, typ, field))
        for name, value in cls.__dict__.items():
            if isinstance(value, Field) and name not in cls_annotations:
                raise TypeError(f"{name!r} is a Field but has no type annotation")
        all_args = data_args + cls_args
        for arg in all_args:
            # if kw_only is not None:
            #     arg.field.kw_only = kw_only
            if seps is not None:
                arg.field.seps = seps
        cls.__args_data__ = ArgsData(all_args, origin=cls)
        try:
            dcls = dc.make_dataclass(
                cls.__name__,
                [(arg.name, arg.type_, arg.field.to_dc_field()) for arg in cls.__args_data__],
                namespace=types_namespace,
                repr=True,
                kw_only=True,
            )
        except TypeError as e:
            raise TypeError(f"cannot create Args Model: {e}") from None
        cls.__init__ = dcls.__init__  # type: ignore
        if "__repr__" not in cls.__dict__:
            cls.__repr__ = dcls.__repr__  # type: ignore
        return cls

    #
    # def __getattr__(self, item: str):
    #     return wrapper1(item)
    #
    # def __lshift__(self, other: Arg[_T]):
    #     return ArgsData[_T]([other])  # type: ignore


class Args(metaclass=ArgsMeta):
    __args_data__: ClassVar[ArgsData]

    if not TYPE_CHECKING:

        def __init__(self, **kwargs):  # for pycharm type check
            pass

    def dump(self):
        return {arg.name: getattr(self, arg.name) for arg in self.__args_data__}

    @classmethod
    def load(cls, data: dict):
        data = data.copy()
        for arg in cls.__args_data__:
            if arg.name not in data:
                if not arg.field.optional:
                    raise InvalidArgs(f"missing required argument: {arg.name}")
                data[arg.name] = None
        return cls(**data)
