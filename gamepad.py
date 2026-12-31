"""Game controllers for every LED game, and for the menu of all of them.

The buttons and sticks press the keys that a game already has. Its loop gets
them from pygame.event.get, like those of a keyboard, so the rules, the menus
and the speech of the games stay as they are. gamepad_keys.py tells which
button is which key.

The setting Game controllers starts as off. Until the player turns it on,
nothing here looks for a controller. A controller or its driver may be broken,
so no error of theirs may end a game.

This file and gamepad_keys.py are the same in all the games. They are kept in
led-games, and share_gamepad.py there copies them.
"""
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Callable

import pygame

import gamepad_keys

try:
    import crashlog
except ImportError:                      # the Android app comes without it
    import contextlib
    import types
    crashlog = types.SimpleNamespace(
        fact=lambda text: None, forget=lambda path: None,
        slow=lambda what: contextlib.nullcontext())
from gamepad_keys import CORNERS, PAGE, WAYS, Mode, Moment

try:
    from pygame._sdl2 import controller as known
    READY = hasattr(pygame, "joystick")
except ImportError:                      # such as on Android
    known, READY = None, False

DATA = Path(os.environ.get("APPDATA", Path.home())) / "LED Games"
SETTINGS = DATA / "controller.json"      # for all the games
SWITCH = "Controller vibration"          # its line in Settings
CONTROLLERS = "Game controllers"         # and the one that allows them
# The Android app has menus of its own, and controllers always work there.
PHONE = sys.platform != "win32" or "ledphone" in sys.modules
SAFE = 3.0                               # seconds that prove a good start
SLOW = 0.1                               # vibrating may not take longer
POLL = 0.003                             # seconds between two looks
PUSHED, LET_GO = 0.55, 0.4               # how far a stick or trigger goes
FIRST_REPEAT, REPEAT = 0.45, 0.13        # a direction that is held in a list
SETTLE = 0.3                             # a window opens: who holds what?
TIP = 4.0                                # seconds that a choice is shown
LOCAL = {"space": "K_SPACE", "enter": "K_RETURN", "escape": "K_ESCAPE",
         "backspace": "K_BACKSPACE", "grave": "K_BACKQUOTE",
         "delete": "K_DELETE", "tab": "K_TAB",
         "home": "K_HOME", "end": "K_END", "page up": "K_PAGEUP",
         "page down": "K_PAGEDOWN", "minus": "K_MINUS", "slash": "K_SLASH",
         "period": "K_PERIOD", "comma": "K_COMMA", "up": "K_UP",
         "down": "K_DOWN", "left": "K_LEFT", "right": "K_RIGHT"}


def key_code(name: str) -> int:
    if len(name) == 1:
        return ord(name.lower())
    return getattr(pygame, LOCAL.get(name) or f"K_{name.upper()}")


# ---- vibration -----------------------------------------------------------
# What a game plays also shakes the controller. The strengths are for the
# slow and the fast motor. The first pattern that fits the name counts.
STRONG, HIT, TAP, TICK = ((1.0, 0.8, 380), (0.6, 0.7, 170), (0.2, 0.5, 80),
                          (0.0, 0.35, 45))
