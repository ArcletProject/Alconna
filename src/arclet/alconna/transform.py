from .args import Arg
from .args.core import MISSING
from .model import Command
from .sistana import Fragment, SubcommandPattern
from .utils import Value


def _transform(arg: Arg) -> Fragment:
    default_ = arg.field.get_default()
    return Fragment(
        arg.name,
        arg.field.multiple is not False,
        Value(default_) if default_ is not MISSING else None,
        arg.field.seps,
        type=Value(arg.type_),
    )


def build(model: type[Command], parent: SubcommandPattern | None = None):
    args = model.__args_data__
    comm = model.__command__
    normal_args = [arg for arg in args if not arg.field.trigger]
    if comm:
        if parent:
            pattern = parent.subcommand(
                comm.name,
                *[_transform(arg) for arg in normal_args],
                aliases=comm.aliases,
                separators=comm.separators,
                compact_header=comm.compact_header,
                enter_instantly=comm.enter_instantly,
                soft_keyword=comm.soft_keyword,
            )
        else:
            pattern = SubcommandPattern.build(
                comm.name,
                *[_transform(arg) for arg in normal_args],
                prefixes=comm.prefixes,
                separators=comm.separators,
                compact_header=comm.compact_header,
                enter_instantly=comm.enter_instantly,
                soft_keyword=comm.soft_keyword,
            )
    else:
        if parent:
            pattern = parent.subcommand(
                model.__name__.lower(),
                *[_transform(arg) for arg in normal_args],
            )
        else:
            pattern = SubcommandPattern.build(
                model.__name__.lower(),
                *[_transform(arg) for arg in normal_args],
            )
    for _arg in args:
        trigger = _arg.field.trigger
        if trigger:
            pattern.option(
                trigger.name,
                _transform(_arg),
                aliases=list(trigger.aliases),
                compact_header=trigger.compact,
                separators=trigger.seps,
                allow_duplicate=_arg.field.multiple is not False,
            )
    for _cmd in model.__subcommands__:
        build(_cmd, pattern)
    return pattern
