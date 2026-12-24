import sys
from typing import TextIO

from src.schemas import TraceEvent


class ConsoleTraceSink:
    """Writes formatted TraceEvent lines to a text stream."""

    def __init__(self, stream: TextIO | None = None) -> None:
        self._stream = stream if stream is not None else sys.stdout

    def emit(self, event: TraceEvent) -> None:
        tool_part = f" ({event.tool_name})" if event.tool_name is not None else ""
        self._stream.write(f"[turn {event.turn}] {event.kind}{tool_part}: {event.summary}\n")
        self._stream.flush()
