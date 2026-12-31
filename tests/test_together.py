"""Settings of the pack, reports, updates and speech that never fails.

This file is the same in all the games. led-games has it in shared/.
"""
import hashlib
import io
import json
import os
import random
import sys
import types
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame                                                  # noqa: E402
import pytest                                                  # noqa: E402

import crashlog                                                # noqa: E402
import dialog                                                  # noqa: E402
import gamepad                                                 # noqa: E402
import main                                                    # noqa: E402
import speech                                                  # noqa: E402
import together                                                # noqa: E402
import updates                                                 # noqa: E402

pytestmark = pytest.mark.skipif(sys.platform != "win32",
                                reason="only for the Windows games")
FOLLOW = together.BLIND, together.OPENING, together.CONTROLLERS


@pytest.fixture(autouse=True)
def away(tmp_path, monkeypatch):
    """Nothing of the player is touched, and nothing opens."""
    monkeypatch.setattr(crashlog, "PLACE", tmp_path / "Reports")
    monkeypatch.setattr(crashlog, "log", None)
    monkeypatch.setattr(gamepad, "SETTINGS", tmp_path / "controller.json")
    monkeypatch.setattr(gamepad, "DATA", tmp_path / "LED Games")
    monkeypatch.delenv(together.PACK_NAME, raising=False)
    opened = []
    monkeypatch.setattr(together, "open_file",
                        lambda path: opened.append(str(path)) or True)
    monkeypatch.setattr(together, "documents", lambda: tmp_path)
    monkeypatch.setattr(together, "read",
                        lambda path: opened.append(f"read {path}") or True)
    return opened


@pytest.fixture
def make(tmp_path, monkeypatch):
    if hasattr(main, "SETTINGS"):        # Football and Baseball
        monkeypatch.setattr(main, "SETTINGS", tmp_path / "me" / "s.json")

    def made():
        class Quiet(main.App):
            FOLDER = tmp_path / "me"
        said = []
        app = Quiet(speak=lambda text, interrupt=True: said.append(text))
        app.said, app.deaf, app.welcoming = said, 0, False
        app.pending.clear()
        return app
    return made


def in_pack(monkeypatch, reset=0, **settings):
    monkeypatch.setenv(together.PACK_NAME, together.pack_words(
        {together.BLIND: "on", together.OPENING: "on",
         together.CONTROLLERS: "off", **settings}, reset)[together.PACK_NAME])


# ---- settings ------------------------------------------------------------
def test_controllers_and_updates_start_as_off(make):
    app = make()
    assert not app.extras_on(together.CONTROLLERS)
    assert not app.extras_on(together.LOOK)
    assert app.extras_on(together.BLIND) and app.extras_on(together.OPENING)


def test_a_game_follows_the_pack_until_it_has_its_own_choice(
        make, monkeypatch):
    other = {together.BLIND: "off", together.OPENING: "off",
             together.CONTROLLERS: "on"}
    in_pack(monkeypatch, **other)
    app = make()
    assert [app.extras_on(name) for name in FOLLOW] == [False, False, True]
    app.set_option(together.BLIND, "on")
    app = make()
    assert [app.extras_on(name) for name in FOLLOW] == [True, False, True]
    in_pack(monkeypatch, **{**other, together.OPENING: "on"})
    app = make()                         # the pack changed another line
    assert [app.extras_on(name) for name in FOLLOW] == [True, True, True]
    in_pack(monkeypatch, 1, **other)     # and now all shall follow
    app = make()
    assert [app.extras_on(name) for name in FOLLOW] == [False, False, True]


def test_what_the_pack_says_is_not_saved_for_the_game_alone(
        make, monkeypatch):
    in_pack(monkeypatch, **{together.BLIND: "off"})
    app = make()
    app.set_option(together.CONTROLLERS, "on")
    monkeypatch.delenv(together.PACK_NAME)
    app = make()
    assert app.extras_on(together.BLIND)
    assert app.extras_on(together.CONTROLLERS)


