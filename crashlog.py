"""Notes about crashes and freezes, for the player to read and to send.

Nothing here sends anything. While a program runs, it keeps one small file in
the folder PLACE. If it ends well, that file goes away. If not, it becomes a
report, without names, folders or anything else about the player. clean() is
in charge of that.

This file is the same in all the games. It is kept in led-games, and
share_gamepad.py there copies it.
"""
import atexit
import faulthandler
import os
import re
import sys
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

PLACE = Path(os.environ.get("APPDATA", Path.home())) / "LED Games" / "Reports"
KEEP = 5                                 # older reports go away
BIG = 200_000                            # bytes, and then no more of them
WAIT = 5.0                               # seconds without an answer: a freeze
START = 30.0                             # the same, before the first picture
PROBLEM = "PROBLEM: "
# What Python writes by itself when a library crashes.
FATAL = ("Fatal Python error", "Windows fatal exception", "Timeout (")
OURS = r"py|pyw|pyc|pyd|dll|exe|json|wav|html|ico"


# ---- nothing about the player --------------------------------------------
def secrets() -> list[str]:
    """The names of the player and the computer, which no report may have."""
    names = [os.environ.get(name, "") for name in (
        "USERNAME", "COMPUTERNAME", "USERDOMAIN", "USERDOMAIN_ROAMINGPROFILE",
        "USER", "LOGNAME", "HOSTNAME")]
    for home in (os.environ.get("USERPROFILE", ""), str(Path.home())):
        names.append(re.split(r"[\\/]", home.rstrip("\\/"))[-1])
    return sorted({name for name in names if name.strip()}, key=len,
                  reverse=True)


def only_the_name(match: re.Match) -> str:
    """Of a path, only the name of a file of ours stays."""
    last = re.split(r"[\\/]", match[0])[-1]
    ours = re.match(rf"[\w .-]*?\.(?:{OURS})\b", last, re.I)
    return last if ours else "[folder]"


def clean(text: str) -> str:
    end = r"[^\\/:*?\"'<>|\r\n]"
    text = re.sub(rf"(?:\b[A-Za-z]:|\\\\|(?<![\w.])/(?=\w+/))[\\/]*"
                  rf"(?:{end}+[\\/]+)*{end}*", only_the_name, text)
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[address]", text)
    for name in secrets():
        text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", "[name]", text,
                      flags=re.I)
    return text


def told(frames) -> list[str]:
    """Where in the program it was: file, line and function."""
    return [f"  {Path(frame.filename).parent.name}/"
            f"{Path(frame.filename).name}, line {frame.lineno}, {frame.name}"
            if "led-" in Path(frame.filename).parent.name else
            f"  {Path(frame.filename).name}, line {frame.lineno}, "
            f"{frame.name}" for frame in frames]