LONG = (0.5, 0.7, 700)
FEEL = [(re.compile(f"^(?:{names})$"), shake) for names, shake in (
    # Never: menus, steps and warnings that come again and again.
    ("move|choose|count_in|step|own_step|my_step|his_step|his_feet|tick|"
     "clock_tick|heart|engine|running|wind|meter|power_tick|bounce|"
     "ball|square|typed|key_tone|runs|"
     "flying|puck|roll_on|key|edge_tone|dribble", None),
    ("crash|explosion|knockout|mine_blows|ship_hit|hit_mine|burned|tagged|"
     "body_hit|struck|falls|fall|down|tilt|his_punch|target_tune|sinking|"
     "sink|whistle|double_whistle|stopped|hold|try_lost|drained|broken|"
     "caught|raspberry|foul_tone|queen|war|strike|bullseye|"
     "nil_failed|moon", STRONG),
    ("win|victory|victory_siren|champion|fanfare|final_tune|game_won|goal|"
     "charge|touchdown|sector_done|all_clear|wall_gone|solved|gin|"
     "cup_tune|winner|treasure|mate|dock_done|won|sirens|wave_over", LONG),
    ("racket|flipper|bumper|crack|swing|glove_hit|bump|clash|parry|"
     "took_one|blocked|block|save|pads|post|posts|rim|brick|steel|drain|"
     "missed|miss|shot|kick|boot|catch|throw|tag|fire|launch|drop|hit|"
     "lost|loose|loose_ball|check|poke|slip|holed|land|basket|swish|"
     "points|got_token|pickup_taken|knock|meld|melded|trick|book|jump|"
     "wall_hit|barrier|gutter|pin_beep|kicked|shooter|twang|blackjack|bust|"
     "lose|bad|wrong|out|over|penalty|grip|swing|shift|contest|"
     "buzzer|horn|final_horn|goes_home|free_ball|squeak", HIT),
    ("your_turn|hit_now|now|shot_open|open_way|open_pass|on_target|in_line|"
     "in_range|near|ready|warning|incoming|alarm|torpedo_runs|charge_up|"
     "his_windup|his_shot|clash_soon|enemy_shot|enemy_warns|watch_out|"
     "curve_ahead|mine_near|place|put|take|castle|check|crown|pick_up|home|"
     "draw_card|roll|moved|panel|match|flip|pressed|turned|marker|walk|"
     "found|point|clue|picked|peg|signal|note|fielded|gear_step|lap_done|"
     "ten_yards|first_down|snap|bet|raised", TAP),
    ("edge|refused|no_way|not_now|sideline|nothing|useless|not_ready|"
     "not_charged|empty|locked|no_energy|no_missile|bump_soft|lane|clear",
     TICK))]


def feel(name: str) -> tuple[float, float, int] | None:
    return next((shake for names, shake in FEEL if names.match(name)), None)


