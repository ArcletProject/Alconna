from typing import Any, TypeVar, get_args

from .model import Command
from .sistana import AnalyzeSnapshot

TC = TypeVar("TC", bound=Command)


def parse(model: type[TC], snap: AnalyzeSnapshot) -> TC:
    if snap.endpoint is None:
        raise ValueError("Cannot parse an undetermined snapshot")

    assigns = snap.mix.assignes
    endpoint = snap.endpoint

    def command_name(command_model: type[Command]) -> str:
        config = command_model.__command__
        return config.name if config is not None else command_model.__name__.lower()

    def find_subcommand(parent: type[Command], name: str) -> type[Command]:
        for child in parent.__subcommands__:
            if command_name(child) == name:
                return child
        raise ValueError(f"Command {name!r} is not a subcommand of {parent.__name__}")

    def find_subcommand_field(parent: type[Command], child: type[Command]) -> str:
        for name, field in parent.__args_extra__.items():
            field_types = get_args(field.type) or (field.type,)
            if child in field_types:
                return name
        raise ValueError(f"No subcommand field found for {child.__name__}")

    def restore(current: type[TC], endpoint_index: int) -> TC:
        values: dict[str, Any] = {}
        for arg_data in current.__args_data__:
            if arg_data.name in assigns:
                values[arg_data.name] = assigns[arg_data.name]
            elif not arg_data.field.no_default:
                values[arg_data.name] = arg_data.field.get_default()
            elif arg_data.field.optional:
                values[arg_data.name] = None
            else:
                raise ValueError(f"Missing required argument {arg_data.name!r} for command {current.__name__}")

        if endpoint_index >= len(endpoint):
            return current.load(values)

        child = find_subcommand(current, endpoint[endpoint_index])
        child_instance = restore(child, endpoint_index + 1)  # type: ignore
        values[find_subcommand_field(current, child)] = child_instance
        return current(**values)

    if command_name(model) != endpoint[0]:
        raise ValueError(f"Snapshot endpoint starts with {endpoint[0]!r}, not {command_name(model)!r}")
    return restore(model, 1)
