"""Accessible 1977-style LED football. Run with: python main.py"""
import json
import os
import sys
import webbrowser                        # noqa: F401 (tests replace it)
from pathlib import Path

import pygame

import dialog
import gamepad
import sounds
import speech
import together
from game import (COLUMNS, DEAD, DIFFICULTIES, LANES, LEVELS, LIVE, OVER,
                  READY, TEAMS, Game)
from picture import HEIGHT, KEYS, WIDTH, Picture

NAME = "LED Football"
VERSION = "1.14.0"                # keep the same as pyproject.toml
ORDINALS = ("First", "Second", "Third", "Fourth")
SPEED, DIFFICULTY, ANNOUNCER, BLIND_SOUNDS, GAME_SOUNDS = (
    "Speed", "Difficulty", "Opening announcement", "Sounds for blind players",
    "Game sounds")
# Each menu page and its lines. A line named after a page opens that page.
PAGES = {
    "Main menu": ["Play", "Settings", "Help"],
    "Settings": [SPEED, DIFFICULTY, ANNOUNCER, BLIND_SOUNDS,
                 GAME_SOUNDS],
    SPEED: list(LEVELS),
    DIFFICULTY: list(DIFFICULTIES),
    "Help": ["Learn the sounds", "How to play", "About"]}
PARENTS = {line: page for page, lines in PAGES.items() for line in lines}
# Their names in the file, where they are true or false.
STORED = {ANNOUNCER: "announcement", BLIND_SOUNDS: "blind_sounds"}
DEFAULTS = {SPEED: "regular", DIFFICULTY: "original"}
READING = ("How to play", "About")       # pages of text, one part at a time
NEXT_PLAY = "Press S for the next play, or C for the score."

# Keys that screen reader users press for the screen reader, not the game.
CONTROL_KEYS = (pygame.K_LCTRL, pygame.K_RCTRL)
# While the announcer talks these only skip it: nobody has heard the menu.
CHOOSE_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE,
               pygame.K_RIGHT, pygame.K_ESCAPE)
READER_KEYS = CONTROL_KEYS + (
    pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_LALT, pygame.K_RALT,
    pygame.K_LGUI, pygame.K_RGUI, pygame.K_CAPSLOCK, pygame.K_NUMLOCKCLEAR,
    pygame.K_INSERT, pygame.K_KP0)

# Many laptops need Fn for the F keys, so letters do the same jobs.
SAME_KEYS = {pygame.K_h: pygame.K_F1}

# Sounds the 1977 unit made. The rest are sound indicators, for
# playing by ear.
ORIGINAL_SOUNDS = ("charge", "whistle", "double_whistle", "tick", "ten_yards")
# PyInstaller unpacks our files to the folder named by sys._MEIPASS.
ASSETS = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "assets"
SETTINGS = Path(os.environ.get("APPDATA", Path.home())) / "LED Football" \
    / "settings.json"

HELP = [
    "Hear the field from the runner's position. A beep means a tackler is in "
    "your row, in front of you. High and fast means he is right next to you. "
    "Deep and slow means he is far away. Silence means nobody is in front.",
    "Home runs to the right: press Right Arrow for each yard. Visitor runs "
    "to the left: press Left Arrow for each yard. The opposite arrow runs "
    "backward if there is room behind you.",
    "Up Arrow and Down Arrow change rows. There are three rows. A low thud "
    "means you are at the sideline.",
    "Hold Shift with an arrow to listen that way without moving. A soft tick "
    "means nobody is there.",
    "Three tacklers start in a wall across all three rows, so running "
    "straight ahead gains only 2 yards. Move up and down first. That pulls "
    "the wall apart. Then run through a row that goes silent.",
    "After every play press S for status, or C for the score. Either one "
    "sets up the next play. The play starts when you first move.",
    "K kicks, on fourth down only. The computer decides between a punt and "
    "a field goal.",
    "F, for freeze, pauses the game, and goes on again. R repeats the last "
    "message, and so does Grave, the key above Tab. F2 turns the sounds for "
    "the rows beside you on or off. Escape goes back to the menu.",
    "F1 or H tells you what to do now. Press it again for the full help in "
    "your web browser.",
    "Settings, in the main menu, has five choices. Speed is how often the "
    "tacklers move: half, regular, 50 percent faster or super fast.",
    "Difficulty is how well the tacklers move. On original, every step is "
    "toward you, as in the 1977 game. On medium some steps go any way at "
    "all, and on easy about half do.",
    "The opening announcement can be on or off. So can the sounds for blind "
    "players. When those are off, a game has only game sounds, for players "
    "who can see the field. Game sounds are the clock tick, the whistles, the "
    "first down beep and the touchdown tune. They can be off too. Turning one "
    "of the three off does not change the others.",
    "Two players take turns. One plays Home and the other plays Visitor. The "
    "computer always plays defense. Alone, you can play both teams.",
]


