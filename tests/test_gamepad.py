"""Game controllers. This file is the same in all the games: see gamepad.py.

led-games has longer tests, which play every kind of game with a controller.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest                                                  # noqa: E402

import gamepad                                                 # noqa: E402
import gamepad_keys                                            # noqa: E402
import main                                                    # noqa: E402


class FakePad:
    down: set[str] = set()

    def read(self):
        return set(self.down), (0, 0), (0, 0), 0, 0

    def rumble(self, *how): ...


@pytest.fixture
def control(tmp_path):
    app = main.App(speak=lambda text, interrupt=True: None)
    app.deaf, app.welcoming = 0, False
    app.pending.clear()

    def clock():
        clock.now += 0.02
        return clock.now
    clock.now = 0.0
    name = getattr(main, "NAME", None) or app.NAME
    it = gamepad.Controllers(gamepad_keys.folder_of(name), clock,
                             gamepad.Vibration(tmp_path / "controller.json"))
    it.hands[0], it.focused = gamepad.Hand(FakePad()), True
    it.meet(app)
    return it


def press(control, button):
    """Press a button and let go. The keys that it pressed."""
    pad = control.hands[0].pad
    pad.down = {button}
    events = control.poll()
    pad.down = set()
    events += control.poll()
    for event in events:
        if event.type == gamepad.pygame.KEYDOWN:
            control.app.key(event.key)
    return [event.key for event in events]


def test_the_menu(control):
    press(control, "rb")
    assert control.app.choice > 0
    press(control, "lb")
    assert control.app.choice == 0


def test_help_and_settings(control):
    app = control.app
    pages = getattr(app, "pages", None) or main.PAGES
    assert gamepad_keys.PAGE in pages["Help"]
    assert gamepad.SWITCH in pages["Settings"]


def test_the_vibration_switch(control, monkeypatch):
    app = control.app
    pages = getattr(app, "pages", None) or main.PAGES
    if hasattr(app, "folder"):
        app.folder = control.vibration.path.parent
    app.save = lambda *_: None
    monkeypatch.setattr(main, "save_options", lambda *_: None, raising=False)
    app.page = "Settings"
    app.choice = pages["Settings"].index(gamepad.SWITCH)
    app.key(gamepad.pygame.K_RETURN)
    control.poll()
    assert not control.vibration.on
    assert not app.extras_on(gamepad.SWITCH)


def test_the_words_are_up_to_date(control):
    part = gamepad_keys.readme_section(control.folder, control.modes)
    assert part in (ROOT / "README.md").read_text(encoding="utf-8")
    page = (ROOT / "assets" / "help.html").read_text(encoding="utf-8")
    assert f'<h2 id="game-controller">{gamepad_keys.HEADING}</h2>' in page
