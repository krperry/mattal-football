"""What the pack and the single games share: settings, reports and updates.

A game knows whether it was installed alone. The pack tells its games so
through PACK_NAME in the environment, with its settings for all of them. A
game follows these until the player changes the same line in the game itself.
Alone, a game has the lines for updates and reports. In the pack, the pack
has them.

This file is the same in all the games. It is kept in led-games, and
share_gamepad.py there copies it.
"""
import json
import os
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote

import pygame

import crashlog
import dialog
import gamepad
import updates

ADDRESS = "games.crash@blinksoft.com"    # where players send reports
PACK_NAME = "LED_GAMES_PACK"
PHONE = gamepad.PHONE                    # the Android app has its own menus

BLIND, OPENING, CONTROLLERS, VIBRATION, LOOK = (
    "Sounds for blind players", "Opening announcement", gamepad.CONTROLLERS,
    gamepad.SWITCH, "Look for updates at the start")
CHECK, REPORT, FOLDER = ("Check for updates", "Send a problem report",
                         "Open the log folder")
ON_OFF = "on", "off"

READ, SAVE, WRITE, DELETE, CANCEL = (
    "Read the report", "Save a copy", "Write the email", "Delete the report",
    "Cancel")
PROMISE = (
    "This report has only information about the crash. Your name, your files "
    "and other personal information are not in it. When you send the email, "
    "we get the crash information and your email address, with the name that "
    "your email program shows. Nothing is sent until you send it yourself.")


# ---- alone or in the pack ------------------------------------------------
def pack() -> dict | None:
    """What the pack told this game, or None if it was started alone."""
    try:
        found = json.loads(os.environ[PACK_NAME])
        return found if isinstance(found.get("settings"), dict) else None
    except (KeyError, ValueError, AttributeError):
        return None


def alone() -> bool:
    return not PHONE and pack() is None


def pack_words(settings: dict[str, str], reset: int = 0) -> dict[str, str]:
    """For the environment of a game that the pack or Card Table starts."""
    return {PACK_NAME: json.dumps({"settings": settings, "reset": reset})}


# ---- settings that follow the pack ---------------------------------------
def plain_values() -> dict[str, str]:
    """What the lines are when nobody has changed anything."""
    return {BLIND: "on", OPENING: "on", LOOK: "off",
            CONTROLLERS: "on" if PHONE else "off",
            VIBRATION: "on" if gamepad.Vibration().on else "off"}


def start_values() -> dict[str, str]:
    """The same in this game, if it has no choice of its own."""
    told = (pack() or {}).get("settings", {})
    return {name: told[name] if told.get(name) in ON_OFF else value
            for name, value in plain_values().items()}


def reset_number(saved: dict | None = None) -> int:
    """The pack counts how often the player made all the games follow it."""
    number = (pack() or saved or {}).get("reset", 0)
    return number if type(number) is int else 0


def open_choices(saved: dict) -> tuple[dict[str, str], set[str]]:
    """The values of the lines that follow, and those of the game's own."""
    known = {name: saved[name] for name in plain_values()
             if isinstance(saved.get(name), str) and saved[name] in ON_OFF}
    here = saved.get("reset", 0)
    if pack() and here != reset_number():
        own = set()
    elif isinstance(saved.get("own"), list):
        own = {name for name in known if name in saved["own"]}
    else:                                # saved by an older version
        plain = plain_values()
        own = {name for name in known if known[name] != plain[name]}
    return {**start_values(), **{name: known[name] for name in own}}, own


def to_save(chosen: dict, own: set[str], saved: dict | None = None) -> dict:
    """The choices for the file. A line that follows is left out."""
    lines = plain_values()
    return {**{name: value for name, value in chosen.items()
               if name not in lines or name in own},
            "own": sorted(own), "reset": reset_number(saved)}


def options() -> dict[str, tuple]:
    """More choices for the settings of a game."""
    found = {VIBRATION: (ON_OFF, "on")}
    return found if PHONE else {CONTROLLERS: (ON_OFF, "off"), **found}


def look_option() -> dict[str, tuple]:
    return {LOOK: (ON_OFF, "off")} if alone() else {}


# ---- small things that must never end a game -----------------------------
def screen_size() -> tuple[int, int]:
    """Windows may list no screen, such as in a remote session."""
    try:
        return pygame.display.get_desktop_sizes()[0]
    except (IndexError, pygame.error):
        return 1280, 800


