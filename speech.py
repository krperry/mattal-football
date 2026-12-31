"""Speech through a screen reader, or through Windows. It never raises.

A screen reader may be closed, updated or broken while a game runs. Then the
next one that works speaks. One support file that does not load must not
take the others away, so each is tried alone.

This file is the same in all the games. It is kept in led-games, and
share_gamepad.py there copies it.
"""
import sys
import time
from typing import Any, Callable

import crashlog

AGAIN = 5.0                              # seconds before all are tried again


class Speech:
    def __init__(self, find: Callable[[], list] | None = None) -> None:
        self.find = find or find_outputs
        self.outputs = self.find()
        self.tried = time.monotonic()
        self.told = ""
        if not self.outputs:
            crashlog.fact("Speech: none was found")

    @staticmethod
    def name(output: Any) -> str:
        return str(getattr(output, "name", type(output).__name__))

    @staticmethod
    def works(output: Any) -> bool:
        if not hasattr(output, "is_active"):
            return True
        try:
            return bool(output.is_active())
        except Exception:
            return False

    def now(self, without: tuple = ()) -> Any:
        """What speaks now, or None."""
        for output in self.outputs:
            if output not in without and self.works(output):
                name = self.name(output)
                if name != self.told:
                    self.told = name
                    crashlog.fact(f"Speech: {name}")
                return output
        return None

    def attempt(self, what: str, work: Callable[[Any], None]) -> None:
        """Do it with the first one that can."""
        failed: tuple = ()
        while True:
            with crashlog.slow(f"looking for {what}"):
                output = self.now(failed)
            if output is None:
                break
            try:
                with crashlog.slow(f"{what} with {self.name(output)}"):
                    work(output)
                return
            except Exception as error:
                crashlog.fact(f"{self.name(output)} failed: "
                              f"{type(error).__name__}")
                failed += (output,)
        if time.monotonic() - self.tried > AGAIN:
            self.tried = time.monotonic()
            self.outputs = self.find()   # it may have been started again

    def speak(self, text: str, interrupt: bool = True) -> None:
        self.attempt("speech", lambda output: output.speak(
            text, interrupt=interrupt))

    def reader_running(self) -> bool:
        """A screen reader, as opposed to plain Windows speech."""
        output = self.now()
        return output is not None and self.name(output) != "sapi5"

    def hush(self) -> None:
        def work(output):
            if hasattr(output, "silence"):
                output.silence()
        self.attempt("silence", work)


def find_outputs() -> list:
    """Every kind of speech that this computer has."""
    try:
        import accessible_output2
        from accessible_output2.outputs import auto
    except Exception as error:
        trouble("accessible_output2", error)
        return []
    if not hasattr(accessible_output2, "get_output_classes"):
        return [auto.Auto()]             # on a phone, and in tests
    found = []
    for kind in accessible_output2.get_output_classes():
        if kind is auto.Auto:
            continue
        try:
            found.append(kind())
        except Exception as error:       # most are just not installed
            if type(error).__name__ != "OutputError":
                trouble(kind.__name__, error)
    return found


def trouble(name: str, error: Exception) -> None:
    crashlog.fact(f"{name} did not load: {type(error).__name__}")
    if sys.stderr:
        print(f"No {name}:", error, file=sys.stderr)


def make_speaker() -> tuple[Callable, Callable, Callable]:
    """Returns three functions: speak, whether a screen reader is running,
    and be quiet."""
    voice = Speech()
    return voice.speak, voice.reader_running, voice.hush