# ---- the file of a running program ---------------------------------------
class Log:
    """One program that runs. Every trouble with the file itself is ignored:
    the game matters more."""

    def __init__(self, name: str, version: str) -> None:
        self.name, self.trouble, self.done = name, False, False
        self.beat, self.started = time.monotonic(), False
        self.frozen = 0.0                # since when, or 0
        self.times = 0                   # freezes that were written down
        self.notes: set[str] = set()
        self.main = threading.get_ident()
        self.window_thread = thread_number()
        self.stop = threading.Event()
        self.path = PLACE / f"running {os.getpid()}.txt"
        self.file = None
        try:
            PLACE.mkdir(parents=True, exist_ok=True)
            self.file = open(self.path, "w", encoding="utf-8")
        except OSError:
            pass
        self.write(f"{name} {version}")
        self.write(f"Date: {datetime.now():%Y-%m-%d %H:%M}")
        for line in about_system():
            self.write(line)

    def write(self, text: str) -> None:
        if self.file is None:
            return
        try:
            self.file.write(clean(text) + "\n")
            self.file.flush()
        except (OSError, ValueError):
            pass

    def fact(self, text: str) -> None:
        """Something about this computer that may matter. Said once."""
        if text not in self.notes and len(self.notes) < 40:
            self.notes.add(text)
            self.write(text)

    def problem(self, text: str, lines: list[str]) -> None:
        self.trouble = True
        self.write("\n".join([f"\n{PROBLEM}{text}", *lines]))

    def error(self, error: BaseException, where: str = "") -> None:
        """An error that nobody caught."""
        lines = told(traceback.extract_tb(error.__traceback__)[-25:])
        words = clean(" ".join(str(error).split()))[:300]
        self.problem(f"{type(error).__name__}: {words}{where}", lines)
        cause = error.__cause__ or error.__context__
        if cause and cause is not error:
            words = clean(" ".join(str(cause).split()))[:300]
            self.write("\n".join([
                f"It came from {type(cause).__name__}: {words}",
                *told(traceback.extract_tb(cause.__traceback__)[-10:])]))

    # ---- freezes ---------------------------------------------------------
    def alive(self) -> None:
        """The main loop calls this every time around."""
        self.beat, self.started = time.monotonic(), True

    def watch(self) -> None:
        """Runs beside the game and looks whether it still answers."""
        looked, canary = time.monotonic(), 0.0
        while not self.stop.wait(0.5):
            now = time.monotonic()
            if now - looked > 4:         # the computer slept
                self.beat = now
            looked = now
            if self.file and now - canary > 2:
                # If even this thread cannot run, C code writes the stacks.
                canary = now
                try:
                    if self.path.stat().st_size > BIG:
                        faulthandler.disable()   # it notes harmless things
                    faulthandler.dump_traceback_later(WAIT + 5,
                                                      file=self.file)
                except (OSError, ValueError, RuntimeError):
                    pass
            self.look(now)
        faulthandler.cancel_dump_traceback_later()

    def look(self, now: float) -> None:
        still = now - self.beat
        if self.frozen:
            if still < 1:
                self.write("It went on after "
                           f"{now - self.frozen:.0f} seconds.")
                self.frozen = 0.0
                self.mark(False)
            return
        if still < (WAIT if self.started else START):
            return
        if window_is_moved(self.window_thread):
            self.beat = now              # Windows stops us while it is moved
            return
        self.frozen = self.beat
        self.mark(True)
        if self.times < 3:
            self.times += 1
            self.problem(f"No answer for {still:.0f} seconds", self.stacks())

    def stacks(self) -> list[str]:
        """Where every thread is now."""
        names = {each.ident: each.name for each in threading.enumerate()}
        lines = []
        for number, frame in sys._current_frames().items():
            if number == threading.get_ident():
                continue
            name = "The game" if number == self.main else \
                f"Beside it, {names.get(number, 'a thread')}"
            lines += [f"{name}:", *told(traceback.extract_stack(frame)[-20:])]
        return lines

    def mark(self, frozen: bool) -> None:
        """Tells the pack that the game does not answer."""
        path = frozen_mark(os.getpid())
        try:
            if frozen:
                path.write_text("", encoding="utf-8")
            else:
                path.unlink(missing_ok=True)
        except OSError:
            pass

    # ---- the end ---------------------------------------------------------
    def end(self) -> None:
        """The program ends as it should, or its error is written down."""
        if self.done:
            return
        self.done = True
        self.stop.set()
        self.mark(False)
        try:
            faulthandler.cancel_dump_traceback_later()
            faulthandler.disable()
            if self.file:
                self.file.close()
        except (OSError, ValueError):
            pass
        if self.trouble:
            make_report(self.path)
        else:
            forget(self.path)


log: Log | None = None


def begin(name: str, version: str) -> Log:
    """From now on this program is watched."""
    global log
    log = Log(name, version)
    if log.file:
        try:
            faulthandler.enable(log.file)
        except (OSError, ValueError, RuntimeError):
            pass
    others = threading.excepthook

    def in_thread(args):
        if log and not log.done and args.exc_value \
                and args.exc_type is not SystemExit:
            log.error(args.exc_value, " (beside the game)")
        if sys.stderr:
            others(args)
    threading.excepthook = in_thread
    threading.Thread(target=log.watch, daemon=True, name="watch").start()
    atexit.register(log.end)
    return log


def fact(text: str) -> None:
    if log and not log.done:
        log.fact(text)


def alive() -> None:
    if log:
        log.alive()


class slow:
    """with slow("speech"): notes when something keeps the game waiting."""
    def __init__(self, what: str, limit: float = 0.5) -> None:
        self.what, self.limit = what, limit

    def __enter__(self):
        self.begun = time.perf_counter()
        return self

    def __exit__(self, *_):
        self.took = time.perf_counter() - self.begun
        if self.took > self.limit:
            fact(f"Slow: {self.what} took {self.took:.1f} seconds")
        return False


# ---- Windows -------------------------------------------------------------
def about_system() -> list[str]:
    lines = []
    if hasattr(sys, "getwindowsversion"):
        now = sys.getwindowsversion()
        lines.append(f"Windows: {now.major}.{now.minor}.{now.build}")
    lines.append("Python: " + ".".join(map(str, sys.version_info[:3])))
    game = sys.modules.get("pygame")
    if game and hasattr(game, "version"):
        lines.append(f"pygame: {game.version.ver}, SDL: "
                     + ".".join(map(str, game.version.SDL)))
    lines.append("Installed: " + (
        "yes" if getattr(sys, "frozen", False) else "no, from source"))
    return lines