def test_choices_of_an_older_version_stay():
    values, own = together.open_choices(
        {together.BLIND: "off", together.OPENING: "on"})
    assert values[together.BLIND] == "off" and own == {together.BLIND}


@pytest.mark.parametrize("text", ["[]", "{}", '{"settings": 3}', "nonsense"])
def test_nonsense_from_outside_is_ignored(text, monkeypatch):
    monkeypatch.setenv(together.PACK_NAME, text)
    assert together.start_values()[together.BLIND] == "on"
    values, _ = together.open_choices({"own": 4, "reset": "x",
                                       together.BLIND: ["off"]})
    assert values[together.BLIND] == "on"


def lines_of(app):
    pages = getattr(app, "pages", None) or main.PAGES
    seen = {}
    for page in ("Main menu", "Help", "Settings"):
        app.page, app.choice = page, 0
        seen[page] = app.page_items()
        assert len(seen[page]) == len(pages[page]) or page == "Main menu"
    return [line for page in seen.values() for line in page]


def test_only_a_game_alone_has_lines_for_updates_and_reports(
        make, monkeypatch):
    lines = lines_of(make())
    for line in (together.CHECK, together.REPORT, together.FOLDER,
                 f"{together.LOOK}: off", f"{together.CONTROLLERS}: off"):
        assert line in lines
    in_pack(monkeypatch)
    lines = lines_of(make())
    for line in (together.CHECK, together.REPORT, together.FOLDER,
                 f"{together.LOOK}: off"):
        assert line not in lines
    assert f"{together.CONTROLLERS}: off" in lines


def test_the_lines_work(make, monkeypatch, away):
    app = make()
    called = []
    monkeypatch.setattr(app.extras, "check", lambda: called.append("check"))
    monkeypatch.setattr(app.extras, "report", lambda: called.append("report"))
    for page, line in (("Main menu", together.CHECK),
                       ("Help", together.REPORT), ("Help", together.FOLDER)):
        app.page, app.choice = page, 0
        app.choice = app.page_items().index(line)
        app.key(pygame.K_RETURN)
    assert called == ["check", "report"]
    assert away == [str(crashlog.PLACE)]


# ---- controllers ---------------------------------------------------------
@pytest.fixture
def hardware(monkeypatch):
    calls = []
    for place, name in ((pygame.joystick, "joystick"),
                        (gamepad.known, "known")):
        for what in ("init", "quit"):
            monkeypatch.setattr(place, what, lambda name=name, what=what:
                                calls.append(f"{name} {what}"))
    return calls


def controllers_of(app, tmp_path):
    now = [0.0]

    def clock():
        now[0] += 0.02
        return now[0]
    it = gamepad.Controllers("", clock, gamepad.Vibration(tmp_path / "v"))
    it.meet(app)
    return it


def test_nothing_looks_for_controllers_until_they_are_on(
        make, hardware, tmp_path):
    app = make()
    it = controllers_of(app, tmp_path)
    for _ in range(9):
        it.poll()
    assert hardware == [] and not it.on
    app.set_option(together.CONTROLLERS, "on")
    it.poll()
    assert hardware == ["joystick init", "known init"] and it.on
    assert it.mark.exists()
    for _ in range(300):
        it.poll()
    assert it.mark is None               # it went well
    app.set_option(together.CONTROLLERS, "off")
    it.poll()
    assert hardware[2:] == ["known quit", "joystick quit"] and not it.on


def test_a_start_that_froze_turns_controllers_off(make, hardware, tmp_path):
    app = make()
    app.set_option(together.CONTROLLERS, "on")
    controllers_of(app, tmp_path).poll()     # and it never came back
    hardware.clear()
    app = make()
    assert app.extras_on(together.CONTROLLERS)
    it = controllers_of(app, tmp_path)
    for _ in range(3):
        it.poll()
    assert hardware == [] and not app.extras_on(together.CONTROLLERS)
    assert "are off now" in app.said[-1]


