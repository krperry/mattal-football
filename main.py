"""Accessible 1977-style LED football. Run with: python main.py"""
import json
import os
import sys
import webbrowser
from pathlib import Path

import pygame

import sounds
from game import COLUMNS, DEAD, LANES, LIVE, OVER, READY, TEAMS, Game
from picture import HEIGHT, KEYS, WIDTH, Picture

ORDINALS = ("First", "Second", "Third", "Fourth")
MENU = ["Practice, slow defense, best for learning by ear",
        "Pro 1, the original speed", "Pro 2, 50 percent faster",
        "Guidance", "Learn the sounds",
        "How to play", "Quit"]
LEVEL_FOR_MENU = ("Practice", "Pro 1", "Pro 2")

# Keys that screen reader users press for the screen reader, not the game.
CONTROL_KEYS = (pygame.K_LCTRL, pygame.K_RCTRL)
READER_KEYS = CONTROL_KEYS + (
    pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_LALT, pygame.K_RALT,
    pygame.K_LGUI, pygame.K_RGUI, pygame.K_CAPSLOCK, pygame.K_NUMLOCKCLEAR,
    pygame.K_INSERT, pygame.K_KP0)

# Sounds the 1977 unit made. The rest are guidance for playing by ear.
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
    "to the left: press Left Arrow for each yard.",
    "Up Arrow and Down Arrow change rows. There are three rows. A low thud "
    "means you are at the sideline.",
    "Hold Shift with Up or Down Arrow to listen to that row without moving. "
    "A soft tick means nobody is there.",
    "Three tacklers start in a wall across all three rows, so running "
    "straight ahead gains only 2 yards. Move up and down first. That pulls "
    "the wall apart. Then run through a row that goes silent.",
    "After every play press S for status, or C for the score. Either one "
    "sets up the next play. The play starts when you first move.",
    "K kicks, on fourth down only. The computer decides between a punt and "
    "a field goal.",
    "P pauses. R repeats the last message. F2 turns the sounds for the rows "
    "beside you on or off. Escape goes back to the menu.",
    "F1 opens the full help in your web browser.",
    "F3 turns guidance off and on. With guidance off, a game has no speech "
    "and only the sounds the original made, for players who can see the "
    "field. The menus always speak.",
    "F4 turns the opening announcement off and on.",
    "Two players take turns. One plays Home and the other plays Visitor. The "
    "computer always plays defense. Alone, you can play both teams.",
]


def make_speaker():
    """Speak through JAWS, NVDA or another reader, or Windows speech."""
    try:
        from accessible_output2.outputs.auto import Auto
        return Auto().speak
    except Exception as error:
        print("No speech available:", error, file=sys.stderr)
        return lambda text, interrupt=True: print(text)


def load_setting(name):
    """Settings are on until the player turns them off."""
    try:
        return bool(json.loads(SETTINGS.read_text()).get(name, True))
    except (OSError, ValueError, AttributeError):
        return True


def save_settings(**settings):
    try:
        SETTINGS.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS.write_text(json.dumps(settings))
    except OSError:
        pass                             # it still works for this session


