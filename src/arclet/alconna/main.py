import sys

from dataclasses import dataclass
from pathlib import Path
from typing import Generic

from .parser import TC, parse
from .sistana import Buffer, analyze
from .sistana.analyzer import LoopflowExitReason
from .transform import build


def handle_argv():
    path = Path(sys.argv[0])
    if str(path) == ".":
        path = path.absolute()
    head = path.stem
    if head == "__main__":
        head = path.parent.stem
    return head


@dataclass
class alconna(Generic[TC]):
    model: type[TC]

    def __post_init__(self):
        self.pattern = build(self.model)

    def parse(self, args: list[str] | None = None):
        if args is None:
            head = handle_argv()
            argv = [(f"\"{arg}\"" if any(arg.count(sep) for sep in self.pattern.separators) else arg) for arg in sys.argv[1:]]
            if head != self.pattern.header:
                args = [self.pattern.separators.join(argv)]
            else:
                args = [self.pattern.separators.join([head] + argv)]
        buffer = Buffer(args)
        analyzer, snapshot, exit_reason = analyze(self.pattern, buffer)
        if exit_reason != LoopflowExitReason.completed:
            raise ValueError(f"Parsing failed with reason: {exit_reason}")
        return parse(self.model, snapshot)