class BadPad:
    """Fails in the way that it is told to."""
    def __init__(self, fails=""):
        self.fails, self.count = fails, 0

    def read(self):
        if self.fails == "read":
            raise RuntimeError("gone")
        return set(), (0, 0), (0, 0), 0, 0

    def rumble(self, *_):
        self.count += 1
        if self.fails == "rumble":
            raise RuntimeError("no motor")
        if self.fails == "slow":
            pygame.time.wait(130)


def test_a_broken_controller_never_ends_a_game(make, tmp_path, monkeypatch):
    app = make()
    it = controllers_of(app, tmp_path)
    it.hands = {4: gamepad.Hand(BadPad("read"))}
    it.poll()
    assert it.hands == {}
    for kind in ("rumble", "slow"):
        pad = BadPad(kind)
        it.hands = {4: gamepad.Hand(pad)}
        for _ in range(3):
            it.busy_until = 0
            it.shake(gamepad.HIT)
        assert pad.count == 1            # and it is left alone after that

    def broken(*_):
        raise RuntimeError("no driver")
    it.hands, it.on = {}, True
    monkeypatch.setattr(gamepad, "Pad", broken)
    it.event(pygame.event.Event(pygame.JOYDEVICEADDED, device_index=0))
    assert it.hands == {}


def test_a_driver_that_fails_turns_controllers_off(
        make, tmp_path, monkeypatch):
    def broken():
        raise RuntimeError("no driver")
    monkeypatch.setattr(pygame.joystick, "init", broken)
    app = make()
    app.set_option(together.CONTROLLERS, "on")
    it = controllers_of(app, tmp_path)
    it.poll()
    it.poll()
    assert not app.extras_on(together.CONTROLLERS)
    assert "did not start" in app.said[-1]


@pytest.mark.parametrize("used", [True, False])
def test_only_a_controller_in_use_stops_the_game(make, tmp_path, used):
    app = make()
    it = controllers_of(app, tmp_path)
    app.page, app.game = "game", types.SimpleNamespace(state="live")
    stopped = []
    it.stop_game = lambda: stopped.append(1)
    it.hands = {4: gamepad.Hand(BadPad())}
    it.hands[4].used = used
    it.event(pygame.event.Event(pygame.JOYDEVICEREMOVED, instance_id=4))
    assert bool(stopped) == used


def test_a_lost_controller_ends_no_game(make, tmp_path):
    """Baseball once ended here with an error."""
    app = make()
    it = controllers_of(app, tmp_path)
    app.choice = 0
    app.key(pygame.K_RETURN)
    if app.page != "game":               # Card Table has other programs
        pytest.skip("no game in this program")
    for key in (pygame.K_p, pygame.K_SPACE, pygame.K_RIGHT):
        app.key(key)
        app.update(0.05)
    it.hands = {4: gamepad.Hand(BadPad())}
    it.hands[4].used = True
    it.event(pygame.event.Event(pygame.JOYDEVICEREMOVED, instance_id=4))
    assert it.hands == {} and app.running


# ---- a computer without sound or a screen --------------------------------
def test_it_starts_without_a_sound_device_and_says_so(make, monkeypatch):
    really = pygame.mixer.init

    def init(*args, **more):
        if os.environ.get("SDL_AUDIODRIVER") != "dummy":
            raise pygame.error("no sound device")
        really(*args, **more)
    pygame.mixer.quit()
    monkeypatch.setenv("SDL_AUDIODRIVER", "wasapi")
    monkeypatch.setattr(pygame.mixer, "init", init)

    app = make()
    assert not app.sound_ok
    app.greet(0)
    app.update(0.1)
    assert "no game sounds" in app.said[-1]


def test_it_starts_when_windows_lists_no_screen(make, monkeypatch):
    monkeypatch.setattr(pygame.display, "get_desktop_sizes", lambda: [])
    make().draw()