def thread_number() -> int:
    if sys.platform != "win32":
        return 0
    import ctypes
    return ctypes.windll.kernel32.GetCurrentThreadId()


def window_is_moved(thread: int) -> bool:
    """While somebody moves a window or has its menu open, Windows lets no
    program go on. That is no freeze."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    class Info(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("flags", wintypes.DWORD),
                    *((name, wintypes.HWND) for name in (
                        "active", "focus", "capture", "menu", "move",
                        "caret")), ("place", wintypes.RECT)]
    info = Info(size=ctypes.sizeof(Info))
    if not ctypes.windll.user32.GetGUIThreadInfo(thread, ctypes.byref(info)):
        return False
    return bool(info.flags & (0x2 | 0x4 | 0x8 | 0x10))


# ---- reports -------------------------------------------------------------
def frozen_mark(process: int) -> Path:
    return PLACE / f"frozen {process}.txt"


def is_frozen(process: int) -> bool:
    return frozen_mark(process).exists()


def window_hangs(process: int) -> bool:
    """Does Windows itself say that a window of this program is stuck?"""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes
    user, found = ctypes.windll.user32, []
    user.IsHungAppWindow.argtypes = [wintypes.HWND]

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def look(window, _):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(wintypes.HWND(window),
                                      ctypes.byref(owner))
        if owner.value == process and user.IsWindowVisible(
                wintypes.HWND(window)) and user.IsHungAppWindow(window):
            found.append(window)
        return True
    user.EnumWindows(look, 0)
    return bool(found)


def only_paused(path: Path) -> bool:
    """Did it go on by itself after every problem in this report?"""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    problems = [line for line in text.split("\n")
                if line.startswith(PROBLEM)]
    return bool(problems) and all("No answer" in line for line in problems) \
        and text.count("It went on after") >= len(problems)


def forget(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def make_report(path: Path) -> Path | None:
    """The file of a program that has ended becomes a report."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        # "Mary's game" can be no name of a file, and no name of ours has more.
        name = re.sub(r"[^\w .-]", "", text.split("\n")[0]) or "LED Games"
        stamp = datetime.fromtimestamp(path.stat().st_mtime)
        target = PLACE / f"new {stamp:%Y-%m-%d %H.%M.%S} {name}.txt"
        path.replace(PLACE / f"{path.stem} done.txt")
        target.write_text(clean(text).strip() + "\n", encoding="utf-8")
        forget(PLACE / f"{path.stem} done.txt")
    except OSError:
        return None
    for old in all_reports()[KEEP:]:
        forget(old)
    return target


def all_reports() -> list[Path]:
    """The newest first."""
    try:
        found = [path for path in PLACE.glob("*.txt")
                 if path.name.startswith(("new ", "report "))]
    except OSError:
        return []
    return sorted(found, key=lambda path: path.name.split(" ", 1)[1],
                  reverse=True)


def collect() -> None:
    """Look after programs that ended without a word, as in a crash.

    Windows does not let us rename a file that a program still has open, so
    those that are running are left alone.
    """
    try:
        files = list(PLACE.glob("running *.txt"))
    except OSError:
        return
    for path in files:
        if log and path == log.path:
            continue
        ended = path.with_name(path.name.replace("running", "ended"))
        try:
            path.replace(ended)
            text = ended.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        forget(frozen_mark(int(re.sub(r"\D", "", path.stem) or 0)))
        if PROBLEM in text or any(words in text for words in FATAL):
            make_report(ended)
        else:
            forget(ended)                # the power went out, or the like


def new_reports(*names: str) -> list[Path]:
    """Reports that nobody has been asked about, of these games or all."""
    return [path for path in all_reports() if path.name.startswith("new ")
            and (not names or title_of(path) in names)]


def title_of(path: Path) -> str:
    """LED Chess, from: report 2026-12-31 08.42.10 LED Chess 1.5.0.txt"""
    return " ".join(path.stem.split(" ")[3:-1])


def seen(path: Path) -> Path:
    """The player was asked about it. It is offered no second time."""
    if not path.name.startswith("new "):
        return path
    target = path.with_name("report " + path.name.split(" ", 1)[1])
    try:
        path.replace(target)
        return target
    except OSError:
        return path


def without_problem(name: str, version: str, words: str) -> Path | None:
    """A report that only tells about the computer, or about an exit code."""
    path = PLACE / f"ended {os.getpid()} {time.monotonic_ns()}.txt"
    facts = sorted(log.notes) if log else []
    try:
        PLACE.mkdir(parents=True, exist_ok=True)
        path.write_text(clean("\n".join([
            f"{name} {version}", f"Date: {datetime.now():%Y-%m-%d %H:%M}",
            *about_system(), *facts, "", words])), encoding="utf-8")
    except OSError:
        return None
    return make_report(path)
