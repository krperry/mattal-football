import os
import random
import re
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, str(Path(__file__).parent.parent))
import pygame
import pytest

from game import DEAD, LIVE, READY
import main
from main import App
from picture import CARD, HEIGHT, KEYS, WIDTH


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "SETTINGS", tmp_path / "led" / "settings.json")
    spoken = []
    a = App(speak=lambda text, interrupt=True: spoken.append(text))
    a.spoken = spoken
    a.key(pygame.K_RETURN)
    return a


def test_home_runs_right_and_visitor_runs_left(app):
    g = app.game
    g.tacklers = []
    app.key(pygame.K_LEFT)
    assert g.ball == 20 and g.state == READY
    app.key(pygame.K_RIGHT)
    assert g.ball == 21
    g.team = 1
    app.key(pygame.K_LEFT)
    assert g.ball == 22
    app.key(pygame.K_UP)
    assert g.lane == 0


def test_shift_listens_without_moving(app):
    app.key(pygame.K_UP, shift=True)
    assert app.game.lane == 1 and app.game.state == READY


def test_radar_beeps_only_with_someone_in_front(app):
    heard = []
    app.beep = lambda ch, distance, offset, level: heard.append(distance)
    app.game.tacklers = [[1, 3]]
    app.update(0.02)
    assert heard == [3]
    app.game.tacklers = [[0, 1]]
    for _ in range(100):
        app.update(0.02)
    assert heard == [3]


def test_visitor_hears_row_above_in_right_ear(app):
    assert app.lane_volume(-1, 1.0) == (1.0, 0.0)
    app.game.team = 1
    assert app.lane_volume(-1, 1.0) == (0.0, 1.0)


def test_touchdown_plays_charge_then_speaks(app):
    played = []
    app.play = played.append
    app.game.tacklers, app.game.ball = [], 99
    app.key(pygame.K_RIGHT)
    assert played[-1] == "charge" and "Touchdown" not in app.spoken[-1]
    for _ in range(90):
        app.update(0.02)
    assert app.spoken[-1] == "Touchdown, Home!"
    assert app.game.state == DEAD
    app.key(pygame.K_c)
    assert "Home 7, Visitor 0" in app.spoken[-1]


def test_pause_stops_the_defense(app):
    app.key(pygame.K_UP)
    assert app.game.state == LIVE
    app.key(pygame.K_p)
    before = [list(t) for t in app.game.tacklers]
    for _ in range(100):
        app.update(0.1)
    assert app.game.tacklers == before


def test_mashing_keys_on_every_page_never_crashes(app):
    keys = [pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT,
            pygame.K_s, pygame.K_c, pygame.K_k, pygame.K_p, pygame.K_r,
            pygame.K_F2, pygame.K_F3, pygame.K_F4, pygame.K_RETURN]
    r = random.Random(3)
    for i in range(6000):
        app.key(pygame.K_ESCAPE if i % 900 == 899 else r.choice(keys),
                r.random() < 0.2)
        app.running = True
        app.update(0.1)
        if i % 20 == 0:
            app.draw()