# ---- speech --------------------------------------------------------------
class Voice:
    def __init__(self, name, broken=False):
        self.name, self.broken, self.said = name, broken, []

    def is_active(self):
        return True

    def speak(self, text, interrupt=False):
        if self.broken:
            raise OSError("the reader is gone")
        self.said.append(text)

    def silence(self):
        if self.broken:
            raise OSError("the reader is gone")


def test_when_a_reader_breaks_the_next_one_speaks():
    bad, good = Voice("NVDA", True), Voice("sapi5")
    it = speech.Speech(lambda: [bad, good])
    it.speak("hello")
    it.hush()
    assert good.said == ["hello"] and it.reader_running()


def test_without_any_speech_nothing_happens():
    it = speech.Speech(lambda: [Voice("NVDA", True)])
    it.tried -= 99
    it.speak("hello")
    it.hush()
    speech.Speech(lambda: []).speak("hello")


def test_one_file_that_does_not_load_leaves_the_others(monkeypatch):
    class Broken:
        def __init__(self):
            raise OSError("blocked")
    import accessible_output2
    monkeypatch.setattr(accessible_output2, "get_output_classes",
                        lambda: [Broken, lambda: Voice("NVDA")],
                        raising=False)
    assert [each.name for each in speech.find_outputs()] == ["NVDA"]


# ---- the log -------------------------------------------------------------
def a_log(name="LED Test"):
    log = crashlog.Log(name, "1.0.0")
    crashlog.log = log
    return log


def test_a_program_that_ends_well_leaves_nothing():
    log = a_log()
    assert log.path.exists()
    log.end()
    assert not list(crashlog.PLACE.iterdir())


def test_an_error_becomes_a_report():
    log = a_log()
    try:
        raise ValueError("wrong card")
    except ValueError as error:
        log.error(error)
    log.end()
    report, = crashlog.new_reports("LED Test")
    text = report.read_text("utf-8")
    assert "PROBLEM: ValueError: wrong card" in text
    assert "test_an_error_becomes_a_report" in text and "Windows: " in text
    assert not crashlog.new_reports("LED Test Advanced")
    assert not crashlog.new_reports("LED")


def test_a_freeze_is_written_down_and_so_is_its_end(monkeypatch):
    monkeypatch.setattr(crashlog, "window_is_moved", lambda _: False)
    log = a_log()
    log.alive()
    log.look(log.beat + 4)
    assert not log.trouble
    log.look(log.beat + 6)
    log.look(log.beat + 7)
    assert crashlog.is_frozen(os.getpid()) and log.times == 1
    log.look(log.beat + 0.1)
    assert not crashlog.is_frozen(os.getpid())
    log.end()
    text = crashlog.new_reports()[0].read_text("utf-8")
    assert "No answer for 6 seconds" in text and "It went on after" in text


def test_moving_the_window_is_no_freeze(monkeypatch):
    monkeypatch.setattr(crashlog, "window_is_moved", lambda _: True)
    log = a_log()
    log.alive()
    log.look(log.beat + 60)
    assert not log.trouble
    log.end()


@pytest.mark.parametrize("text, kept", [
    ("Windows fatal exception: access violation", 1), ("nothing", 0)])
def test_a_program_that_vanished_is_looked_after(text, kept):
    crashlog.PLACE.mkdir()
    (crashlog.PLACE / "running 123456.txt").write_text(
        f"LED Test 1.0.0\n{text}\n")
    crashlog.collect()
    assert len(crashlog.new_reports()) == kept
    assert len(list(crashlog.PLACE.iterdir())) == kept


def test_a_program_that_runs_is_left_alone():
    log = a_log()
    crashlog.log = None
    crashlog.collect()
    assert log.path.exists()
    log.end()


