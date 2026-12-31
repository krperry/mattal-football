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
from picture import CARD, HEIGHT, KEYS, ROW, TIP, WIDTH


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "SETTINGS", tmp_path / "led" / "settings.json")
    spoken = []
    a = App(speak=lambda text, interrupt=True: spoken.append(text))
    a.spoken = spoken
    a.deaf = 0
    a.stop_welcome()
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
    app.key(pygame.K_RIGHT)                      # backward
    assert g.ball == 21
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
    assert app.spoken[-1].startswith("Touchdown, Home!")
    assert app.game.state == DEAD
    app.key(pygame.K_c)
    assert "Home 7, Visitor 0" in app.spoken[-1]


@pytest.mark.parametrize("pause", [pygame.K_f, pygame.K_p])
def test_pause_stops_the_defense(app, pause):
    app.key(pygame.K_UP)
    assert app.game.state == LIVE
    app.key(pause)
    before = [list(t) for t in app.game.tacklers]
    for _ in range(100):
        app.update(0.1)
    assert app.game.tacklers == before


def test_mashing_keys_on_every_page_never_crashes(app):
    keys = [pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT,
            pygame.K_s, pygame.K_c, pygame.K_k, pygame.K_p, pygame.K_r,
            pygame.K_F2, pygame.K_RETURN]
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
        x += 15                                  # right half of the run key
        app.click((area.x + x * area.w // WIDTH,
                   area.y + y * area.h // HEIGHT))
    click("run")
    assert app.game.ball == 21
    app.game.team = 1
    click("run")
    assert app.game.ball == 20
    click("up")
    assert app.game.lane == 0


def test_every_list_fits_on_the_card(app):
    for page in (*main.PAGES, "Learn the sounds"):
        app.page = page
        assert 36 + len(app.page_items()) * ROW <= CARD.h


def open_line(app, *lines):
    """Go back to the main menu, then choose each line in turn."""
    while app.page != "Main menu":
        app.key(pygame.K_ESCAPE)
    for line in lines:
        app.choice = main.PAGES[app.page].index(line)
        app.key(pygame.K_RETURN)


def test_main_menu_has_play_settings_and_help(app):
    open_line(app)
    assert app.page_items() == ["Play", "Settings", "Help",
                                "Check for updates"]


def test_speed_menu_starts_on_regular_and_is_remembered(app):
    assert app.game.level == "regular"
    open_line(app, "Settings")
    assert app.page_items()[0] == "Speed: regular"
    app.key(pygame.K_RETURN)
    assert app.page_items() == ["Half", "Regular, selected",
                                "50 percent faster", "Super fast"]
    assert app.spoken[-1] == "Speed. Regular, selected"
    for speed in main.LEVELS:
        open_line(app, "Settings", main.SPEED, speed)
        assert app.page == "Settings" and app.choice == 0
        assert app.spoken[-1] == f"Settings. Speed: {speed}"
        assert App(speak=lambda text, interrupt=True: None).chosen[
            main.SPEED] == speed
        open_line(app, "Play")
        assert app.game.level == speed
        assert app.spoken[-1].startswith(
            f"Speed: {speed}. Difficulty: original. Home ball")


def test_difficulty_menu_starts_on_original_and_is_remembered(app):
    assert app.game.difficulty == "original"
    open_line(app, "Settings", main.DIFFICULTY)
    assert app.page_items() == ["Easy", "Medium", "Original, selected"]
    assert app.spoken[-1] == "Difficulty. Original, selected"
    for difficulty in main.DIFFICULTIES:
        open_line(app, "Settings", main.DIFFICULTY, difficulty)
        assert app.spoken[-1] == f"Settings. Difficulty: {difficulty}"
        again = App(speak=lambda text, interrupt=True: None)
        assert again.chosen == {"Speed": "regular", "Difficulty": difficulty}
        open_line(app, "Play")
        assert app.game.difficulty == difficulty


def test_leaving_the_speed_menu_changes_nothing(app):
    for key in (pygame.K_LEFT, pygame.K_ESCAPE):
        open_line(app, "Settings", main.SPEED)
        app.key(pygame.K_DOWN)
        app.key(key)
        assert app.page == "Settings" and app.chosen[main.SPEED] == "regular"
        assert app.spoken[-1] == "Settings. Speed: regular"


def test_damaged_speed_setting_is_regular(app):
    main.SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    for text in ("", "[]", "{}", '{"speed": "warp"}', '{"speed": [1]}'):
        main.SETTINGS.write_text(text)
        assert main.load_choice(main.SPEED) == "regular"


def test_both_settings_start_on_and_are_remembered(app):
    open_line(app, "Settings")
    assert app.page_items()[2:5] == ["Opening announcement: on",
                                    "Sounds for blind players: on",
                                    "Game sounds: on"]
    app.key(pygame.K_DOWN)
    app.key(pygame.K_DOWN)
    app.key(pygame.K_RETURN)
    app.key(pygame.K_DOWN)
    app.key(pygame.K_RETURN)
    assert app.spoken[-1] == "Sounds for blind players: off"
    again = App(speak=lambda text, interrupt=True: None)
    assert (again.announce, again.indicators) == (False, False)
    app.key(pygame.K_RETURN)
    again = App(speak=lambda text, interrupt=True: None)
    assert (again.announce, again.indicators) == (False, True)


def test_help_pages_and_the_way_back(app):
    open_line(app, "Help")
    pages = ["Learn the sounds", "How to play", "About"]
    assert app.page_items()[:3] == pages
    for page in pages:
        open_line(app, "Help", page)
        assert app.page == page and app.spoken[-1].startswith(page)
        app.key(pygame.K_ESCAPE)
        assert app.page == "Help" and app.spoken[-1].endswith(page)
    app.key(pygame.K_ESCAPE)
    assert app.page == "Main menu" and app.spoken[-1].endswith("Help")
    app.key(pygame.K_ESCAPE)
    assert not app.running


def test_left_arrow_goes_back_but_never_quits(app):
    for page in main.PAGES["Help"][:3]:
        open_line(app, "Help", page)
        app.key(pygame.K_LEFT)
        assert app.page == "Help" and app.spoken[-1].endswith(page)
    app.key(pygame.K_LEFT)
    assert app.page == "Main menu" and app.spoken[-1].endswith("Help")
    open_line(app, "Settings")
    app.key(pygame.K_LEFT)
    assert app.page == "Main menu" and app.spoken[-1].endswith("Settings")
    app.key(pygame.K_LEFT)
    assert app.page == "Main menu" and app.running


def test_right_arrow_works_like_enter_in_the_menus(app):
    open_line(app)
    app.choice = main.PAGES["Main menu"].index("Settings")
    app.key(pygame.K_RIGHT)
    assert app.page == "Settings"
    app.key(pygame.K_RIGHT)
    assert app.page == main.SPEED
    app.key(pygame.K_DOWN)
    app.key(pygame.K_RIGHT)
    assert app.spoken[-1] == "Settings. Speed: 50 percent faster"
    open_line(app, "Help")
    app.key(pygame.K_RIGHT)
    assert app.page == "Learn the sounds"
    played = []
    app.effects = type("Channel", (), {
        "play": lambda self, sound: played.append(sound)})()
    app.key(pygame.K_RIGHT)
    assert played == [app.learn_items()[0][1]]
    open_line(app)
    app.choice = 0
    app.key(pygame.K_RIGHT)
    assert app.page == "game" and app.game.state == READY
    assert app.game.ball == 20                   # it did not also run


def test_about_gives_the_name_and_version(app):
    open_line(app, "Help", "About")
    assert f"LED Football, version {main.VERSION}" in app.spoken[-1]


def test_game_without_indicators_has_only_game_sounds(app):
    app.key(pygame.K_ESCAPE)
    beeps, played = [], []
    app.indicators = False
    open_line(app, "Play")
    count = len(app.spoken)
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
    assert "Touchdown, Home!" in app.message     # still shown on screen
    assert len(app.spoken) == count
    app.key(pygame.K_ESCAPE)
    assert len(app.spoken) == count + 1          # to a screen reader


@pytest.mark.parametrize("blind", (True, False))
@pytest.mark.parametrize("game", (True, False))
@pytest.mark.parametrize("opening", (True, False))
def test_each_kind_of_sound_has_its_own_switch(app, blind, game, opening):
    app.key(pygame.K_ESCAPE)
    for name, value in ((main.BLIND_SOUNDS, blind), (main.GAME_SOUNDS, game),
                        (main.ANNOUNCER, opening)):
        if not value:
            app.change(name)
    app = App(speak=lambda text, interrupt=True: None)   # they were saved
    pygame.mixer.stop()                  # nothing left from other tests
    assert app.welcoming == opening
    app.update(1.6)
    assert app.effects.get_busy() == opening
    app.stop_welcome()
    for name in app.sounds:
        app.effects.stop()
        app.play(name)
        ours = name in main.ORIGINAL_SOUNDS
        assert app.effects.get_busy() == (game if ours else blind), name

    app.start()
    app.game.tacklers, app.game.ball = [[1, 3]], 50
    app.front.stop()
    app.update(0.02)
    assert app.front.get_busy() == blind         # the row in front
    app.clock_channel.stop()
    app.game.events.append(("tick",))
    app.handle_events()
    assert app.clock_channel.get_busy() == game
    for channel in (app.effects, app.front, app.side):
        channel.stop()
    app.game.events.append(("punt", 40))         # a kick, then whistles
    app.handle_events()
    assert app.effects.get_busy() == (blind or game)
    assert (app.effects.get_queue() is not None) == (blind and game)


def test_damaged_settings_turn_the_announcer_on(app):
    main.SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    for text in ("", "[]", "{}"):
        main.SETTINGS.write_text(text)
        assert main.load_setting("announcement")


def test_f1_says_what_to_do_then_opens_the_help_page(app, monkeypatch):
    opened = []
    monkeypatch.setattr(main.webbrowser, "open",
                        lambda url: opened.append(url) or True)
    app.key(pygame.K_UP)
    app.key(pygame.K_F1)
    assert app.paused and not opened
    assert app.tip == app.spoken[-1] and "Right Arrow to run" in app.tip
    app.key(pygame.K_h)                          # the same as F1
    assert opened[0].startswith("file:///")
    assert opened[0].endswith("assets/help.html")
    assert (main.ASSETS / "help.html").exists() and not app.tip


def test_help_after_a_play_explains_s_and_c(app):
    app.game.tacklers = [[1, 1]]
    app.key(pygame.K_RIGHT)
    app.key(pygame.K_F1)
    assert "Press S" in app.tip and "press C" in app.tip
    app.key(pygame.K_s)
    assert not app.tip and app.game.state == READY


def test_next_play_is_spoken_once_but_always_shown(app):
    for turn in range(3):
        app.game.tacklers = [[1, 1]]
        app.key(pygame.K_RIGHT)
        app.key(pygame.K_RIGHT)                  # still pressing run
        run_for(app, 1)
        assert "Tackled" in app.spoken[-1]
        assert (main.NEXT_PLAY in app.spoken[-1]) == (turn == 0)
        assert "S: next play" in app.prompt()
        app.key(pygame.K_s)


def test_help_without_indicators_speaks_only_to_a_screen_reader(app):
    app.indicators = False
    count = len(app.spoken)
    app.reader_running = lambda: False
    app.key(pygame.K_F1)
    assert app.tip and len(app.spoken) == count
    app.key(pygame.K_UP)
    app.reader_running = lambda: True
    app.key(pygame.K_F1)
    assert len(app.spoken) == count + 1


def test_enter_held_from_launching_does_not_start_a_game(app):
    a, spoken, played = start_app()
    a.deaf = 0.6
    a.key(pygame.K_RETURN)
    run_for(a, 2)
    assert a.page == "Main menu" and played == [a.welcome]


def test_mouse_chooses_menu_lines(app):
    app.key(pygame.K_ESCAPE)
    area = app.picture_area()
    row = main.PAGES["Main menu"].index("Help")
    app.click((area.x + 200 * area.w // WIDTH,
               area.y + (CARD.y + 36 + row * ROW + 20) * area.h // HEIGHT))
    assert app.page == "Help"


def test_shift_listens_in_front_and_behind(app):
    heard = []
    app.beep = lambda ch, distance, offset, level: heard.append(distance)
    app.game.column, app.game.tacklers = 3, [[1, 1], [1, 7]]
    app.key(pygame.K_LEFT, shift=True)
    app.key(pygame.K_RIGHT, shift=True)
    assert heard == [2, 4] and app.game.column == 3


def test_words_fit_on_the_screen(app):
    app.game.scores, app.game.down = [140, 140], 4
    app.paused = False
    font = app.picture.font
    assert font(24, True).size(app.score_line())[0] < WIDTH
    assert font(26, True).size(app.prompt())[0] < WIDTH
    app.paused = True
    lines = app.picture.wrap(app.what_to_do() + " Press F1 again for the "
                             "full help.", 28, TIP.w - 60)
    assert 28 + len(lines) * 40 <= TIP.h


def test_version_matches_the_project():
    project = (Path(main.__file__).parent / "pyproject.toml").read_text()
    assert f'version = "{main.VERSION}"' in project


def test_help_page_links_all_lead_somewhere():
    page = (main.ASSETS / "help.html").read_text(encoding="utf-8")
    ids = set(re.findall(r'id="([^"]+)"', page))
    links = re.findall(r'href="#([^"]+)"', page)
    assert links and set(links) <= ids


def start_app():
    spoken, played = [], []
    a = App(speak=lambda text, interrupt=True: spoken.append(text))
    a.busy = True
    a.deaf = 0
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


@pytest.mark.parametrize("key", [pygame.K_RETURN, pygame.K_KP_ENTER,
                                 pygame.K_SPACE, pygame.K_RIGHT,
                                 pygame.K_ESCAPE])
def test_skipping_the_announcer_leads_to_the_menu(app, key):
    a, spoken, played = start_app()
    run_for(a, 2)
    a.key(key)
    assert a.page == "Main menu" and not a.welcoming
    run_for(a, 1)
    assert len(spoken) == 1
    assert spoken[0].startswith("LED Football")
    a.key(pygame.K_DOWN)                 # the next key works in the menu
    assert a.choice == 1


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


def test_settings_turn_the_announcer_off_for_good(app):
    open_line(app, "Settings", main.ANNOUNCER)
    assert "announcement: off" in app.spoken[-1]
    a, spoken, played = start_app()
    run_for(a, 2)
    assert played == [] and spoken[0].startswith("LED Football")
    open_line(app, "Settings", main.ANNOUNCER)
    assert main.load_setting("announcement")


def test_old_settings_file_still_works(app):
    main.SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    main.SETTINGS.write_text('{"guidance": false}')    # before 1.5
    assert main.load_setting("announcement")