def open_sound(rate: int, size: int, channels: int, buffer: int) -> bool:
    """Open the sound device, or go on in silence. Football and Baseball
    use this. The others have it in shell.py."""
    pygame.mixer.pre_init(rate, size, channels, buffer)
    try:
        pygame.mixer.init()
        return True
    except pygame.error:
        crashlog.fact("The sound device did not open")
    before = os.environ.get("SDL_AUDIODRIVER")
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    try:
        pygame.mixer.init()
    finally:
        if before is None:
            del os.environ["SDL_AUDIODRIVER"]
        else:
            os.environ["SDL_AUDIODRIVER"] = before
    return False


NO_SOUND = ("The sound device did not open, so there are no game sounds. "
            "Check your speakers or headphones, then start the game again. ")


def open_page(address: str) -> bool:
    try:
        return bool(webbrowser.open(address))
    except (OSError, webbrowser.Error):
        return False


def open_file(path: Path | str) -> bool:
    """As if somebody opened it in Windows."""
    try:
        os.startfile(path)
        return True
    except (OSError, AttributeError):
        return False


def save_file(path: Path, data: dict) -> None:
    """Write a new file, then swap it in, so a crash cannot damage it."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        new = path.with_suffix(".new")
        new.write_text(json.dumps(data, indent=1), encoding="utf-8")
        os.replace(new, path)
    except OSError:
        pass                             # it still works for this session


# ---- the lines of a single game ------------------------------------------
class Extras:
    """What one program has to do besides its game."""

    def __init__(self, app: Any, name: str, version: str, folder: str,
                 offers: tuple[str, ...] = ()) -> None:
        """offers: only reports of these names. The pack takes all."""
        self.app, self.name, self.version = app, name, version
        self.folder, self.offers = folder, offers
        self.newer: updates.Newer | None = None
        self.found: list = []            # by the thread that looks
        self.asked = False

    def actions(self) -> dict[str, Callable]:
        return {CHECK: self.check, REPORT: self.report,
                FOLDER: self.open_folder}

    def words(self, line: str) -> str:
        """How a menu line reads now."""
        return f"Update to {self.newer.version}" \
            if line == CHECK and self.newer else line

    # ---- all the time ----------------------------------------------------
    def begin(self) -> None:
        """Look for updates, if the player turned that on."""
        def work():
            try:
                self.found.append(updates.look(self.folder, self.version))
            except updates.Trouble:
                pass                     # nobody asked just now
        threading.Thread(target=work, daemon=True, name="updates").start()

    def step(self, quiet: bool) -> None:
        """Called in the main loop. quiet: nothing talks or plays now."""
        if not quiet:
            return
        if not self.asked:
            self.asked = True
            waiting = crashlog.new_reports(*self.offers)
            if waiting:
                self.offer(waiting[0])
                return
        if self.found:
            self.newer = self.found.pop()
            if self.newer:
                self.app.say(f"Version {self.newer.version} of {self.name} "
                             f"is ready. To get it, choose "
                             f"{self.words(CHECK)}{self.where()}.")

    def look_again(self) -> None:
        """A program that we started has ended with a problem."""
        crashlog.collect()
        self.asked = False

    def where(self) -> str:
        return " in Settings" if not self.offers else " in the main menu"

    # ---- reports ---------------------------------------------------------
    def open_folder(self) -> None:
        try:
            crashlog.PLACE.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        if not open_file(crashlog.PLACE):
            self.app.say("The folder could not be opened.")

    def report(self) -> None:
        """The player chose the line."""
        found = [path for path in crashlog.all_reports()
                 if not self.offers or crashlog.title_of(path) in self.offers]
        path = found[0] if found else crashlog.without_problem(
            self.name, self.version, "No crash was written down.")
        if path is None:
            self.app.say("The report could not be written.")
            return
        self.offer(path, bool(found))

    def offer(self, path: Path, crash: bool = True) -> None:
        """Let the player read, save, send or delete a report."""
        path = crashlog.seen(path)
        about = crashlog.title_of(path) or "The game"
        what = ("did not answer for a while, and then went on"
                if crashlog.only_paused(path) else
                "stopped because of a problem")
        text = (f"{about} {what}. " if crash else "") + PROMISE
        buttons = [READ, SAVE, WRITE, DELETE, CANCEL]
        window = dialog.Dialog(self.app, "Problem report", text, buttons)
        while True:
            pressed = window.run()
            if pressed == READ:
                window.text = ("The report is open in Notepad. If you take "
                               "out lines, save it there." if read(path)
                               else "The report could not be opened.")
            elif pressed == SAVE:
                window.text = save_copy(path)
            elif pressed == WRITE:
                window.text = write_email(path, self.app)
            elif pressed == DELETE:
                sure = dialog.Dialog(self.app, "Delete the report?", "It "
                                     "cannot be brought back.",
                                     ["Yes", "No"], at=1).run()
                if sure == "Yes":
                    crashlog.forget(path)
                    self.app.say("The report is deleted.")
                    return
                window.text = "The report is still here."
            else:
                self.app.say("Nothing was sent. The report stays on this "
                             "computer.")
                return
            if not self.app.running:
                return

    # ---- updates ---------------------------------------------------------
    def check(self) -> None:
        """Look for a newer version, and offer it."""
        newer = self.newer
        if not newer:
            done: list = []

            def work():
                try:
                    done.append(updates.look(self.folder, self.version))
                except updates.Trouble as trouble:
                    done.append(trouble)
                except Exception as error:
                    crashlog.fact(f"Updates: {type(error).__name__}")
                    done.append(updates.Trouble(
                        "It could not be found out."))
            threading.Thread(target=work, daemon=True,
                             name="updates").start()

            def step(window):
                if done:
                    window.pressed = "done"
            if dialog.Dialog(self.app, CHECK, "Looking for a new version.",
                             [CANCEL], step).run() != "done":
                self.app.say("Stopped.")
                return
            if isinstance(done[0], updates.Trouble):
                self.app.say(str(done[0]))
                return
            newer = self.newer = done[0]
        if not newer:
            self.app.say("You have the newest version, "
                         f"{self.version}.")
            return
        size = f"{newer.size / 1e6:.0f} megabytes"
        buttons = ["Install it", "What is new", "Not now"]
        text = (f"Version {newer.version} is ready. You have "
                f"{self.version}. The download has {size}. Your scores and "
                "settings stay.")
        if not updates.can_install():
            buttons.remove("Install it")
            text += " This copy runs from its source code, so get it there."
        window = dialog.Dialog(self.app, self.words(CHECK), text, buttons)
        while True:
            pressed = window.run()
            if pressed == "What is new":
                window.text = "The page is open in your web browser." \
                    if open_page(newer.page) else \
                    "The web browser could not be opened."
            elif pressed == "Install it":
                self.get(newer)
                return
            else:
                self.app.say("Nothing was installed.")
                return

    def get(self, newer: updates.Newer) -> None:
        state: dict[str, Any] = {"part": 0.0, "go": True}

        def progress(part: float) -> bool:
            state["part"] = part
            return state["go"]

        def work():
            try:
                state["path"] = updates.download(newer, progress)
            except updates.Trouble as trouble:
                state["trouble"] = str(trouble)
            except Exception as error:
                crashlog.fact(f"Download: {type(error).__name__}")
                state["trouble"] = "The download did not work."
            state["done"] = True
        threading.Thread(target=work, daemon=True, name="download").start()
        told = [0]

        def step(window):
            if state.get("done"):
                window.pressed = "done"
                return
            percent = int(state["part"] * 100)
            # Seen all the time, and said at each quarter.
            aloud = percent // 25 > told[0]
            told[0] = max(told[0], percent // 25)
            text = f"Downloading, {percent} percent."
            if text != window.text:
                window.change(text, aloud=aloud)
        pressed = dialog.Dialog(self.app, f"Update to {newer.version}",
                                "Downloading, 0 percent.", ["Stop"],
                                step).run()
        if pressed != "done":
            state["go"] = False
            self.app.say("The download was stopped. Nothing was installed.")
            return
        if state.get("trouble") or not state.get("path"):
            self.app.say(state.get("trouble") or "Nothing was installed.")
            return
        try:
            updates.install(state["path"])
        except updates.Trouble as trouble:
            self.app.say(str(trouble))
            return
        self.app.say(f"Installing. {self.name} closes now, and opens again "
                     "when it is done.")
        self.app.running = False


def read(path: Path) -> bool:
    try:
        subprocess.Popen(["notepad.exe", str(path)])
        return True
    except OSError:
        return open_file(path)


def documents() -> Path:
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        place = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
        # 5 is the folder Documents, wherever the player has it.
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0,
                                                  place) == 0:
            return Path(place.value)
    return Path.home()


def save_copy(path: Path) -> str:
    try:
        target = documents() / f"Problem {path.name.split(' ', 1)[1]}"
        target.write_bytes(path.read_bytes())
    except OSError:
        return "The copy could not be saved."
    return f"Saved in your Documents folder, as {target.name}."


def write_email(path: Path, app: Any) -> str:
    """Copy the report and open an email. The player sends it, not we."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "The report could not be read."
    try:
        pygame.scrap.put_text(text)
        copied = pygame.scrap.get_text().split() == text.split()
    except (pygame.error, AttributeError):
        copied = False
    first = text.split("\n")[0].strip()
    what = next((line for line in text.split("\n")
                 if line.startswith(crashlog.PROBLEM)), "")
    body = [first, what[:200], "", "What were you doing when it happened?",
            "", ""]
    body.append("Press Control+V on the next line to paste the report."
                if copied else "Please attach the report, which is in the "
                "log folder of the game.")
    address = (f"mailto:{ADDRESS}?subject={quote('Problem with ' + first)}"
               f"&body={quote(chr(13) + chr(10)).join(map(quote, body))}")
    if open_file(address):
        return (("The report is copied. " if copied else "")
                + "Your email program opens. " + (
                    "Press Control+V there to paste the report, and send "
                    "the email. " if copied else "")
                + f"If no email opened, write to {ADDRESS}.")
    return (f"There is no email program. Write to {ADDRESS}. " + (
        "The report is copied, so you can paste it with Control+V."
        if copied else f"The report is {path.name}, in the log folder."))