def test_only_the_last_reports_are_kept():
    for number in range(9):
        path = crashlog.PLACE / f"new 2026-01-0{number + 1} 08.00.00 X 1.txt"
        path.parent.mkdir(exist_ok=True)
        path.write_text("x")
    log = a_log()
    log.problem("x", [])
    log.end()
    assert len(crashlog.all_reports()) == crashlog.KEEP


def test_nothing_about_the_player_gets_into_a_report(monkeypatch):
    for name, value in (("USERNAME", "marys"), ("COMPUTERNAME", "MARY-PC"),
                        ("USERPROFILE", r"C:\Users\Mary Smith"),
                        ("USERDOMAIN", "SMITHS")):
        monkeypatch.setenv(name, value)
    log = a_log()
    log.fact(r"opened \\MARY-PC\share\secret plans.doc for marys")
    try:
        raise OSError(r"No file: 'C:\Users\Mary Smith\My Files\game.py' for "
                      "mary@example.com at SMITHS, D:/Taxes/2026.xls")
    except OSError as error:
        log.error(error)
    log.file.write(  # as faulthandler does it, without asking clean()
        'File "C:\\Users\\Mary Smith\\AppData\\led\\shell.py", line 9 in x\n'
        "Mary Smith wrote C:\\Users\\other person\\notes\n")
    log.end()
    text = crashlog.new_reports()[0].read_text("utf-8")
    for word in ("mary", "smith", "taxes", "secret", "users", "appdata",
                 "other person", "my files"):
        assert word not in text.lower(), (word, text)
    assert "game.py" in text and 'shell.py", line 9' in text


# ---- the report window ---------------------------------------------------
def press(monkeypatch, *names):
    """Every dialog that opens gets the next button."""
    waiting, seen = list(names), []

    def run(self):
        self.draw()
        seen.append((self.title, self.text))
        name = waiting.pop(0)
        assert name in self.buttons
        return name
    monkeypatch.setattr(dialog.Dialog, "run", run)
    return seen


def make_problem():
    log = a_log()
    log.problem("ValueError: x", ["  shell.py, line 3, run"])
    log.end()
    return crashlog.new_reports()[0]


def test_the_player_decides_about_a_report(make, monkeypatch, away, tmp_path):
    app, path = make(), make_problem()
    copied = []
    monkeypatch.setattr(pygame.scrap, "put_text", copied.append)
    monkeypatch.setattr(pygame.scrap, "get_text", lambda: copied[-1])
    seen = press(monkeypatch, together.READ, together.SAVE, together.WRITE,
                 together.CANCEL)
    app.extras.offer(path)
    assert "LED Test stopped because of a problem" in seen[0][1]
    assert "Nothing is sent until you send it" in seen[0][1]
    kept, = crashlog.all_reports()
    assert not crashlog.new_reports()    # it is offered only once
    text = kept.read_text("utf-8")
    assert away[0] == f"read {kept}" and copied == [text]
    assert [each.read_text("utf-8") for each in tmp_path.glob("Problem*")] \
        == [text]
    assert away[1].startswith(f"mailto:{together.ADDRESS}?subject=")
    assert len(away[1]) < 1800 and "Nothing was sent" in app.said[-1]


def test_a_pause_is_not_called_a_crash(make, monkeypatch):
    monkeypatch.setattr(crashlog, "window_is_moved", lambda _: False)
    log = a_log()
    log.alive()
    log.look(log.beat + 6)
    log.look(log.beat + 0.1)
    log.end()
    seen = press(monkeypatch, together.CANCEL)
    make().extras.offer(crashlog.new_reports()[0])
    assert "did not answer for a while" in seen[0][1]
    assert "stopped because" not in seen[0][1]


def test_a_report_can_be_deleted_but_it_asks(make, monkeypatch):
    app, path = make(), make_problem()
    press(monkeypatch, together.DELETE, "No", together.DELETE, "Yes")
    app.extras.offer(path)
    assert not crashlog.all_reports()