ABOUT = [
    f"{NAME}, version {VERSION}. An accessible version of the handheld "
    "football game that Mattel Electronics made in 1977. This is a fan-made "
    "game and is not connected with Mattel. The source code is at "
    "github.com/krperry/mattal-football."]


def fill_menus():
    """Alone, the game has lines for updates and reports. In the pack, the
    pack has them."""
    alone = together.alone()
    PAGES["Main menu"] = ["Play", "Settings", "Help",
                          *[together.CHECK] * alone]
    PAGES["Settings"] = [SPEED, DIFFICULTY, ANNOUNCER, BLIND_SOUNDS,
                         GAME_SOUNDS, *together.options(),
                         *together.look_option()]
    PAGES["Help"] = ["Learn the sounds", "How to play", "About",
                     *[together.REPORT, together.FOLDER] * alone]
    PARENTS.update({line: page for page, lines in PAGES.items()
                    for line in lines})


def load_settings():
    """All that is saved, or nothing if the file makes no sense."""
    try:
        saved = json.loads(SETTINGS.read_text())
    except (OSError, ValueError):
        saved = {}
    return saved if isinstance(saved, dict) else {}


def load_shared():
    """The settings that follow the pack, and which of them are our own."""
    saved = load_settings()
    return together.open_choices({**saved, **{
        name: "on" if saved[key] else "off"
        for name, key in STORED.items() if key in saved}})


def load_setting(name):
    """Settings are on until the player turns them off."""
    try:
        return bool(json.loads(SETTINGS.read_text()).get(name, True))
    except (OSError, ValueError, AttributeError):
        return True


def load_choice(name):
    """The saved speed or difficulty, or the default if it makes no sense."""
    try:
        line = json.loads(SETTINGS.read_text())[name.lower()]
    except (OSError, ValueError, KeyError, TypeError):
        line = None
    return line if line in PAGES[name] else DEFAULTS[name]


def save_settings(**settings):
    together.save_file(SETTINGS, settings)