class App:
    def __init__(self, speak=None):
        pygame.mixer.pre_init(sounds.RATE, -16, 2, 256)
        pygame.init()
        height = min(HEIGHT, int(pygame.display.Info().current_h * 0.86))
        self.window = pygame.display.set_mode(
            (height * WIDTH // HEIGHT, height), pygame.RESIZABLE)
        self.screen = pygame.Surface((WIDTH, HEIGHT))
        pygame.display.set_caption("LED Football")
        pygame.key.set_repeat()          # one press is one yard
        self.picture = Picture()
        self.pressed = [0.0, None]       # key to light up, and how long
        self.speaker = speak or make_speaker()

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
        self.page = "menu"               # menu, learn, help or game
        self.choice = 0
        self.paused = False
        self.hear_sides = False
        self.guidance = load_setting("guidance")
        self.announce = load_setting("announcement")
        self.panel = "status"
        self.message = ""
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
        self.welcoming = self.announce
        if not self.welcoming:
            self.greet(1.0)              # after the window title

    def greet(self, wait):
        self.say_later(wait, "LED Football. Use Up and Down Arrow, then "
                       "Enter. " + MENU[0])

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
    def say(self, text, always=False):
        """Show a message, and speak it unless a game has guidance off."""
        self.pending.clear()
        self.message = text
        if self.guidance or always or self.page != "game":
            self.speaker(text, interrupt=True)

    def guidance_text(self):
        return ("Guidance on: beeps and speech for playing by ear"
                if self.guidance else
                "Guidance off: original sounds only")

    def save(self):
        save_settings(guidance=self.guidance, announcement=self.announce)

    def toggle_announcement(self):
        self.announce = not self.announce
        self.save()
        self.say("Opening announcement " + (
            "on. You will hear it the next time you start the game."
            if self.announce else "off."), always=True)

    def toggle_guidance(self):
        self.guidance = not self.guidance
        self.save()
        self.front.stop()
        self.side.stop()
        self.last_front = None
        self.say(self.guidance_text(), always=True)

    def say_later(self, seconds, text):
        self.pending.append([seconds, text])

    def play(self, name):
        if self.guidance or name in ORIGINAL_SOUNDS:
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
                if self.guidance:
                    self.play("kick")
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
        if sound:
            self.play(sound)
        if texts:
            self.say_later(wait, " ".join(texts))

    # ---- keys ------------------------------------------------------------
    def open_help(self):
        """Show the help page in the web browser, pausing any play."""
        if self.game and self.game.state == LIVE:
            self.pause(True)
        if not webbrowser.open((ASSETS / "help.html").as_uri()):
            self.say("Could not open the web browser. Choose How to play in "
                     "the menu.", always=True)

    def key(self, key, shift=False):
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
        if key == pygame.K_F4:
            self.toggle_announcement()
        elif key == pygame.K_F1:
            self.open_help()
        elif key == pygame.K_F3:
            self.toggle_guidance()
        elif key == pygame.K_r:
            self.say(self.message)
        elif self.page == "game":
            self.game_key(key, shift)
        else:
            self.menu_key(key)

    def click(self, position):
        """Let the mouse press the keys drawn on the handheld."""
        area = self.picture_area()
        if self.page != "game" or not area.collidepoint(position):
            return
        x = (position[0] - area.x) * WIDTH // area.w
        y = (position[1] - area.y) * HEIGHT // area.h
        for name, (rect, _, _) in KEYS.items():
            if rect.collidepoint(x, y):
                if name == "run":
                    name = "right" if self.game.team == 0 else "left"
                self.key(pygame.key.key_code(name))

    def to_menu(self):
        self.page, self.choice, self.game = "menu", 0, None
        pygame.mixer.stop()
        self.say("Main menu. " + MENU[0])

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
        if self.page == "menu":
            return [self.guidance_text() if item == "Guidance" else item
                    for item in MENU]
        if self.page == "help":
            return HELP
        return [text for text, _ in self.learn_items()]

    def menu_key(self, key):
        items = self.page_items()
        if key == pygame.K_ESCAPE:
            if self.page == "menu":
                self.running = False
            else:
                self.to_menu()
        elif key in (pygame.K_UP, pygame.K_DOWN):
            step = 1 if key == pygame.K_DOWN else -1
            self.choice = (self.choice + step) % len(items)
            self.say(items[self.choice])
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            if self.page == "learn":
                self.effects.play(self.learn_items()[self.choice][1])
            elif self.page == "menu":
                self.choose()

    def choose(self):
        if self.choice < 3:
            self.start(LEVEL_FOR_MENU[self.choice])
        elif self.choice == 3:
            self.toggle_guidance()
        elif self.choice == 4:
            self.page, self.choice = "learn", 0
            self.say("Learn the sounds. Up and Down Arrow to move, Enter to "
                     "play, Escape for the menu. " + self.page_items()[0])
        elif self.choice == 5:
            self.page, self.choice = "help", 0
            self.say("How to play. Down Arrow for the next part, Escape for "
                     "the menu. " + HELP[0])
        else:
            self.running = False

    def start(self, level):
        self.game = Game(level)
        self.page, self.panel, self.paused = "game", "status", False
        self.last_front = None
        self.say(f"{level}. " + self.status_text())

    def pause(self, paused):
        if self.paused != paused:
            self.paused = paused
            self.say("Paused. Press P to go on." if paused else "Go.")

    def game_key(self, key, shift):
        g = self.game
        if key == pygame.K_ESCAPE:
            self.to_menu()
        elif g.state == OVER and key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.to_menu()
        elif key == pygame.K_p:
            if g.state != OVER:
                self.pause(not self.paused)
        elif key == pygame.K_F2:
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
                self.say("Press S for status or C for score to set up the "
                         "next play.")
                return
            if g.state == OVER:
                return
            if key in (pygame.K_UP, pygame.K_DOWN):
                direction = -1 if key == pygame.K_UP else 1
                if shift and self.guidance:
                    self.listen(direction)
                else:
                    g.dodge(direction)
            elif key == pygame.K_k:
                g.kick()
            elif (key == pygame.K_RIGHT) == (g.team == 0):
                g.forward()
            else:                       # the original could not run backward
                self.play("sideline")
            self.handle_events()

    # ---- time ------------------------------------------------------------
    def update(self, seconds):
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
        if self.guidance and self.game.state in (READY, LIVE):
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
            hint = ("PAUSED. Press P to go on." if self.paused else
                    "Arrows: move   S: status   C: score   K: kick   "
                    "F3: guidance   Esc: menu")
        else:
            self.picture.draw_list(self.screen, self.page_items(),
                                   self.choice, self.page == "help")
            hint = "Up and Down: move   Enter: choose   F1: help   Esc: back"
        words = "" if self.page == "help" else self.message
        self.picture.draw_caption(self.screen, words, hint)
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
                    self.key(event.key, bool(event.mod & pygame.KMOD_SHIFT))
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
    lines = []

    def check(name, action):
        try:
            lines.append(f"ok {name}: {action()}")
        except Exception as error:
            lines.append(f"FAILED {name}: {error!r}")

    def check_app():
        app = App(speak=lambda text, interrupt=True: None)
        app.draw()
        app.start("Pro 1")
        app.draw()
        return f"{len(app.sounds) + len(app.beeps)} sounds"

    check("game", check_app)
    check("help page", (ASSETS / "help.html").stat)
    check("announcement", lambda: pygame.mixer.Sound(
        str(ASSETS / "welcome.wav")).get_length())
    check("sound device", lambda: pygame.mixer.get_init() or 1 / 0)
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
    App().run()