# ---- running a program ---------------------------------------------------
def attach(app: Any, extras: Extras | None) -> None:
    """Do our work in the loop of the app, which calls update()."""
    update = app.update

    def update_and_more(seconds: float) -> None:
        crashlog.alive()
        update(seconds)
        if extras and app.running:
            extras.step(app.page == "Main menu"
                        and not getattr(app, "welcoming", False)
                        and not app.pending and app.deaf <= 0
                        and not getattr(app, "playing", None))
    app.update = update_and_more


def run(make_app: Callable[[], Any], name: str, version: str, folder: str
        ) -> None:
    """Run a game, and write down why if it stops."""
    if PHONE:
        gamepad.install(folder)
        make_app().run()
        return
    crashlog.collect()
    log = crashlog.begin(name, version)
    app, well = None, False
    pump = pygame.event.pump

    def pump_and_tell():                 # Card Table waits with this
        crashlog.alive()
        pump()
    pygame.event.pump = pump_and_tell
    try:
        gamepad.install(folder)
        app = make_app()
        if alone():
            if not getattr(app, "IS_PACK", False):
                app.extras.offers = (name, *getattr(app, "REPORTS", ()))
            attach(app, app.extras)
            if app.extras_on(LOOK):
                app.extras.begin()
        else:
            attach(app, None)
        for line in (CONTROLLERS, BLIND):
            log.fact(f"{line}: {'on' if app.extras_on(line) else 'off'}")
        app.run()
        well = True
    except Exception as error:
        log.error(error)
        log.end()
        if alone():
            last_words(app, name)
        sys.exit(1)
    finally:
        gamepad.stop(well)
        log.end()