def test_without_an_email_program_it_says_the_address(make, monkeypatch):
    monkeypatch.setattr(together, "open_file", lambda _: False)
    monkeypatch.setattr(pygame.scrap, "put_text", lambda _: None)
    monkeypatch.setattr(pygame.scrap, "get_text", lambda: "")
    words = together.write_email(make_problem(), make())
    assert together.ADDRESS in words and "log folder" in words


def test_the_window_works_by_keyboard(make):
    app = make()
    window = dialog.Dialog(app, "Title", "Some text.", ["A", "B", "C"])
    window.draw()
    window.key(pygame.K_TAB)
    window.key(pygame.K_TAB)
    assert app.said[-1] == "C, button"
    window.key(pygame.K_TAB)
    window.key(pygame.K_TAB, True)
    assert window.at == 2
    window.key(pygame.K_HOME)
    window.key(pygame.K_RETURN)
    assert window.pressed == "A"
    window.key(pygame.K_ESCAPE)
    assert window.pressed == "C"
    window.click(window.places[1].center)
    assert window.pressed == "B"


@pytest.mark.parametrize("event, key", [
    (dict(key=pygame.K_CARET, scancode=pygame.KSCAN_GRAVE),
     pygame.K_BACKQUOTE),                # the key above Tab in Germany
    (dict(key=pygame.K_BACKQUOTE, scancode=pygame.KSCAN_GRAVE),
     pygame.K_BACKQUOTE),
    (dict(key=pygame.K_t, scancode=pygame.KSCAN_T), pygame.K_t),
    (dict(key=pygame.K_t), pygame.K_t)])
def test_grave_is_found_by_its_place(event, key):
    assert dialog.key_of(pygame.event.Event(pygame.KEYDOWN, event)) == key


def test_grave_says_the_last_message_again(make):
    app = make()
    for page in ("Settings", "Help"):    # in a menu
        app.page, app.choice = page, 0
        app.message = f"Only in {page}."
        before, at = len(app.said), app.choice
        app.key(pygame.K_BACKQUOTE)
        assert app.said[before:] == [f"Only in {page}."]
        assert (app.page, app.choice) == (page, at)
    window = dialog.Dialog(app, "Title", "Some text.", ["A", "B"])
    window.key(pygame.K_BACKQUOTE)
    assert app.said[-1] == "Some text. A, button"


def test_closing_the_window_closes_the_game(make):
    app = make()
    pygame.event.clear()
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    assert dialog.Dialog(app, "T", "x", ["A", "B"]).run() == "B"
    assert not app.running


# ---- updates -------------------------------------------------------------
def release(version, **more):
    name = f"LEDTestSetup-{version}.exe"
    return {"tag_name": f"v{version}", "html_url": "https://github.com/x",
            "assets": [{"name": name, "size": 6, "digest": "sha256:"
                        + hashlib.sha256(b"abcdef").hexdigest(),
                        "browser_download_url":
                        f"https://github.com/krperry/led-test/{name}",
                        **more}]}


def answer(monkeypatch, found, data=b"abcdef"):
    asked = []

    def get(url, seconds=0):
        asked.append(url)
        return io.BytesIO(json.dumps(found).encode()
                          if "api.github.com" in url else data)
    monkeypatch.setattr(updates, "get", get)
    return asked


def test_versions_are_in_order():
    names = ["1.2.0-beta.3", "1.2.0-beta.12", "1.2.0", "1.2.1", "1.10.0"]
    random.Random(1).shuffle(names)
    assert sorted(names, key=updates.order) == [
        "1.2.0-beta.3", "1.2.0-beta.12", "1.2.0", "1.2.1", "1.10.0"]
    assert updates.order("android-v1.2.0-android.13") is None