class App:
    def __init__(self, speak=None, reader=lambda: True):
        self.sound_ok = together.open_sound(sounds.RATE, -16, 2, 256)
        pygame.display.init()            # not pygame.init(), which would
        pygame.font.init()               # look for game controllers
        fill_menus()
        self.extras = together.Extras(
            self, NAME, VERSION, "led-football") if together.alone() else None
        desktop = together.screen_size()
        height = min(HEIGHT, int(desktop[1] * 0.86))
        self.window = pygame.display.set_mode(
            (height * WIDTH // HEIGHT, height), pygame.RESIZABLE)
        self.screen = pygame.Surface((WIDTH, HEIGHT))
        pygame.display.set_caption(NAME)
        pygame.key.set_repeat()          # one press is one yard
        self.picture = Picture()
        self.pressed = [0.0, None]       # key to light up, and how long
        self.speaker, self.reader_running = (
            (speak, reader) if speak else speech.make_speaker()[:2])

        def load(wave):
            return pygame.sndarray.make_sound(sounds.to_pcm(wave))
        self.sounds = {n: load(getattr(sounds, n)()) for n in (
            "charge", "whistle", "double_whistle", "step", "sideline",
            "clear", "kick", "tick", "ten_yards")}
        self.beeps = [load(sounds.defender(d)) for d in range(COLUMNS)]
        pygame.mixer.set_reserved(4)
        self.front, self.side, self.effects, self.clock_channel = (
            pygame.mixer.Channel(i) for i in range(4))

        self.game = None
        self.page = "Main menu"          # a menu page, or "game"
        self.choice = 0
        self.paused = False
        self.hear_sides = False
        self.chosen = {name: load_choice(name) for name in DEFAULTS}
        self.shared, self.own = load_shared()
        self.indicators = self.shared[BLIND_SOUNDS] == "on"
        self.game_sounds = load_setting("game_sounds")
        self.announce = self.shared[ANNOUNCER] == "on"
        self.panel = "status"
        self.message = ""
        self.tip = ""                    # the "what to do now" box
        self.told_next_play = False
        self.deaf = 0.6                  # see key()
        self.pending = []                # [seconds left, text]
        self.beep_wait = 0.0
        self.last_front = None
        self.side_turn = -1
        self.blink = 0.0
        self.running = True
        # The announcer waits a moment, so the screen reader can say the
        # window title first. The menu speaks when the announcer is done.
        self.welcome = pygame.mixer.Sound(str(ASSETS / "welcome.wav"))
        self.welcome_wait = 1.5
        self.welcoming = self.announce and self.sound_ok
        if not self.welcoming:
            self.greet(1.0)              # after the window title

    def greet(self, wait):
        trouble = "" if self.sound_ok else together.NO_SOUND
        self.say_later(wait, f"{NAME}. {trouble}Use Up and Down Arrow, "
                       "then Enter. " + self.page_items()[0])

    def stop_welcome(self):
        self.welcoming = False
        self.welcome.stop()

    def update_welcome(self, seconds):
        if self.welcome_wait > 0:
            self.welcome_wait -= seconds
            if self.welcome_wait <= 0:
                self.effects.play(self.welcome)
        elif not self.effects.get_busy():
            self.welcoming = False
            self.greet(0)

    # ---- speech and sound ------------------------------------------------
    def say(self, text, always=False, reader=False):
        """Show a message, and speak it if this player wants speech.

        With the sounds for blind players off, a game is silent. Menus and
        help (reader=True) still go to a screen reader if one is running.
        """
        self.pending.clear()
        self.message = text
        self.speak(text, always, reader)

    def speak(self, text, always=False, reader=False):
        reader = reader or self.page != "game"
        if (self.indicators or always
                or (reader and self.reader_running())):
            self.speaker(text, interrupt=True)

    def setting_text(self, name):
        if name in self.chosen:
            return f"{name}: {self.chosen[name]}"
        on = self.game_sounds if name == GAME_SOUNDS else self.extras_on(name)
        return f"{name}: " + ("on" if on else "off")

    def extras_on(self, name):
        """For together.py and gamepad.py."""
        if name == ANNOUNCER:
            return self.announce
        if name == BLIND_SOUNDS:
            return self.indicators
        return self.shared[name] == "on"

    def set_option(self, name, value):
        """The player chose this here, so it stops following the pack."""
        self.shared[name] = value
        if name == ANNOUNCER:
            self.announce = value == "on"
        elif name == BLIND_SOUNDS:
            self.indicators = value == "on"
        self.own.add(name)
        self.save()

    def change(self, name):
        """Switch a setting on or off, save it, and always say the result."""
        if name == GAME_SOUNDS:
            self.game_sounds = not self.game_sounds
            self.save()
        else:
            self.set_option(name, "off" if self.extras_on(name) else "on")
        self.say(self.setting_text(name), always=True)

    def pick(self, name, line):
        """Save a speed or difficulty, say it, and go back to Settings."""
        self.chosen[name] = line
        self.save()
        self.page, self.choice = "Settings", PAGES["Settings"].index(name)
        self.say(f"Settings. {self.setting_text(name)}", always=True)

    def save(self):
        kept = together.to_save(self.shared, self.own, load_settings())
        for name, key in STORED.items():
            if name in kept:
                kept[key] = kept.pop(name) == "on"
        save_settings(
            game_sounds=self.game_sounds, **kept,
            **{name.lower(): line for name, line in self.chosen.items()})

    def say_later(self, seconds, text):
        self.pending.append([seconds, text])

    def wants(self, name):
        """Game sounds and sounds for blind players each have a switch."""
        return (self.game_sounds if name in ORIGINAL_SOUNDS
                else self.indicators)

    def play(self, name):
        if self.wants(name):
            self.effects.play(self.sounds[name])

    def lane_volume(self, offset, level):
        """Pan the row above or below to an ear, from the runner's view.

        Home faces right, so the row above is on the left hand. Visitor
        faces left, so it is on the right hand.
        """
        if offset == 0:
            return level, level
        left = (offset < 0) == (self.game.team == 0)
        return (level, 0.0) if left else (0.0, level)

    def beep(self, channel, distance, offset, level):
        channel.play(self.beeps[distance])
        channel.set_volume(*self.lane_volume(offset, level))

    def update_radar(self, seconds):
        """Beep for a tackler in front. Silence means the row is clear."""
        game = self.game
        self.beep_wait -= seconds
        front = game.distance_ahead()
        if front != self.last_front:
            self.last_front = front
            self.beep_wait = 0.0
            if front is None:
                self.front.stop()
        if self.beep_wait > 0:
            return
        self.beep_wait = 0.12 + 0.05 * ((front or 5) - 1)
        if front is not None:
            self.beep(self.front, front, 0, 1.0)
        if self.hear_sides:
            self.side_turn = -self.side_turn
            distance = game.distance_ahead(game.lane + self.side_turn)
            if distance is not None:
                self.beep(self.side, distance, self.side_turn, 0.35)

    def listen_along(self, ahead):
        """Listen in front of or behind the runner in his own row."""
        distance = (self.game.distance_ahead() if ahead
                    else self.game.distance_behind())
        if distance is None:
            self.play("clear")
        else:
            self.beep(self.side, distance, 0, 1.0)

    def listen(self, offset):
        lane = self.game.lane + offset
        if not 0 <= lane < LANES:
            self.play("sideline")
            return
        distance = self.game.distance_ahead(lane)
        if distance is None:
            self.play("clear")
        else:
            self.beep(self.side, distance, offset, 1.0)

    # ---- what the numbers mean, in words ---------------------------------
    def status_text(self):
        g = self.game
        side, yard = g.side_and_yard
        place = "50" if yard == 50 else f"{TEAMS[side]} {yard}"
        need = "goal" if g.to_go is None else f"{g.to_go} to go"
        way = "right" if g.team == 0 else "left"
        return (f"{TEAMS[g.team]} ball, running {way}. "
                f"{ORDINALS[g.down - 1]} and {need}, on the {place}.")

    def score_text(self):
        g = self.game
        return (f"Home {g.scores[0]}, Visitor {g.scores[1]}. "
                f"Quarter {g.quarter}, {g.clock:.1f} minutes left.")

    def handle_events(self):
        texts, sound, wait = [], None, 0.0
        for event in self.game.events:
            kind = event[0]
            if kind == "step":
                self.play("step")
            elif kind == "tick":
                if self.wants("tick"):
                    self.clock_channel.play(self.sounds["tick"])
            elif kind == "ten yards":
                self.play("ten_yards")
            elif kind == "sideline":
                self.play("sideline")
            elif kind == "no kick":
                texts.append("You can kick only on fourth down.")
            elif kind == "tackle":
                _, side, gain, result = event
                sound, wait, self.blink = "whistle", 0.4, 3.0
                yards = "No gain" if gain == 0 else (
                    f"Gain of {gain}")
                texts.append(f"Tackled {side}. {yards}.")
                if result == "first down":
                    texts.append("First down!")
                elif result == "turnover":
                    sound, wait = "double_whistle", 0.9
                    texts.append(f"{TEAMS[self.game.team]} takes over.")
            elif kind in ("touchdown", "field goal"):
                sound, wait = "charge", 1.35
                texts.append(f"{kind.capitalize()}, {TEAMS[event[1]]}!")
            elif kind == "punt":
                if self.indicators:
                    self.play("kick")
                    if self.wants("double_whistle"):
                        self.effects.queue(self.sounds["double_whistle"])
                else:
                    self.play("double_whistle")
                wait = 1.2
                texts.append(f"Punt, {event[1]} yards. "
                             f"{TEAMS[self.game.team]} ball.")
            elif kind == "quarter over":
                texts.append(f"End of quarter {event[1]}.")
            elif kind == "game over":
                home, visitor = self.game.scores
                winner = ("Tie game" if home == visitor else
                          f"{TEAMS[visitor > home]} wins")
                texts.append(f"Game over. {winner}. Home {home}, Visitor "
                             f"{visitor}. Press Enter for the menu.")
        self.game.events.clear()
        if texts and self.game.state == DEAD and not self.told_next_play:
            self.told_next_play = True   # said once, always on the screen
            texts.append(NEXT_PLAY)
        if sound:
            self.play(sound)
        if texts:
            self.say_later(wait, " ".join(texts))

    # ---- keys ------------------------------------------------------------
    def what_to_do(self):
        """One sentence or two about what the player can do right now."""
        g = self.game
        if self.page != "game":
            leave = ("Escape closes the game." if self.page == "Main menu"
                     else "Left Arrow or Escape goes back.")
            if self.page in READING:
                return ("Press Up or Down Arrow to read the other parts. "
                        + leave)
            return ("Press Up or Down Arrow to choose, then Enter or Right "
                    "Arrow. Or click with the mouse. " + leave)
        if g.state == OVER:
            return "The game is over. Press Enter for the menu."
        if g.state == DEAD:
            return ("The play is over. Press S to start the next play. Or "
                    "press C to see the score and start the next play.")
        run, back = ("Right", "Left") if g.team == 0 else ("Left", "Right")
        text = (f"{TEAMS[g.team]} has the ball. Press {run} Arrow to run and "
                f"{back} Arrow to back up. Up and Down Arrow change rows. "
                "Stay away from the tacklers.")
        if g.down == 4:
            text += " It is fourth down, so you can also press K to kick."
        if self.paused:
            text = "The game is paused. Press F to go on. " + text
        return text

    def prompt(self):
        """The same thing in a few words, always on the screen."""
        g = self.game
        if self.page != "game":
            return ""
        if self.paused:
            return "PAUSED. Press F to go on."
        if g.state == OVER:
            return "Press Enter for the menu"
        if g.state == DEAD:
            return "S: next play     C: score and next play"
        run = "Right" if g.team == 0 else "Left"
        return (f"{run} Arrow: run     Up and Down: change rows"
                + ("     K: kick" if g.down == 4 else ""))

    def score_line(self):
        g = self.game
        if g is None:
            if self.page == "Main menu":
                return NAME
            count = len(self.page_items())
            if self.page in READING and count > 1:
                return f"{self.page}, part {self.choice + 1} of {count}"
            return self.page
        need = "goal" if g.to_go is None else g.to_go
        return (f"Home {g.scores[0]}   Visitor {g.scores[1]}   "
                f"Quarter {g.quarter}   {g.clock:.1f} left   "
                f"{ORDINALS[g.down - 1]} and {need}")

    def show_help(self):
        """First press: what to do now. Second press: the full help page."""
        if self.tip:
            self.tip = ""
            if together.open_page((ASSETS / "help.html").as_uri()):
                return
            self.say("Could not open the web browser. Choose Help in the "
                     "main menu.", reader=True)
            return
        if self.game and self.game.state == LIVE:
            self.paused = True
        self.pending.clear()
        self.tip = self.what_to_do() + " Press F1 again for the full help."
        self.speak(self.tip, reader=True)

    def key(self, key, shift=False):
        """Handle one key press.

        A key held down while the game opens, such as the Enter that started
        it, must not count: it would skip the announcer and start a game.
        """
        if self.deaf > 0:
            return
        key = SAME_KEYS.get(key, key)
        name = {pygame.K_LEFT: "run", pygame.K_RIGHT: "run"}.get(
            key, pygame.key.name(key))
        self.pressed = [0.15, name]
        if key in READER_KEYS:
            # Control quiets the announcer, as it quiets a screen reader.
            if (key in CONTROL_KEYS and self.welcoming
                    and self.welcome_wait <= 0):
                self.stop_welcome()
                self.greet(0.5)
            return
        if self.welcoming:
            self.stop_welcome()
            self.greet(0.5)              # unless this key says something
            if key in CHOOSE_KEYS:       # the menu has not been heard yet
                return
        if key != pygame.K_F1:
            self.tip = ""
        if key == pygame.K_F1:
            self.show_help()
            return
        elif key in (pygame.K_r, pygame.K_BACKQUOTE):
            self.say(self.message)
        elif self.page == "game":
            self.game_key(key, shift)
        else:
            self.menu_key(key)

    def click(self, position):
        """Let the mouse press the drawn keys and choose menu lines."""
        area = self.picture_area()
        if not area.collidepoint(position):
            return
        x = (position[0] - area.x) * WIDTH // area.w
        y = (position[1] - area.y) * HEIGHT // area.h
        if self.tip:
            self.tip = ""
            return
        if self.page != "game" and self.page not in READING:
            row = self.picture.item_at(x, y, len(self.page_items()))
            if row is not None:
                if self.welcoming:       # a click does choose
                    self.stop_welcome()
                self.choice = row
                self.key(pygame.K_RETURN)
            return
        for name, (rect, _, _) in KEYS.items():
            if self.page == "game" and rect.collidepoint(x, y):
                if name == "run":        # the two halves of the run key
                    name = "left" if x < rect.centerx else "right"
                self.key(pygame.key.key_code(name))

    def to_menu(self):
        self.game = None
        pygame.mixer.stop()
        self.open_page("Main menu")

    def open_page(self, page, line=None):
        """Show a menu page, starting on the given line or the first."""
        self.page = page
        self.choice = PAGES[page].index(line) if line else 0
        how = {"Learn the sounds": " Press Enter to hear each one.",
               "How to play": " Press Down Arrow for the next part.",
               }.get(page, "")
        self.say(f"{page}.{how} {self.page_items()[self.choice]}")

    def learn_items(self):
        items = [(f"Tackler {d} yard{'s' * (d > 1)} in front", self.beeps[d])
                 for d in range(1, COLUMNS)]
        names = (("Your step", "step"), ("Sideline", "sideline"),
                 ("Listened to a row and it is clear", "clear"),
                 ("Clock ticking during a play", "tick"),
                 ("You made the first down", "ten_yards"),
                 ("Tackled", "whistle"),
                 ("Lost the ball", "double_whistle"),
                 ("Kick", "kick"),
                 ("Touchdown or field goal", "charge"))
        return items + [(text, self.sounds[n]) for text, n in names]

    def page_items(self):
        if self.page == "How to play":
            return HELP
        if self.page == "About":
            return ABOUT
        if self.page == "Learn the sounds":
            return [text for text, _ in self.learn_items()]
        if self.page in self.chosen:
            now = self.chosen[self.page]
            return [line.capitalize() + ", selected" * (line == now)
                    for line in PAGES[self.page]]
        return [self.setting_text(line) if self.page == "Settings"
                else self.extras.words(line) if self.extras else line
                for line in PAGES[self.page]]

    def menu_key(self, key):
        items = self.page_items()
        if key == pygame.K_ESCAPE:
            if self.page == "Main menu":
                self.running = False
            else:
                self.open_page(PARENTS[self.page], self.page)
        elif key == pygame.K_LEFT:       # back, but never out of the game
            if self.page != "Main menu":
                self.open_page(PARENTS[self.page], self.page)
        elif key in (pygame.K_UP, pygame.K_DOWN):
            step = 1 if key == pygame.K_DOWN else -1
            self.choice = (self.choice + step) % len(items)
            self.say(items[self.choice])
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE,
                     pygame.K_RIGHT):
            if self.page == "Learn the sounds":
                self.effects.play(self.learn_items()[self.choice][1])
            elif self.page in PAGES:
                self.choose(PAGES[self.page][self.choice])

    def choose(self, line):
        if line == "Play":
            self.start()
        elif self.extras and line in self.extras.actions():
            self.extras.actions()[line]()
        elif self.page in self.chosen:
            self.pick(self.page, line)
        elif line in self.chosen:
            self.open_page(line, self.chosen[line])
        elif self.page == "Settings":
            self.change(line)
        else:
            self.open_page(line)

    def start(self):
        speed, difficulty = self.chosen[SPEED], self.chosen[DIFFICULTY]
        self.game = Game(speed, difficulty=difficulty)
        self.page, self.panel, self.paused = "game", "status", False
        self.last_front = None
        self.say(f"Speed: {speed}. Difficulty: {difficulty}. "
                 + self.status_text())

    def pause(self, paused):
        if self.paused != paused:
            self.paused = paused
            self.say("Paused. Press F to go on." if paused else "Go.")

    def game_key(self, key, shift):
        g = self.game
        if key == pygame.K_ESCAPE:
            self.to_menu()
        elif g.state == OVER and key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.to_menu()
        elif key in (pygame.K_f, pygame.K_p):
            if g.state != OVER:
                self.pause(not self.paused)
        elif key == pygame.K_F2 and self.indicators:
            self.hear_sides = not self.hear_sides
            self.say("Side rows " + ("on." if self.hear_sides else "off."))
        elif self.paused:
            return
        elif key in (pygame.K_s, pygame.K_c):
            if g.state == LIVE:
                return
            g.set_up()
            self.blink = 0.0
            self.last_front = None
            self.panel = "status" if key == pygame.K_s else "score"
            self.say(self.status_text() if self.panel == "status"
                     else self.score_text())
        elif key in (pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT,
                     pygame.K_RIGHT, pygame.K_k):
            if g.state == DEAD:
                # Do not talk over the tackle message: the player is often
                # still pressing the run key. F1 says what to do.
                self.play("sideline")
                return
            if g.state == OVER:
                return
            if key in (pygame.K_UP, pygame.K_DOWN):
                direction = -1 if key == pygame.K_UP else 1
                if shift and self.indicators:
                    self.listen(direction)
                else:
                    g.dodge(direction)
            elif key == pygame.K_k:
                g.kick()
            else:
                ahead = (key == pygame.K_RIGHT) == (g.team == 0)
                if shift and self.indicators:
                    self.listen_along(ahead)
                elif ahead:
                    g.forward()
                else:
                    g.back()
            self.handle_events()

    # ---- time ------------------------------------------------------------
    def update(self, seconds):
        self.deaf = max(0.0, self.deaf - seconds)
        if self.welcoming:
            self.update_welcome(seconds)
        for item in list(self.pending):
            item[0] -= seconds
            if item[0] <= 0 and item in self.pending:
                self.say(item[1])
        self.blink = max(0.0, self.blink - seconds)
        self.pressed[0] -= seconds
        if self.page != "game" or self.paused:
            return
        self.game.update(seconds)
        self.handle_events()
        if self.indicators and self.game.state in (READY, LIVE):
            self.update_radar(seconds)

    # ---- picture ---------------------------------------------------------
    def picture_area(self):
        """Where the handheld sits in the window, whatever its size."""
        w, h = self.window.get_size()
        scale = min(w / WIDTH, h / HEIGHT)
        area = pygame.Rect(0, 0, max(1, int(WIDTH * scale)),
                           max(1, int(HEIGHT * scale)))
        area.center = w // 2, h // 2
        return area

    def draw(self):
        if self.page == "game":
            pressed = self.pressed[1] if self.pressed[0] > 0 else None
            self.picture.draw_game(self.screen, self.game, self.panel,
                                   self.blink, pressed)
            hint = "F: pause   F1 or H: help   Esc: menu"
        else:
            self.picture.draw_list(self.screen, self.page_items(),
                                   self.choice, self.page in READING)
            hint = ("Up and Down: move   Enter or Right: choose   "
                    "F1 or H: help   "
                    + ("Esc: quit" if self.page == "Main menu"
                       else "Left or Esc: back"))
        if self.tip:
            self.picture.draw_tip(self.screen, self.tip)
        words = "" if self.page in READING else self.message
        self.picture.draw_caption(self.screen, self.score_line(), words,
                                  self.prompt(), hint)
        area = self.picture_area()
        self.window.fill((0, 0, 0))
        self.window.blit(
            pygame.transform.smoothscale(self.screen, area.size), area)
        pygame.display.flip()

    def run(self):
        clock = pygame.time.Clock()
        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    if event.mod & pygame.KMOD_ALT:
                        continue         # Alt+F4 closes, Alt+Tab switches
                    self.key(dialog.key_of(event), bool(event.mod & pygame.KMOD_SHIFT))
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:
                        self.click(event.pos)
                elif event.type == pygame.WINDOWFOCUSLOST:
                    if self.game and self.game.state == LIVE:
                        self.pause(True)
            self.update(min(clock.tick(60) / 1000, 0.1))
            self.draw()
        pygame.quit()


def self_test(path):
    """Write a report proving that a packaged copy has all it needs.

    Makes no sound and speaks nothing. Run: LEDFootball --self-test FILE
    """
    lines = [f"version {VERSION}"]

    def check(name, action):
        try:
            lines.append(f"ok {name}: {action()}")
        except Exception as error:
            lines.append(f"FAILED {name}: {error!r}")

    def check_app():
        app = App(speak=lambda text, interrupt=True: None)
        app.draw()
        app.start()
        app.draw()
        return f"{len(app.sounds) + len(app.beeps)} sounds"

    check("game", check_app)
    check("help page", (ASSETS / "help.html").stat)
    check("announcement", lambda: pygame.mixer.Sound(
        str(ASSETS / "welcome.wav")).get_length())
    check("sound device", lambda: pygame.mixer.get_init() or 1 / 0)
    check("game controllers", lambda: gamepad.READY or 1 / 0)
    try:
        import accessible_output2
        from accessible_output2 import outputs
        for name in ("nvda", "jaws", "sapi5"):
            check(name, getattr(outputs, name).output_class)
        check("speaking through", lambda: type(
            outputs.auto.Auto().get_first_available_output()).__name__)
        for dll in ("nvdaControllerClient64.dll",):
            check(dll, lambda: accessible_output2.load_library(dll))
    except Exception as error:
        lines.append(f"FAILED speech: {error!r}")
    with open(path, "w", encoding="utf-8") as report:
        report.write("\n".join(lines) + "\n")
    pygame.quit()
    return any(line.startswith("FAILED") for line in lines)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        sys.exit(self_test(sys.argv[2]))
    together.run(App, NAME, VERSION, "led-football")