def test_mouse_presses_the_drawn_keys(app):
    app.game.tacklers = []
    area = app.picture_area()

    def click(name):
        x, y = KEYS[name][0].center
        app.click((area.x + x * area.w // WIDTH,
                   area.y + y * area.h // HEIGHT))
    click("run")
    assert app.game.ball == 21
    app.game.team = 1
    click("run")
    assert app.game.ball == 22
    click("up")
    assert app.game.lane == 0


def test_every_list_fits_on_the_card(app):
    for page in ("menu", "learn"):
        app.page = page
        assert 36 + len(app.page_items()) * 52 <= CARD.h


def test_guidance_off_leaves_only_the_original_sounds(app):
    app.key(pygame.K_F3)
    assert "Guidance off" in app.spoken[-1]      # the switch always speaks
    count, beeps, played = len(app.spoken), [], []
    app.beep = lambda *a: beeps.append(a)
    app.effects = type("Channel", (), {
        "play": lambda self, sound: played.append(sound)})()
    app.game.tacklers, app.game.ball = [[1, 3]], 98
    app.key(pygame.K_RIGHT)
    app.update(0.02)
    assert beeps == [] and played == []          # no radar, no step sound
    app.key(pygame.K_RIGHT)
    for _ in range(100):
        app.update(0.02)
    assert played == [app.sounds["charge"]]
    assert app.message == "Touchdown, Home!"     # still shown on screen
    assert len(app.spoken) == count
    app.key(pygame.K_ESCAPE)
    assert len(app.spoken) == count + 1          # menus speak


def test_guidance_setting_is_remembered(app):
    assert main.load_setting("guidance")
    app.key(pygame.K_ESCAPE)
    app.choice = 3
    app.key(pygame.K_RETURN)
    assert not main.load_setting("guidance")
    app.key(pygame.K_F3)
    assert main.load_setting("guidance")


def test_damaged_settings_turn_guidance_on(app):
    main.SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    for text in ("", "[]", "{}"):
        main.SETTINGS.write_text(text)
        assert main.load_setting("guidance")


def test_menu_opens_the_right_pages(app):
    for choice, page in ((4, "learn"), (5, "help")):
        app.key(pygame.K_ESCAPE)
        app.choice = choice
        app.key(pygame.K_RETURN)
        assert app.page == page


def test_f1_opens_help_and_pauses_the_play(app, monkeypatch):
    opened = []
    monkeypatch.setattr(main.webbrowser, "open",
                        lambda url: opened.append(url) or True)
    app.key(pygame.K_UP)
    app.key(pygame.K_F1)
    assert app.paused and opened[0].startswith("file:///")
    assert opened[0].endswith("assets/help.html")
    assert (main.ASSETS / "help.html").exists()


def test_help_page_links_all_lead_somewhere():
    page = (main.ASSETS / "help.html").read_text(encoding="utf-8")
    ids = set(re.findall(r'id="([^"]+)"', page))
    links = re.findall(r'href="#([^"]+)"', page)
    assert links and set(links) <= ids


def start_app():
    spoken, played = [], []
    a = App(speak=lambda text, interrupt=True: spoken.append(text))
    a.busy = True
    a.effects = type("Channel", (), {
        "play": lambda self, sound: played.append(sound),
        "get_busy": lambda self: a.busy})()
    return a, spoken, played


def run_for(a, seconds):
    for _ in range(int(seconds * 50)):
        a.update(0.02)


def test_announcer_plays_first_then_the_menu_speaks(app):
    a, spoken, played = start_app()
    assert spoken == [] and played == []
    run_for(a, 2)
    assert played == [a.welcome] and spoken == []
    a.busy = False
    run_for(a, 1)
    assert len(spoken) == 1 and spoken[0].startswith("LED Football")


def test_any_key_skips_the_announcer(app):
    a, spoken, played = start_app()
    a.key(pygame.K_DOWN)
    run_for(a, 2)
    assert played == [] and len(spoken) == 1


def test_control_at_startup_does_not_silence_the_game(app):
    """JAWS users press Control to quiet JAWS as the window opens."""
    a, spoken, played = start_app()
    for key in main.READER_KEYS:
        a.key(key)
    run_for(a, 2)
    assert played == [a.welcome]
    a.key(pygame.K_LCTRL)                        # now it is playing: skip it
    assert not a.welcoming
    run_for(a, 1)
    assert spoken[0].startswith("LED Football")


def test_skipping_with_an_unused_key_still_speaks_the_menu(app):
    a, spoken, played = start_app()
    a.key(pygame.K_x)
    run_for(a, 1)
    assert len(spoken) == 1 and spoken[0].startswith("LED Football")


def test_f4_turns_the_announcer_off_for_good(app):
    app.key(pygame.K_F4)
    assert "announcement off" in app.spoken[-1]
    a, spoken, played = start_app()
    run_for(a, 2)
    assert played == [] and spoken[0].startswith("LED Football")
    assert main.load_setting("guidance")         # the other setting is kept
    a.key(pygame.K_F4)
    assert main.load_setting("announcement")


def test_old_settings_file_still_works(app):
    main.SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    main.SETTINGS.write_text('{"guidance": false}')
    assert not main.load_setting("guidance")
    assert main.load_setting("announcement")