def test_only_a_newer_version_is_offered(monkeypatch):
    asked = answer(monkeypatch, release("1.5.0"))
    assert updates.look("led-football", "1.4.0").version == "1.5.0"
    assert updates.look("led-test", "1.5.0") is None
    assert "krperry/mattal-football/releases/latest" in asked[0]
    answer(monkeypatch, release("1.6.0-beta.1"))
    assert updates.look("led-test", "1.5.0") is None
    answer(monkeypatch, [release("1.6.0-beta.1"), release("1.5.0")])
    assert updates.look("led-test", "1.5.0-beta.1").version == "1.6.0-beta.1"


@pytest.mark.parametrize("wrong", [
    {"digest": None}, {"digest": "md5:1"}, {"name": "other.exe"},
    {"browser_download_url": "https://example.com/x.exe"}])
def test_a_release_that_is_not_right_is_not_offered(monkeypatch, wrong):
    answer(monkeypatch, release("9.0.0", **wrong))
    assert updates.look("led-test", "1.0.0") is None


def test_download(monkeypatch, tmp_path):
    answer(monkeypatch, release("1.5.0"))
    newer = updates.look("led-test", "1.0.0")
    parts = []
    path = updates.download(newer, lambda part: parts.append(part) or True,
                            tmp_path)
    assert path.read_bytes() == b"abcdef" and parts[-1] == 1
    assert updates.download(newer, lambda part: False, tmp_path) is None
    assert not path.exists()
    for data in (b"abcdeX", b"abc", b"abcdefgh"):
        answer(monkeypatch, {}, data)
        with pytest.raises(updates.Trouble):
            updates.download(newer, lambda part: True, tmp_path)
        assert not path.exists()


def test_without_the_internet_it_says_so(make, monkeypatch):
    def offline(*_, **__):
        raise OSError("no network")
    monkeypatch.setattr(updates.urllib.request, "urlopen", offline)
    with pytest.raises(updates.Trouble):
        updates.look("led-test", "1.0.0")
    app = make()
    app.extras.check()
    assert "could not be reached" in app.said[-1] and app.running


def test_when_github_had_enough_it_says_so(monkeypatch):
    def refuse(request, timeout):
        raise updates.urllib.error.HTTPError(request.full_url, 403, "", {},
                                             None)
    monkeypatch.setattr(updates.urllib.request, "urlopen", refuse)
    with pytest.raises(updates.Trouble, match="in an hour"):
        updates.look("led-test", "1.0.0")


def test_an_update_from_the_question_to_the_installer(make, monkeypatch):
    answer(monkeypatch, release("99.0.0"))
    installed = []
    monkeypatch.setattr(updates, "can_install", lambda: True)
    monkeypatch.setattr(updates, "install", installed.append)
    real = dialog.Dialog.run
    monkeypatch.setattr(dialog.Dialog, "run", lambda self: "Install it"
                        if "Install it" in self.buttons else real(self))
    app = make()
    app.extras.check()
    assert installed and installed[0].read_bytes() == b"abcdef"
    assert not app.running and "Installing" in app.said[-1]


def test_the_newest_version_says_so(make, monkeypatch):
    answer(monkeypatch, release("0.0.1"))
    app = make()
    app.extras.check()
    assert "You have the newest version" in app.said[-1]


# ---- the whole program ---------------------------------------------------
def test_an_error_in_the_game_ends_with_a_report(make, monkeypatch):
    monkeypatch.setattr(pygame.time, "wait", lambda _: None)
    monkeypatch.setattr(gamepad, "install", type("Install", (), {
        "__call__": lambda *_: None, "controllers": None})())
    monkeypatch.setattr(pygame.event, "pump", pygame.event.pump)
    made = []

    def broken():
        app = make()
        made.append(app)

        def update(seconds):
            raise ZeroDivisionError("oh")
        app.update = update
        return app
    with pytest.raises(SystemExit) as ended:
        together.run(broken, "LED Test", "1.0.0", "led-test")
    assert ended.value.code == 1
    assert "stopped because of a problem" in made[0].said[-1]
    assert "ZeroDivisionError" in crashlog.new_reports(
        "LED Test")[0].read_text("utf-8")