class Vibration:
    """The setting, which the menu of all games changes."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or SETTINGS
        self.shake = lambda how: None    # Controllers puts its own here
        try:
            self.on = bool(json.loads(self.path.read_text("utf-8"))
                           .get("vibration", True))
        except (OSError, ValueError, AttributeError):
            self.on = True

    def follow(self, on: bool) -> None:
        """A program has a setting of its own, and saves it itself."""
        if on != self.on:
            self.on = on
            self.shake(HIT)

    def switch(self, on: bool | None = None) -> None:
        self.on = not self.on if on is None else on
        self.shake(HIT)                  # it is felt when it goes on
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({"vibration": self.on}), "utf-8")
        except OSError:
            pass                         # it still works for this session


# ---- the controllers -----------------------------------------------------
BUTTONS = {} if not READY else {
    "a": pygame.CONTROLLER_BUTTON_A, "b": pygame.CONTROLLER_BUTTON_B,
    "x": pygame.CONTROLLER_BUTTON_X, "y": pygame.CONTROLLER_BUTTON_Y,
    "lb": pygame.CONTROLLER_BUTTON_LEFTSHOULDER,
    "rb": pygame.CONTROLLER_BUTTON_RIGHTSHOULDER,
    "back": pygame.CONTROLLER_BUTTON_BACK,
    "start": pygame.CONTROLLER_BUTTON_START,
    "ls": pygame.CONTROLLER_BUTTON_LEFTSTICK,
    "rs": pygame.CONTROLLER_BUTTON_RIGHTSTICK,
    "up": pygame.CONTROLLER_BUTTON_DPAD_UP,
    "down": pygame.CONTROLLER_BUTTON_DPAD_DOWN,
    "left": pygame.CONTROLLER_BUTTON_DPAD_LEFT,
    "right": pygame.CONTROLLER_BUTTON_DPAD_RIGHT}
# For a controller that the system has no layout for.
PLAIN = ("a", "b", "x", "y", "lb", "rb", "back", "start", "ls", "rs")


class Pad:
    """One controller: the buttons that are down, and the two sticks."""

    def __init__(self, index: int):
        self.joystick = pygame.joystick.Joystick(index)
        self.id = self.joystick.get_instance_id()
        self.mapped = (known.Controller.from_joystick(self.joystick)
                       if known.is_controller(index) else None)

    def read(self) -> tuple[set[str], tuple, tuple, float, float]:
        """Buttons, left stick, right stick, left trigger, right trigger."""
        if self.mapped:
            axis = self.mapped.get_axis
            down = {name for name, number in BUTTONS.items()
                    if self.mapped.get_button(number)}
            values = [axis(number) / 32767 for number in (
                pygame.CONTROLLER_AXIS_LEFTX, pygame.CONTROLLER_AXIS_LEFTY,
                pygame.CONTROLLER_AXIS_RIGHTX, pygame.CONTROLLER_AXIS_RIGHTY,
                pygame.CONTROLLER_AXIS_TRIGGERLEFT,
                pygame.CONTROLLER_AXIS_TRIGGERRIGHT)]
            return (down, tuple(values[:2]), tuple(values[2:4]), values[4],
                    values[5])
        joy = self.joystick
        down = {name for number, name in enumerate(PLAIN)
                if number < joy.get_numbuttons() and joy.get_button(number)}
        if joy.get_numhats():
            across, up = joy.get_hat(0)
            down |= {name for name, on in (
                ("left", across < 0), ("right", across > 0),
                ("up", up > 0), ("down", up < 0)) if on}
        axes = [joy.get_axis(i) for i in range(min(4, joy.get_numaxes()))]
        axes += [0.0] * (4 - len(axes))
        return down, (axes[0], axes[1]), (axes[2], axes[3]), 0.0, 0.0

    def rumble(self, low: float, high: float, milliseconds: int) -> None:
        self.joystick.rumble(low, high, milliseconds)

    def about(self) -> str:
        """The numbers of its maker and model, but never its name, which
        people may have chosen themselves."""
        try:
            code = bytes.fromhex(self.joystick.get_guid())
            maker, model = (int.from_bytes(code[at:at + 2], "little")
                            for at in (4, 8))
            return f"maker {maker:04x}, model {model:04x}"
        except Exception:
            return "of an unknown kind"


def direction(stick: tuple[float, float], before: set[str], how: str
              ) -> set[str]:
    """Where a stick points. It is harder to push than to keep pushed."""
    x, y = stick
    ways = {"left": -x, "right": x, "up": -y, "down": y}
    pushed = {way for way, far in ways.items()
              if far > (LET_GO if way in before else PUSHED)}
    if len(pushed) < 2:
        return pushed
    if how in ("eight", "corners"):
        return pushed
    kept = before & pushed               # only one way: keep it if it can
    if len(kept) == 1 and ways[next(iter(kept))] > 0.75 * max(
            ways[way] for way in pushed):
        return kept
    return {max(pushed, key=lambda way: ways[way])}


class Hand:
    """One controller in use: what it holds down, and what was chosen."""

    def __init__(self, pad: Any) -> None:
        self.pad = pad
        self.down: set[str] = set()      # controls that are down now
        self.keys: dict[str, int] = {}   # and the key that each pressed
        self.left: set[str] = set()      # where the sticks point
        self.right: set[str] = set()
        self.next = 0.0                  # when a held direction repeats
        self.shift: set[str] = set()     # controls that act as Shift
        self.settle = 0.0                # until then, what is down is old
        self.old: set[str] = set()       # held since another window
        self.used = False                # did anybody press something?
        self.shakes = True               # not if it is broken or too slow


class Controllers:
    """All controllers, and the program that they play."""

    def __init__(self, folder: str = "", clock: Callable = time.perf_counter,
                 vibration: Vibration | None = None) -> None:
        self.folder, self.clock = folder, clock
        self.vibration = vibration or Vibration()
        self.vibration.shake = self.shake
        self.hands: dict[int, Hand] = {}
        self.app: Any = None
        self.modes: dict[str, Mode] = {}
        self.looked = 0.0
        self.started = clock()
        self.at_char = self.at_more = -1  # what the right stick is on
        self.armed = ""                  # "char" or "more", or neither
        self.light: tuple | None = None  # where Peg Jump's stick is
        self.state: Any = None           # to see when the game moves on
        self.tip, self.tip_until = "", 0.0
        self.busy_until, self.strength = 0.0, 0.0
        self.begun = 0.0
        self.focused = False
        self.again = False               # a held direction that repeats
        self.on = False                  # do we look for controllers?
        self.mark: Path | None = None    # there until the start went well
        self.notice = ""                 # to say when nothing else talks

    # ---- on and off ------------------------------------------------------
    def wanted(self) -> bool:
        """The setting of the program. On a phone there is none."""
        ask = getattr(self.app, "extras_on", None)
        return READY and (ask(CONTROLLERS) if ask else
                          PHONE)

    def follow_setting(self) -> list:
        """Start or stop as the player chose. The keys that go up."""
        if self.mark and self.on and self.clock() - self.begun > SAFE:
            self.unmark()
        if self.wanted() == self.on:
            return []
        return self.finish() if self.on else self.start()

    def start(self) -> list:
        """Look for controllers. If that froze or ended the program the last
        time, turn them off instead, or nobody could reach the setting."""
        self.on, self.begun = True, self.clock()
        if not PHONE:
            mark = DATA / f"controllers start in {self.folder or 'pack'}.txt"
            if mark.exists():
                self.mark = mark
                self.unmark()
                self.turn_off("Game controllers are off now, because the "
                              "program stopped the last time it looked for "
                              "them. You can turn them on in Settings.")
                return []
            try:
                mark.parent.mkdir(parents=True, exist_ok=True)
                mark.write_text("", "utf-8")
                self.mark = mark
            except OSError:
                pass
        try:
            with crashlog.slow("looking for controllers"):
                pygame.joystick.init()
                known.init()
        except Exception as error:
            crashlog.fact(f"Controllers: {type(error).__name__}")
            self.unmark()
            self.turn_off("Game controllers did not start, so they are off.")
        return []

    def turn_off(self, why: str) -> None:
        self.on = False
        self.app.set_option(CONTROLLERS, "off")
        self.notice = why

    def finish(self) -> list:
        """The player turned them off, or the program ends."""
        ups = [make_key(pygame.KEYUP, key) for hand in self.hands.values()
               for key in hand.keys.values()]
        self.hands.clear()
        self.on = False
        self.unmark()
        try:
            known.quit()
            pygame.joystick.quit()
        except Exception as error:
            crashlog.fact(f"Controllers: {type(error).__name__}")
        return ups

    def unmark(self) -> None:
        if self.mark:
            crashlog.forget(self.mark)
        self.mark = None

    # ---- the program -----------------------------------------------------
    def meet(self, app: Any) -> None:
        """The app whose loop asks for events. Its help gets a page."""
        self.app = app
        if not self.folder:
            return
        assets = next((
            sys.modules[kind.__module__].ASSETS for kind in type(app).__mro__
            if hasattr(sys.modules.get(kind.__module__), "ASSETS")), Path())
        try:
            page = assets / "help.html"
            self.modes = gamepad_keys.modes_for(self.folder, type(app), page)
            add_help(app, gamepad_keys.text_pages(self.folder, self.modes))
        except Exception as error:       # the game itself must still work
            print("No controller help:", error, file=sys.stderr)
        self.listen_to(app)
        if self.own:                     # its own shaking obeys the switch
            shake = app.pads.rumble
            app.pads.rumble = lambda: self.vibration.on and shake()

    def listen_to(self, app: Any) -> None:
        """Feel what the game plays, also when its sounds are off."""
        play = getattr(app, "play", None)
        if play:
            def play_and_shake(*args, **more):
                texts = [each for each in args[:2] if isinstance(each, str)]
                if self.hands and texts and app.page == "game":
                    self.shake(feel(texts[-1]))
                return play(*args, **more)
            app.play = play_and_shake
        beep = getattr(app, "beep", None)
        if self.folder == "led-football" and beep:
            def beep_and_shake(channel, distance, offset, level):
                if distance == 1 and offset == 0:
                    self.shake(TICK)     # a tackler right in front of you
                return beep(channel, distance, offset, level)
            app.beep = beep_and_shake

    @property
    def in_game(self) -> bool:
        return bool(getattr(self.app, "page", "") == "game"
                    and getattr(self.app, "game", None))

    @property
    def own(self) -> bool:
        """Lantern looks at the controllers itself."""
        return self.folder == "led-lantern"

    def mode(self) -> Mode | None:
        """The kind of game that is played now."""
        app = self.app
        now = getattr(app, "now", None)
        if hasattr(now, "game_key"):
            return self.modes.get(type(now).__name__)
        if "" in self.modes:
            return self.modes[""]
        original = getattr(app, "original", None)
        if original and getattr(original, "two", False):
            return self.modes.get("two")
        return self.modes.get("original" if original else "extended")

    def side_by_side(self, mode: Mode, number: int) -> dict[str, str]:
        """Other keys, if this controller plays the second player."""
        if len(self.hands) < 2 or not mode.second:
            return {}
        app, now = self.app, getattr(self.app, "now", None)
        name = type(now).__name__ if hasattr(now, "game_key") else ""
        if self.folder == "led-boxing":
            other = number == 1
        elif self.folder in gamepad_keys.SWAPS:
            other = not getattr(now, "alone", True) \
                and getattr(app.game, "team", 0) != min(number, 1)
        elif self.folder == "led-tennis":
            other = number == 1 and not getattr(now, "alone", True)
        else:
            other = False
        return gamepad_keys.second_spec(self.folder, name) if other else {}

    # ---- vibration -------------------------------------------------------
    def shake(self, how: tuple[float, float, int] | None) -> None:
        if not how or not self.vibration.on:
            return
        now = self.clock()
        if now < self.busy_until and sum(how[:2]) < self.strength:
            return                       # a stronger one still goes on
        self.busy_until = now + how[2] / 1000
        self.strength = sum(how[:2])
        for hand in self.hands.values():
            if not hand.shakes:
                continue
            begun = time.perf_counter()
            try:
                hand.pad.rumble(*how)
            except Exception as error:
                hand.shakes = False
                crashlog.fact(f"Vibration: {type(error).__name__}")
            took = time.perf_counter() - begun
            if took > SLOW:              # the game waited, so never again
                hand.shakes = False
                crashlog.fact(f"Slow: vibration took {took:.1f} seconds")

    # ---- controllers that come and go ------------------------------------
    def event(self, event: Any) -> list:
        """A controller was connected or taken away."""
        if event.type == pygame.JOYDEVICEADDED:
            if not self.on and self.app and self.wanted():
                self.start()             # it came before we looked
            if not self.on:
                return []
            try:
                with crashlog.slow("opening a controller"):
                    pad = Pad(event.device_index)
            except Exception as error:   # pygame has two kinds of errors
                crashlog.fact(f"A controller did not open: "
                              f"{type(error).__name__}")
                return []
            crashlog.fact(f"Controller: {pad.about()}")
            if pad.id not in self.hands:
                hand = self.hands[pad.id] = Hand(pad)
                hand.settle = self.clock() + SETTLE
                if self.clock() - self.started > 2:
                    self.tell("Controller connected.")
        elif event.type == pygame.JOYDEVICEREMOVED:
            return self.lose(event.instance_id)
        return []

    def lose(self, number: int) -> list:
        """A controller is gone. The keys that it held go up."""
        hand = self.hands.pop(number, None)
        if not hand:
            return []
        if hand.used:
            self.stop_game()
        else:                            # nobody played with it
            self.tell("Controller disconnected.")
        return [make_key(pygame.KEYUP, key) for key in hand.keys.values()]

    def tell(self, text: str) -> None:
        app = self.app
        if self.own or not app or getattr(app, "welcoming", False) \
                or getattr(app, "pending", None) or self.in_game:
            return
        app.say(text)

    def stop_game(self) -> None:
        """Nobody can play without the controller they play with."""
        app = self.app
        if self.own or not app or not self.in_game:
            self.tell("Controller disconnected.")
            return
        text = "Controller disconnected. The game is stopped."
        busy = getattr(app, "busy", None)
        if callable(busy):               # in Baseball it is a value
            busy = busy()
        if self.folder == "led-football":
            live = app.game.state == "live" and not app.paused
            if live:
                app.pause(True)
            app.say("Controller disconnected." + (
                " Paused. Press P to go on." if live else ""), reader=True)
        elif busy:
            app.open_game_menu(silent=True)
            app.say(f"{text} Game menu. {app.page_items()[0]}")
        else:                            # it waits for the player anyway
            app.speak("Controller disconnected.", reader=True)

    # ---- from buttons to keys --------------------------------------------
    def poll(self) -> list:
        """The key events since the last look."""
        now = self.clock()
        if self.app is None:
            return []
        changed = self.follow_setting()
        if changed:
            return changed
        ask = getattr(self.app, "extras_on", None)
        if ask:                          # the game's own choice
            self.vibration.follow(ask(SWITCH))
        if self.notice and not getattr(self.app, "welcoming", False) \
                and not getattr(self.app, "pending", None):
            notice, self.notice = self.notice, ""
            self.app.say(notice)
        if not self.hands or now - self.looked < POLL:
            return []
        self.looked = now
        focused = pygame.key.get_focused()
        if focused and not self.focused:
            # The button that closed the other window is no press here.
            for hand in self.hands.values():
                hand.settle = now + SETTLE
        self.focused = focused
        if self.tip and now > self.tip_until:
            self.clear_tip()
        self.notice_state()
        events: list = []
        for number, (name, hand) in enumerate(list(self.hands.items())):
            try:
                read = hand.pad.read()
            except Exception as error:   # as if it had been taken away
                crashlog.fact(f"A controller broke: {type(error).__name__}")
                events += self.lose(name)
                continue
            events += self.look(number, hand, now, read)
        return events

    def notice_state(self) -> None:
        """When the game moves on, no character is chosen any more."""
        state = (self.in_game and getattr(self.app.game, "state", ""),
                 id(getattr(self.app, "game", None)))
        if state != self.state:
            if self.state and state[1] != self.state[1]:
                self.at_char = self.at_more = -1
                self.light = None
            self.state, self.armed = state, ""

    def look(self, number: int, hand: Hand, now: float, read: tuple
             ) -> list:
        buttons, left, right, lt, rt = read
        in_game = self.in_game
        mode = self.mode() if in_game else None
        how = mode.stick if mode else "four"
        hand.left = direction(left, hand.left, how)
        hand.right = direction(right, hand.right, "four")
        down = set(buttons)
        for name, value in (("lt", lt), ("rt", rt)):
            if value > (LET_GO if name in hand.down else PUSHED):
                down.add(name)
        corner = CORNERS.get(tuple(sorted(
            hand.left, key=("left", "right", "up", "down").index)))
        if how == "corners" and corner:
            down.add(f"corner {corner}")
        elif not (how == "corners" and any(
                each.startswith("corner") for each in hand.down)
                and hand.left):
            # A stick on its way back from a corner is no arrow.
            down |= hand.left
        down |= {f"right {way}" for way in hand.right}
        if now < hand.settle:
            hand.old |= down - hand.down
        hand.old &= down
        down -= hand.old
        self.again = False
        events = []
        for name in sorted(hand.down - down):
            key = hand.keys.pop(name, None)
            hand.shift.discard(name)
            if key is not None and key not in hand.keys.values():
                events.append(make_key(pygame.KEYUP, key))
        new = down - hand.down
        hand.used = hand.used or bool(new)
        if not down & {*WAYS, *(f"right {way}" for way in WAYS)}:
            hand.next = 0.0
        elif new:
            hand.next = now + FIRST_REPEAT
        elif hand.next and now >= hand.next:
            self.again = True
            again = {name for name in down if self.repeats(name, mode)}
            hand.next = now + REPEAT
            new = again
        # Shift first, and directions before buttons.
        order = {"lb": 0, **dict.fromkeys(WAYS, 1)}
        for name in sorted(new, key=lambda each: (order.get(each, 2), each)):
            hand.down |= {name}
            events += self.press(name, number, hand, mode)
        hand.down = down
        return events

    def repeats(self, name: str, mode: Mode | None) -> bool:
        """Does a held direction go on through a list?"""
        if mode is None:
            return not self.in_game and name in ("up", "down")
        if name.startswith("right "):
            return True
        return self.chooses(name, mode)

    def chooses(self, name: str, mode: Mode) -> bool:
        """Does this direction choose a character to type?"""
        typing = mode.typing
        if name not in WAYS or not typing or typing == "pick":
            return False
        if callable(typing) and not typing(self.moment()):
            return False
        return name in ("left", "right") or mode.grid

    def moment(self, hand: Hand | None = None, number: int = 0) -> Moment:
        return Moment(self.app, hand.down if hand else set(), number)

    def press(self, name: str, number: int, hand: Hand, mode: Mode | None
              ) -> list:
        """A control goes down. The key that it is."""
        shift = pygame.KMOD_LSHIFT if hand.shift else 0
        if not self.in_game:
            if self.own and not self.again \
                    and name in ("up", "down", "a", "b", "start"):
                return []                # Lantern does these itself
            return self.press_in_menu(name, hand)
        if self.own and not name.startswith("right ") \
                and name not in ("ls", "rs"):
            return []
        if name == "start":
            return self.tap("f") if self.folder == "led-football" \
                else self.tap("escape", pygame.KMOD_LSHIFT)
        if name == "back":
            self.clear_tip()
            return self.tap("f1")
        if mode is None:
            return []
        if name == "ls":
            return self.tap(mode.repeat)
        if name == "rs":
            return self.press_chosen()
        if name.startswith("right "):
            return self.choose(name.split()[1], mode)
        if self.chooses(name, mode):
            self.choose_char(name, mode)
            return []
        other = self.side_by_side(mode, number)
        if other:
            key = other.get(name, "")
            if name == "a" and self.folder == "led-boxing" \
                    and self.app.game.state in ("ready", "over"):
                key = "space"
        elif name in WAYS:
            key = name
        elif name.startswith("corner "):
            key = name.removeprefix("corner ")
        else:
            key = mode.binds.get(name, ("", ""))[0]
            if callable(key):
                key = key(self.moment(hand, number))
            if name == "a" and mode.typing and mode.typing != "pick" \
                    and self.armed == "char":
                typed = self.press_chosen()
                if typed:
                    return typed
            if self.folder == "led-boxing" and mode is self.modes.get("two") \
                    and name == "a" \
                    and self.app.game.state in ("ready", "over"):
                key = "space"
        if key == "shift":
            hand.shift.add(name)
            return []
        if not key:
            return []
        if key in ("enter", "delete"):
            self.armed = ""
        if key == "escape":              # only takes back a stroke
            return self.tap(key, pygame.KMOD_LSHIFT)
        code = key_code(key)
        held = code in hand.keys.values()
        hand.keys[name] = code
        # The stick and the pad may hold the same arrow. It goes down once.
        return [] if held else [make_key(pygame.KEYDOWN, code, shift)]

    def tap(self, key: str, mod: int = 0) -> list:
        """Down and up at once, for keys that nobody holds."""
        code = key_code(key)
        return [make_key(pygame.KEYDOWN, code, mod),
                make_key(pygame.KEYUP, code, mod)]

    def press_in_menu(self, name: str, hand: Hand) -> list:
        """The menus of the games and the menu of all games."""
        if name == "b" or (name == "start" and getattr(
                self.app, "page", "") == "Game menu"):
            return self.tap("escape", pygame.KMOD_LSHIFT)
        if name.startswith("right "):
            name = name.split()[1]
            if name in ("left", "right"):
                return []
        if self.folder == "led-football" and name in ("lb", "rb"):
            items = self.app.page_items()    # it has no Home and End
            self.app.choice = 0 if name == "lb" else len(items) - 1
            self.app.say(items[self.app.choice])
            return []
        if name in ("lb", "rb") and getattr(self.app, "PAD_TABS", False):
            return self.tap("tab", pygame.KMOD_LSHIFT if name == "lb" else 0)
        key = {"a": "enter", "start": "enter", "x": "backspace",
               "lb": "home", "rb": "end", "back": "f1", "up": "up",
               "down": "down", "left": "left", "right": "right",
               "ls": "backspace"}.get(name)
        if key == "backspace" and self.folder == "led-football":
            key = "r"
        elif key == "backspace" and self.folder == "led-baseball":
            key = "grave"
        return self.tap(key) if key else []

    # ---- the right stick -------------------------------------------------
    def chars(self, mode: Mode) -> list[str]:
        if self.folder == "led-word-arcade":
            moment = self.moment()
            if not gamepad_keys.word_typing(moment):
                return []
            return gamepad_keys.spread(
                "0 to 9" if gamepad_keys.word_digits(moment) else "A to Z")
        if mode.grid:
            return [*mode.chars, "10"]
        return mode.chars

    def choose(self, way: str, mode: Mode) -> list:
        if mode.typing == "pick":
            return self.pick_light(way)
        if way in ("left", "right"):
            self.choose_char(way, mode)
        elif not mode.more:
            self.show("Nothing more to choose here.")
        else:
            step = 1 if way == "down" else -1
            self.at_more = ((self.at_more + step) % len(mode.more)
                            if self.at_more >= 0 or step > 0
                            else len(mode.more) - 1)
            self.armed = "more"
            self.show(mode.more[self.at_more][1])
        return []

    def choose_char(self, way: str, mode: Mode) -> None:
        chars = self.chars(mode)
        if not chars:
            self.show("There is nothing to type now.")
            return
        at = self.at_char if self.at_char < len(chars) else -1
        if mode.grid and way in ("up", "down"):
            at = grid_step(at, way)
        elif at < 0:
            at = 0 if way == "right" else len(chars) - 1
        else:
            at = (at + (1 if way == "right" else -1)) % len(chars)
        self.at_char, self.armed = at, "char"
        self.show(chars[at])

    def press_chosen(self) -> list:
        mode = self.mode()
        if not mode:
            return []
        self.clear_tip()
        if self.armed == "more" and 0 <= self.at_more < len(mode.more):
            key = mode.more[self.at_more][0]
            return self.tap(key, pygame.KMOD_LSHIFT if key == "escape" else 0)
        chars = self.chars(mode)
        if self.armed == "char" and 0 <= self.at_char < len(chars):
            char = chars[self.at_char]
            return self.tap("t" if char == "10" else char)
        self.show("First choose something with the right stick.")
        return []

    def pick_light(self, way: str) -> list:
        """Peg Jump: go to another light with its letter and number.

        The game forgets a light that is a hole, so the place is kept here.
        """
        game = self.app.game
        board = game.board
        if getattr(game, "chosen", None):
            self.light = game.chosen
        if self.light is None:           # start in the middle
            self.light = board.wide // 2, board.high // 2
        else:
            column, row = self.light
            across, up = {"left": (-1, 0), "right": (1, 0), "up": (0, -1),
                          "down": (0, 1)}[way]
            self.light = (max(0, min(board.wide - 1, column + across)),
                          max(0, min(board.high - 1, row + up)))
        letter = self.tap(chr(ord("a") + self.light[0]))
        number = self.tap(str(self.light[1] + 1))
        half = game.column is None and game.row is not None
        return number + letter if half else letter + number

    def show(self, text: str) -> None:
        """Say what the stick is on, and show it. The game goes on."""
        app = self.app
        self.tip = text
        self.tip_until = self.clock() + TIP
        app.tip = text
        app.speak(text, reader=True)

    def clear_tip(self) -> None:
        if self.tip and getattr(self.app, "tip", "") == self.tip:
            self.app.tip = ""
        self.tip = ""


def grid_step(at: int, way: str) -> int:
    """Up and down between the eleven buttons of Merlin."""
    if at < 0:
        return 0 if way == "down" else 10
    if way == "down":
        return 2 if at == 0 else 10 if at >= 7 else at + 3
    return 8 if at == 10 else 0 if at <= 3 else at - 3


def make_key(kind: int, key: int, mod: int = 0) -> Any:
    return pygame.event.Event(kind, key=key, mod=mod, unicode="",
                              scancode=0, controller=True)


# ---- the page in the Help menu -------------------------------------------
def add_help(app: Any, lines: list[str]) -> None:
    """Every kind of app keeps its pages in another way."""
    pages, texts = getattr(app, "pages", None), getattr(app, "TEXTS", None)
    if isinstance(pages, dict) and isinstance(texts, dict):
        app.TEXTS = {**texts, PAGE: lines}
        pages["Help"] = put_in(pages["Help"])
        return
    main = sys.modules[type(app).__module__]
    main.PAGES["Help"] = put_in(main.PAGES["Help"])
    main.READING = (*main.READING, PAGE)
    if hasattr(main, "TEXTS"):           # Baseball
        main.TEXTS[PAGE] = lines
        return
    main.PARENTS[PAGE] = "Help"          # Football
    items = app.page_items
    app.page_items = lambda: lines if app.page == PAGE else items()


def put_in(help_lines: list[str]) -> list[str]:
    """After the pages about how to play."""
    lines = [line for line in help_lines if line != PAGE]
    place = next((i for i, line in enumerate(lines)
                  if line in ("Full help page", "About")), len(lines))
    return [*lines[:place], PAGE, *lines[place:]]


# ---- in the loop of the program ------------------------------------------
def install(folder: str = "", vibration: Vibration | None = None) -> None:
    """From now on pygame.event.get also has the keys of controllers.

    A game does this itself. In the pack it was already done for it.
    """
    if not READY or install.done:
        return
    install.done = True
    controllers = None
    get, get_mods = pygame.event.get, pygame.key.get_mods

    def get_events(*args, **more):
        nonlocal controllers
        found = get(*args, **more)
        if args or more:                 # it asks for something special
            return found
        if controllers is None:
            controllers = install.controllers = Controllers(
                folder, vibration=vibration)
        if controllers.app is None:
            app = sys._getframe(1).f_locals.get("self")
            if app is None:              # from another wrapper
                app = sys._getframe(2).f_locals.get("self")
            if hasattr(app, "key"):
                controllers.meet(app)
        out = []
        for event in found:
            out += [event, *controllers.event(event)]
        return out + controllers.poll()

    def get_mods_too():
        held = install.controllers and any(
            hand.shift for hand in install.controllers.hands.values())
        return get_mods() | (pygame.KMOD_LSHIFT if held else 0)
    pygame.event.get, pygame.key.get_mods = get_events, get_mods_too


install.controllers, install.done = None, False


def stop(well: bool = True) -> None:
    """The program ends. If an error ended it just after we began to look
    for controllers, the mark stays, and they are off the next time."""
    if install.controllers and install.controllers.on:
        if not well:
            install.controllers.mark = None
        install.controllers.finish()