def close_frozen(app: Any, process: Any, number: int, title: str) -> bool:
    """A program that we started does not answer. Offer to close it."""
    window = dialog.Dialog(
        app, f"{title} does not answer", "It has not answered for a while. "
        "Press Alt+Tab if you are not here yet. You can wait, or close it. "
        "If you close it, a game that you play now is lost.", ["Close it", "Wait"],
        lambda it: setattr(it, "pressed", "Wait")
        if process.poll() is not None or not stuck(number) else None, at=1)
    if window.run() != "Close it" or process.poll() is not None:
        return False
    process.kill()
    crashlog.fact(f"{title} was closed, as it did not answer")
    return True


def stuck(number: int) -> bool:
    return crashlog.is_frozen(number) or crashlog.window_hangs(number)


class Lookout:
    """Sees whether a program that we started still answers."""
    LOOK, AGAIN = 2.0, 60.0              # seconds

    def __init__(self) -> None:
        self.left = self.LOOK
        self.times = 0

    def step(self, app: Any, process: Any, number: int, title: str,
             seconds: float) -> None:
        self.left -= seconds
        if self.left > 0 or PHONE:
            return
        self.left = self.LOOK
        self.times = self.times + 1 if stuck(number) else 0
        if self.times >= 2:              # still so after two more seconds
            self.times = 0
            close_frozen(app, process, number, title)
            self.left = self.AGAIN


def last_words(app: Any, name: str) -> None:
    """The window is gone, so say what happened."""
    text = (f"{name} stopped because of a problem. A report is saved on this "
            "computer. Open the game again to read or send it.")
    try:
        import speech
        speaker, reader, _ = (app.speaker, app.reader_running, None) \
            if app else speech.make_speaker()
        pygame.display.quit()
        speaker(text, interrupt=True)
        if not reader():                 # Windows speech ends with us
            pygame.time.wait(7000)
    except Exception:
        pass                             # it is in the report
