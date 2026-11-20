from elaina_segment import Buffer

from .analyzer import Analyzer as Analyzer
from .analyzer import LoopflowExitReason as LoopflowExitReason
from .err import CaptureRejected as CaptureRejected
from .err import ParseCancelled as ParseCancelled
from .err import ParsePanic as ParsePanic
from .err import ReasonableParseError as ReasonableParseError
from .err import ReceivePanic as ReceivePanic
from .err import RegexMismatch as RegexMismatch
from .err import Rejected as Rejected
from .err import TransformPanic as TransformPanic
from .err import UnexpectedType as UnexpectedType
from .err import ValidateRejected as ValidateRejected
from .fragment import Fragment as Fragment
from .model import AnalyzeSnapshot as AnalyzeSnapshot
from .model import Capture as Capture
from .model import CaptureResult as CaptureResult
from .model import Mix as Mix
from .model import ObjectCapture as ObjectCapture
from .model import OptionPattern as OptionPattern
from .model import PlainCapture as PlainCapture
from .model import Preset as Preset
from .model import RegexCapture as RegexCapture
from .model import SimpleCapture as SimpleCapture
from .model import SubcommandPattern as SubcommandPattern
from .model import Track as Track


def analyze(
    pattern: SubcommandPattern,
    buffer: Buffer,
    complete_on_determined: bool = False,
):
    snapshot = pattern.prefix_entrypoint
    analyzer = Analyzer(complete_on_determined)

    exit_reason = analyzer.loopflow(snapshot, buffer)

    return analyzer, snapshot, exit_reason
