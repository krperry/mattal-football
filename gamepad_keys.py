"""What each button of a game controller does in every game.

A controller presses the keys that a game already has, so no game has to know
about it. What a key does is never written here twice: the words come from
the game's own tables of keys. The newer games have them in Play.KEYS, and the
older ones in the tables of their help page.

SPECS has a line for each kind of game, such as "a=space b=p". Where a button
depends on the moment, it names a function from MOMENTS, such as "a=@ahead".
"""
import html
import re
import textwrap
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

HEADING = "Game controller"              # its part of a help page
PAGE = "Controller buttons"              # its page in the Help menus
BUTTONS = ("a", "b", "x", "y", "lb", "rb", "lt", "rt")
NAMES = {"a": "A", "b": "B", "x": "X", "y": "Y", "lb": "Left bumper",
         "rb": "Right bumper", "lt": "Left trigger", "rt": "Right trigger"}
WAYS = ("up", "down", "left", "right")
CORNERS = {("left", "up"): "home", ("right", "up"): "page up",
           ("left", "down"): "end", ("right", "down"): "page down"}
# Buttons that do the same in every game, or things that arrows do.
COMMON = {"f1", "backspace", "grave", "escape", *WAYS}


@dataclass
class Mode:
    """One kind of game and its keys."""
    title: str
    binds: dict[str, tuple[Any, str]] = field(default_factory=dict)
    arrows: list[tuple[str, str]] = field(default_factory=list)
    more: list[tuple[str, str]] = field(default_factory=list)  # right stick
    chars: list[str] = field(default_factory=list)
    chars_words: str = ""
    stick: str = "four"                  # or "eight", or "corners"
    typing: Any = False                  # does the pad choose characters?
    grid: bool = False                   # the buttons of Merlin
    repeat: str = "backspace"            # says the last message again
    second: str = ""                     # words about a second controller


# ---- reading the games' tables of keys -----------------------------------
WORD = re.compile(
    r"Page Up|Page Down|Space(?: bar)?|Enter|Delete|Backspace|Grave|Escape|Home|End"
    r"|Tab|Minus|Slash|Period|Comma|Equals|Control\+\w|Shift\b|F\d+"
    r"|Arrows?(?: keys)?|arrows?\b|Up|Down|Left|Right|Number keys|Letters"
    r"|\d+ to \d+|\b[A-Z] to [A-Z]\b|\b[A-Z]\b|\b\d\b")
# A row about one thing whose keys do different things: words for each key.
SPLIT = {
    "led-tennis": {"z": "Hit to the left", "c": "Hit to the right"},
    "led-tank-battle": {"z": "Turn left on the spot",
                        "x": "Turn right on the spot"},
    "led-fencing": {"q": "One zone down", "w": "One zone up"},
    "led-karate": {"q": "Low", "e": "High"},
    "led-bowling": {"a": "To the left", "d": "To the right"},
    "led-football-advanced": {"g": "Throw to the top receiver",
                              "b": "Throw to the bottom receiver"},
    "led-codebreaker": {"home": "The first guess", "end": "The last guess"},
    "led-memory-match": {"home": "The start of the row",
                         "end": "The end of the row"},
    "led-checkers": {"page up": "Back through the game",
                     "page down": "Forward through the game"},
    "led-chess": {"page up": "Back through the game",
                  "page down": "Forward through the game"},
    "led-reversi": {"page down": "The next move", "page up": "The last move"},
    "led-word-arcade": {"y": "Accept the word", "n": "Do not accept it"},
    "led-go-fish": {"1": "Ada", "2": "Bruno", "3": "Clara"},
    "led-war": {"1": "The first card is higher",
                "2": "The second card is higher"},
    "led-poker": {"enter": "Go on after the last hand"},
    "led-gravity": {"a": "Track 1, far left", "s": "Track 2", "d": "Track 3",
                    "f": "Track 4, far right"},
}

# Where the words of the table do not fit a button.
BETTER = {
    "led-bridge": {"enter": "Make this call, play this card, or go on"},
    "led-codebreaker": {"enter": "Hand in the guess, start, or go on"}}
ONLY_KEYBOARD = (" The number pad works too.", ", or A and D alone")


def spread(text: str) -> list[str]:
    """The characters of "0 to 9" or "A to F"."""
    first, last = text.split(" to ")
    return [chr(i) for i in range(ord(first), ord(last) + 1)]


def read_label(label: str) -> tuple[list[str], list[str]]:
    """The keys and the characters to type that a row of a table names."""
    if label.startswith("A letter and"):
        return [], [*spread("A to J"), *spread("1 to 9"), "0"]
    if " after a hand" in label or " alone" in label \
            or ", in the menus" in label or "while you hold" in label \
            or label.startswith(("Shift with", "Hold ")):
        return [], []
    label = label.split(" after ")[0]
    keys, chars = [], []
    found = WORD.findall(label)
    ranges = any(" to " in each and len(each) > 1 for each in found)
    singles = [each for each in found if len(each) == 1]
    for each in found:
        if " to " in each:
            chars += spread(each)
        elif each == "Letters":
            chars += spread("A to Z")
        elif each == "Number keys":
            chars += spread("1 to 9")
        elif len(each) == 1:
            typed = each.isdigit() or len(singles) >= 4 or (
                ranges and not label.startswith(each + ","))
            (chars if typed else keys).append(
                each if typed else each.lower())
        elif each.startswith(("Control", "Shift")):
            continue
        elif each.lower().startswith("arrow"):
            if not re.search(r"\b(Up|Down|Left|Right) (or|and|Arrow)", label):
                keys += WAYS
        else:
            keys.append(each.lower().replace(" bar", ""))
    return list(dict.fromkeys(keys)), list(dict.fromkeys(chars))


def lower(text: str) -> str:
    return text[:1].lower() + text[1:].rstrip(".")


def tables(page: Path) -> dict[str, list[tuple[str, str]]]:
    """The tables of keys in the help page of an older game, by the type
    of game: "original", "extended", or "" for both."""
    def plain(text: str) -> str:
        return " ".join(html.unescape(re.sub(r"<[^>]+>", "", text)).split())
    text = page.read_text(encoding="utf-8")
    found: dict[str, list[tuple[str, str]]] = {}
    for table in re.finditer(r"<table.*?</table>", text, re.S):
        rows = [[plain(cell) for cell in re.findall(
            r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)]
            for row in re.findall(r"<tr>(.*?)</tr>", table[0], re.S)]
        head = plain(re.findall(r"<h[23][^>]*>(.*?)</h[23]>",
                                text[:table.start()], re.S)[-1])
        if rows[0][0] != "Key" or head == HEADING:
            continue
        kind = "extended" if "extended" in head else "original"
        for row in rows[1:]:
            words = row[1]
            if rows[0][1] == "On your feet":     # Wrestling has two columns
                words = (f"On your feet: {lower(row[1])}. "
                         f"In a contest or a hold: {lower(row[2])}")
            found.setdefault(kind, []).append((row[0], words))
    if len(found) == 1:
        found = {"": next(iter(found.values()))}
    return found


# ---- buttons that depend on the moment -----------------------------------
@dataclass
class Moment:
    """What a function below can look at."""
    app: Any
    held: set[str]                       # buttons that are down now
    pad: int = 0                         # the first or second controller

    @property
    def game(self) -> Any:
        return self.app.game

    @property
    def state(self) -> str:
        return getattr(self.app.game, "state", "")


def one_of(*states: str, then: str, other: str) -> Callable[[Moment], str]:
    return lambda m: then if m.state in states else other


def die(number: int) -> Callable[[Moment], str]:
    """The key of the first or second die that is still to play."""
    def key(m: Moment) -> str:
        left = sorted(set(getattr(m.game, "left", ()) or ()), reverse=True)
        if not left:
            return ""
        return str(left[min(number, len(left) - 1)])
    return key


def bully(m: Moment) -> str:
    """At a face-off for two each controller has a key of its own."""
    if m.state == "face" and not m.game.solo:
        return "p" if m.pad else "q"
    return "space"


def ahead(m: Moment) -> str:
    if m.state in ("dead", "over"):
        return "s" if m.state == "dead" else "enter"
    return "right" if m.game.team == 0 else "left"


MOMENTS: dict[str, tuple[Callable[[Moment], str], str]] = {
    "ahead": (ahead, "Run one yard ahead. After a play: the next play. After "
              "the game: go on"),
    "bat": (one_of("half", "over", then="enter", other="space"),
            "Swing. After three outs: go on"),
    "bully": (bully, "Start, and go for the puck at a face-off. Hold it to "
              "shoot, and let go. Tap it to push the puck ahead"),
    "take_back": (one_of("offer", then="p", other="c"),
                  "Take your moves of this turn back. After a double: pass"),
    "die1": (die(0), "Move a man from the cursor by the higher die"),
    "die2": (die(1), "Move a man from the cursor by the lower die"),
    "run": (one_of("huddle", "set", then="1", other="tab"),
            "Before the snap: choose a run. After it: the other receiver"),
    "short": (one_of("huddle", "set", then="2", other="d"),
              "Before the snap: choose a short pass. After it: where the "
              "defenders are"),
    "long": (one_of("huddle", "set", then="3", other="p"),
             "Before the snap: choose a long pass. After it: pass"),
    "again": (one_of("over", then="r", other="v"),
              "Your speed. After the finish: the same course again"),
    "fire": (one_of("play", then="space", other="enter"),
             "Start a wave, send up a pulse, and go on after a game"),
    "middle": (one_of("over", then="enter", other="down"),
               "The middle button. After a game: go on"),
    "dock": (one_of("play", then="space", other="enter"),
             "Start, dock the pod, and go on after a game"),
    "cancel": (lambda m: "escape" if "a" in m.held else "",
               "While you hold A: no swing"),
    "yes": (one_of("vote", then="y", other="enter"),
            "Type the letter that you chose. If you chose none: go on. "
            "In a vote: accept the word"),
    "no": (one_of("vote", then="n", other="backspace"),
           "Take the last letter away. In a vote: do not accept the word"),
}


def word_typing(m: Moment) -> bool:
    original = getattr(m.app, "original", None)
    return (m.state in m.game.typing if original else m.state == "play")


def word_digits(m: Moment) -> bool:
    if getattr(m.app, "original", None):
        return bool(m.game.digits)
    return m.game.turn.kind == "Echo memory" and bool(m.game.rules.digits)


# ---- the buttons ---------------------------------------------------------
PUNCH = "a=space b=x x=z y=c"
SPECS: dict[str, dict[str, str]] = {
    # The older games: by the type of game.
    "led-auto-race": {
        "original": "a=space x=g y=d lb=w rb=s lt=down rt=up",
        "extended": "a=space b=v x=g y=t lb=w rb=s lt=down rt=up"},
    "led-baseball": {"": "a=@bat b=t x=r y=g lb=c rb=s lt=b rt=r repeat=grave"},
    "led-basketball": {
        "original": "a=space b=b x=w y=d lb=t rb=s lt=c rt=g",
        "extended": "a=space b=r x=w y=d lb=t rb=s lt=c rt=b"},
    "led-bowling": {
        "original": "a=space b=w x=p y=f lb=a rb=d lt=g rt=s",
        "extended": "a=space b=down x=p y=f lb=a rb=d lt=g rt=s"},
    "led-boxing": {
        "original": "a=space b=x x=d y=g lb=t rb=s lt=x rt=g",
        "extended": PUNCH + " lb=v rb=d lt=e rt=s",
        "two": "a=period b=comma x=2 y=3 lb=4 rb=1"},
    "led-codebreaker": {
        "original": "a=enter b=backspace x=s y=a lb=p rt=enter typing",
        "extended": "a=enter b=backspace x=space y=a lb=s rb=h lt=c rt=enter "
                    "typing"},
    "led-fencing": {"": PUNCH + " lb=q rb=w lt=d rt=s"},
    "led-football": {"": "a=@ahead b=c x=k y=f2 lb=shift rb=s rt=@ahead "
                         "repeat=r"},
    "led-golf": {
        "original": "a=space b=@cancel x=d y=b lb=l rb=h lt=g rt=s",
        "extended": "a=space b=@cancel x=d y=b lb=shift rb=h lt=l rt=w"},
    "led-gravity": {
        "original": "a=@middle x=left b=right y=w lb=t rb=s",
        "extended": "a=@dock b=g x=w y=g lt=a lb=s rb=d rt=f"},
    "led-hockey": {
        "original": "a=space b=b x=w y=d lb=t rb=s lt=c rt=g",
        "extended": "a=@bully b=f x=x y=b lb=d rb=g lt=w rt=s"},
    "led-karate": {"": PUNCH + " lb=q rb=e lt=v rt=d"},
    "led-lantern": {"": "own"},          # it has a pad.py of its own
    "led-ski-slalom": {
        "original": "a=space x=d y=g lb=w rb=s lt=up rt=down",
        "extended": "a=space b=@again x=g y=p lb=w rb=s lt=down rt=up"},
    "led-soccer": {
        "original": "a=space b=b x=w y=d lb=t rb=s lt=c rt=g",
        "extended": "a=space b=f x=x y=g lb=d rb=w lt=t rt=s"},
    "led-space-defense": {
        "original": "a=space b=g x=w y=d rb=s",
        "extended": "a=@fire b=up x=d y=e lb=e rb=s"},
    "led-street-fighting": {"": PUNCH + " lb=g rb=d lt=w rt=s"},
    "led-sub-chase": {
        "original": "a=space b=g x=w y=b lb=t rb=s",
        "extended": "a=space b=f x=t y=g lb=w rb=s lt=e rt=a"},
    "led-tank-battle": {
        "original": "a=space b=g x=w y=e lb=f rb=s",
        "extended": "a=space b=w x=d y=f lb=z rb=x lt=e rt=s"},
    "led-word-arcade": {
        "original": "a=@yes b=@no x=space y=f3 lb=a rb=l lt=f2 rt=enter "
                    "repeat=f4 typing=word",
        "extended": "a=@yes b=@no x=space y=f3 lb=f2 rb=f5 lt=f6 rt=enter "
                    "repeat=f4 typing=word"},
    "led-wrestling": {"": PUNCH + " lb=d rb=s lt=e rt=g"},
    "led-card-table": {"": "menu"},
    # The newer games: by the class of the Play.
    "led-backgammon": {
        "*": "a=space b=@take_back x=g y=w lb=@die1 rb=@die2 lt=x rt=b",
        "PlayCan": "a=y b=n x=g y=w rt=b"},
    "led-basketball-advanced": {
        "PlayOriginal": "a=space b=t x=w y=d lb=b rb=c lt=s corners",
        "*": "a=space b=t x=tab y=d lb=b rb=l lt=c rt=v eight"},
    "led-blackjack": {
        "PlayJackpot": "a=enter b=s x=h y=x lb=p rb=d lt=c rt=enter typing",
        "PlayCounting": "a=enter x=c rt=enter typing",
        "*": "a=enter b=s x=h y=d lb=p rb=u lt=c rt=v"},
    "led-brick-bounce": {"*": "a=space x=w y=b rb=s", "PlayGuess":
                         "a=space x=w"},
    "led-bridge": {
        "PlayChallenger": "a=enter b=p x=w y=m lb=i rb=b lt=x rt=t",
        "*": "a=enter b=p x=h y=d lb=t rb=a lt=x rt=c"},
    "led-checkers": {
        "PlayOriginal": "a=space b=delete x=p y=o lb=w rb=l lt=c rt=enter",
        "PlayGrid": "a=space b=u x=p y=o lb=w rb=l lt=m rt=v",
        "*": "a=space b=u x=p y=o lb=w rb=l lt=c rt=v"},
    "led-chess": {
        "PlayOriginal": "a=space b=delete x=p y=o lb=w rb=l lt=k rt=enter",
        "PlayColors": "a=l b=d y=w",
        "*": "a=space b=u x=p y=o lb=w rb=l lt=k rt=v"},
    "led-crazy-eights": {
        "PlayFits": "a=y b=n x=c",
        "*": "a=enter b=p x=h y=d lb=t rb=l rt=s"},
    "led-cribbage": {
        "PlayChallenger": "a=enter b=g x=w y=o lb=i rb=l rt=t",
        "PlayQuiz": "a=enter b=delete x=c rt=enter typing",
        "PlayPegs": "a=enter x=c y=h",
        "*": "a=enter b=g x=space y=c lb=h rb=t lt=l rt=s"},
    "led-darts": {
        "PlayLights": "a=space x=w y=p lb=l rb=c",
        "*": "a=space b=delete x=b y=h lb=w rb=p lt=l rt=m"},
    "led-football-advanced": {
        "PlayOriginal": "a=space b=t x=k y=d lb=c rb=s",
        "*": "a=space b=@long x=@run y=@short lb=g rb=b lt=f rt=k eight"},
    "led-gin-rummy": {
        "PlayJackpot": "a=enter b=delete x=s y=h lb=d rb=m lt=k rt=enter "
                       "typing",
        "PlayRummy": "a=enter b=t x=space y=h lb=d rb=u lt=m rt=o",
        "PlayMelds": "a=enter b=delete x=c rt=enter typing",
        "*": "a=enter b=p x=h y=v lb=d rb=u lt=k rt=t"},
    "led-go-fish": {
        "PlayGoDraw": "a=space b=x x=h y=d lb=n rb=s",
        "PlayMemory": "x=1 a=2 b=3 y=q",
        "*": "a=enter x=h y=n lb=t rb=l rt=s"},
    "led-hearts": {"*": "a=enter b=p x=space y=h lb=t rb=y lt=l rt=s"},
    "led-maze": {
        "PlayHidden": "a=space x=w y=t",
        "*": "a=space b=m x=w y=v lb=t rb=h"},
    "led-memory-match": {"*": "a=enter b=b x=w y=o lb=t rb=s"},
    "led-merlin": {
        "PlayLine": "a=space x=l y=g rb=s",
        "PlayLights": "a=space b=x x=l y=g rb=s",
        "PlayPaths": "a=space b=p x=l y=g rb=s",
        "PlaySums": "a=space b=t x=l y=g rb=s",
        "PlayRecall": "a=enter rb=s rt=enter typing",
        "PlayTarget": "a=k b=x y=e rb=s",
        "PlayTones": "a=p b=delete x=x rb=s rt=p typing",
        "PlayMindbender": "a=c b=h x=l y=g lb=n rb=m lt=s rt=c typing grid",
        "*": "a=c b=h x=l y=s lb=n rb=m rt=c typing grid"},
    "led-peg-jump": {
        "PlayPegs": "a=m x=l y=o lb=t corners pick",
        "*": "a=m b=u x=l y=o lb=t rb=k lt=s rt=x corners pick"},
    "led-pinball": {"*": "a=space b=s x=f y=w lb=left rb=right lt=left "
                         "rt=right"},
    "led-poker": {
        "PlayDealer": "a=enter b=a x=c y=v lb=d rb=b lt=u rt=enter typing",
        "PlayDraw": "a=enter b=f x=space y=d lb=c rb=b lt=h rt=v",
        "PlayQuiz": "a=enter x=c typing",
        "*": "a=enter b=f x=h y=l lb=c rb=b lt=t rt=v"},
    "led-reversi": {
        "PlayOriginal": "a=space b=delete x=p y=o lb=w rb=l lt=t rt=m",
        "*": "a=space b=u x=p y=o lb=w rb=l lt=t rt=v"},
    "led-soccer-advanced": {
        "PlayOriginal": "a=space b=t x=v y=d lb=b rb=w lt=s rt=tab corners",
        "*": "a=space b=t x=tab y=d lb=b rb=l lt=g rt=v eight"},
    "led-solitaire": {"*": "a=space b=delete x=d y=u lb=f rb=e lt=g rt=h"},
    "led-spades": {"*": "a=enter b=b x=h y=t lb=y rb=l rt=s"},
    "led-tennis": {
        "PlayOriginal": "a=down x=left b=right y=w lb=g rb=s",
        "*": "a=space b=c x=z y=v lb=w rb=s lt=down rt=x"},
    "led-war": {
        "PlayWits": "a=enter b=o x=h y=p rb=s",
        "PlayEar": "x=1 b=2 y=q",
        "*": "a=enter x=t y=j lb=a rb=s"},
}
# A second controller, where two people play at the same time. The value is
# its buttons, and the arrows as other keys.
SECOND = {
    "led-boxing": "a=f b=g x=2 y=3 lb=4 rb=1 up=w down=s left=a right=d",
    "led-tennis": {
        "PlayOriginal": "a=x x=a b=d y=w lb=g rb=s down=x up=x left=a right=d",
        "*": "a=f b=r y=w rb=s left=a right=d"},
    # These have one side that attacks and one that defends.
    "led-basketball-advanced": "a=f x=q up=w down=s left=a right=d",
    "led-soccer-advanced": "a=f x=q up=w down=s left=a right=d",
    "led-football-advanced": "up=w down=s left=a right=d"}
SWAPS = ("led-basketball-advanced", "led-soccer-advanced",
         "led-football-advanced")


# ---- putting it together -------------------------------------------------
def first_big(text: str) -> str:
    text = text.strip().rstrip(".")
    return text[:1].upper() + text[1:]


def key_words(folder: str, label: str, keys: list[str], words: str
              ) -> dict[str, str]:
    """What each key of a row does."""
    if set(keys) & {"enter", "space"} or len(keys) == 1 \
            or (" or " in label and " and " not in label):
        return dict.fromkeys(keys, words)
    own = SPLIT.get(folder, {})
    parts = [first_big(part) for part in re.split(r", and |, | and ", words)]
    if len(parts) == len(keys) and not all(key in own for key in keys):
        return {key: own.get(key, part) for key, part in zip(keys, parts)}
    return {key: own.get(key, words) for key in keys}


def make_mode(folder: str, title: str, spec: str,
              rows: list[tuple[str, str]]) -> Mode:
    mode = Mode(title)
    known: dict[str, str] = {}
    same: list[set[str]] = []            # keys that do the same
    arrows = []
    for label, words in rows:
        keys, chars = read_label(label)
        if ", in the menus" in label:
            continue
        if "two players" in words or "far side" in words.lower():
            continue                     # for a second controller
        for part in ONLY_KEYBOARD:
            words = words.replace(part, "")
        words = re.sub(r"\b(Up|Down|Left|Right) Arrow\b", r"\1", words)
        ways = [key for key in keys if key in WAYS]
        if ways and not known.keys() >= set(ways) or \
                label == "Arrow keys, Enter":
            arrows.append((label, words))
        elif "Arrow" in label and not label.startswith("Shift with"):
            arrows.append((label, words))
        for key, does in key_words(folder, label, keys, words).items():
            known.setdefault(key, first_big(does))
        if len(keys) > 1 and set(key_words(folder, label, keys, words)
                                 .values()) == {words}:
            same.append(set(keys))
        for char in chars:
            if char not in mode.chars:
                mode.chars.append(char)
        if chars and first_big(words) not in mode.chars_words:
            mode.chars_words = ". ".join(filter(None, (
                mode.chars_words, first_big(words))))
    known.update(BETTER.get(folder, {}))
    if all(char.isdigit() for char in mode.chars):
        mode.chars.sort()
    mode.arrows = arrows
    for part in spec.split():
        name, _, key = part.partition("=")
        if name in BUTTONS:
            if key.startswith("@"):
                mode.binds[name] = MOMENTS[key[1:]]
            elif key == "shift":
                mode.binds[name] = "shift", (
                    "Hold it and press an arrow to listen that way"
                    if folder == "led-football" else
                    "Hold it and press left or right to turn the aim by 1 "
                    "degree")
            else:
                mode.binds[name] = key, known.get(key) or SPLIT.get(
                    folder, {}).get(key, "")
        elif name == "typing":
            mode.typing = word_typing if key == "word" else True
        elif name in ("four", "eight", "corners"):
            mode.stick = name
        elif name == "repeat":
            mode.repeat = key
        elif name in ("grid", "pick"):
            setattr(mode, "grid" if name == "grid" else "typing",
                    True if name == "grid" else "pick")
    # Everything else goes on the right stick.
    direct = {key for key, _ in mode.binds.values() if isinstance(key, str)}
    if "@ahead" in spec:
        direct |= {"enter"}
    if "@bat" in spec or "@fire" in spec or "@dock" in spec:
        direct |= {"space", "enter"}
    direct |= {key for key, bound in (
        ("space", "@bully"), ("p", "@bully"),
        ("c", "@take_back"), ("p", "@take_back"),
        ("tab", "@run"), ("d", "@short"), ("p", "@long"), ("enter", "@yes"),
        ("y", "@yes"), ("n", "@no")) if bound in spec}
    if "@again" in spec:
        direct |= {"v", "r"}
    direct |= {"f1", "backspace", "grave"}        # they have buttons in every game
    for group in same:
        if group & direct:
            direct |= group
    skip = direct | COMMON - ({"escape"} if folder == "led-football"
                              else set()) | {mode.repeat, "space", "h"
                                             if folder == "led-football"
                                             else ""}
    if mode.stick == "corners":
        skip |= set(CORNERS.values())
    told: set[str] = set()
    for key, words in known.items():
        if key in skip or key in told:
            continue
        for group in same:
            if key in group:
                told |= group
                if folder in SWAPS and key in "wasd":
                    # With two people these letters run, the other one asks.
                    key = next((each for each in sorted(group)
                                if each not in "wasd"), key)
        mode.more.append((key, words))
    if folder == "led-lantern":          # these have buttons
        mode.more = [each for each in mode.more if each[0] not in "fds"]
    if folder == "led-football":         # pausing has a button: Start
        mode.more = [each for each in mode.more if each[0] != "f"]
    return mode


# Classes that say nothing about keys, or only what is new.
GUESS = [("Left and Right Arrow", "Go to the column where it will land"),
         ("Space or Enter", "Here it lands. After the game: go on"),
         ("W", "Where the ball and you are")]


def rows_of(folder: str, maker: type, plays: dict[str, type]
            ) -> list[tuple[str, str]]:
    if folder == "led-brick-bounce" and not maker.KEYS:
        return GUESS if maker.__name__ == "PlayGuess" \
            else plays["PlayBlast"].KEYS
    if maker.__name__ == "PlayGrid":
        return [*maker.KEYS, *(row for row in plays["PlayModern"].KEYS
                               if row[0] not in ("C", "0 to 9",
                                                 "T or Minus"))]
    if maker.__name__ == "PlayCan":
        return [*maker.KEYS, ("W", "The question again"), *(
            row for row in plays["PlayModern"].KEYS
            if row[0] in ("Up and Down Arrow", "G and O", "B"))]
    if maker.__name__ == "PlayColors":
        return [*maker.KEYS, ("W", "The question again")]
    return maker.KEYS


def new_modes(folder: str, app_class: Any) -> dict[str, Mode]:
    """The modes of a newer game, by the names of its Play classes."""
    plays = {maker.__name__: maker for maker, _ in app_class.PLAYS.values()}
    specs, found = SPECS[folder], {}
    for name, maker in plays.items():
        rows = [row for row in rows_of(folder, maker, plays)]
        found[name] = make_mode(folder, maker.TOPIC,
                                specs.get(name, specs.get("*", "")), rows)
    # Two that share a heading but not the keys need names of their own.
    lines: dict[str, list[str]] = {}
    for line, (maker, _) in app_class.PLAYS.items():
        lines.setdefault(maker.__name__, []).append(line)
    for name, mode in found.items():
        twins = [other for other, each in found.items()
                 if each.title == mode.title]
        clash = any((found[other].binds, found[other].more)
                    != (mode.binds, mode.more) for other in twins)
        if clash or mode.title == "How to play":
            mode.title = ", ".join(lines[name])
    return found


def old_modes(folder: str, page: Path) -> dict[str, Mode]:
    """The modes of an older game, by the type of game."""
    found = {}
    rows = tables(page)
    for kind, spec in SPECS[folder].items():
        title = {"original": "The original game",
                 "extended": "The extended games",
                 "two": "The original game with two boxers"}.get(kind, "")
        table = rows.get(kind) or rows.get("original") or rows.get("", [])
        if spec == "menu":
            continue
        if kind == "two":
            mode = Mode(title, {
                "a": ("period", "Punch. Before a round: start it"),
                "b": ("comma", "Block, as long as you hold it"),
                "x": ("2", "Where both are"),
                "y": ("3", "What both are doing"), "lb": ("4", "Time left"),
                "rb": ("1", "Score")},
                [("Arrows", "One step for each press")])
        else:
            mode = make_mode(folder, title, spec, table)
        found[kind] = mode
    return found


def modes_for(folder: str, app_class: Any, page: Path) -> dict[str, Mode]:
    if folder not in SPECS:
        return {}
    if getattr(app_class, "PLAYS", None):
        found = new_modes(folder, app_class)
    else:
        found = old_modes(folder, page)
    for name, mode in found.items():
        if folder in SWAPS and name != "PlayOriginal":
            mode.second = (
                "With two people and two controllers, each has one side. The "
                "side that defends runs with the left stick or the "
                "directional pad"
                + ("." if folder == "led-football-advanced" else
                   ". A reaches for the ball, and X changes the defender."))
        elif folder == "led-tennis" or name == "two":
            mode.second = "In a game for two, the second controller plays the far side." \
                if folder == "led-tennis" else \
                "The second controller has the same buttons for player 2."
        elif folder == "led-hockey" and name == "extended":
            mode.second = ("In a game for two with two controllers, each "
                           "player presses A at the face-off.")
    return found


def second_spec(folder: str, name: str) -> dict[str, str]:
    """The buttons and arrows of the second controller."""
    spec = SECOND.get(folder, "")
    if isinstance(spec, dict):
        spec = spec.get(name, spec["*"])
    return dict(part.split("=") for part in spec.split())


# ---- the words of the help -----------------------------------------------
LAYOUT = ("The names are those of an Xbox controller. On a PlayStation "
          "controller, A is Cross, B is Circle, X is Square and Y is "
          "Triangle.")


def sentence(text: str) -> str:
    text = first_big(text)
    return text + "." * (text[-1:] not in ".?!")


def rows_for(mode: Mode) -> list[tuple[str, str]]:
    """Each control and what it does, for the help."""
    rows: list[tuple[str, str]] = []
    pad = "Directional pad or left stick"
    if mode.typing == "pick":
        rows.append(("Right stick", "Go to a light, starting in the middle: "
                     "left and right for the letter, up and down for the "
                     "number"))
    if mode.grid:
        rows.append((pad, "Go to one of the eleven buttons. A presses it"))
    elif mode.typing and mode.typing != "pick":
        rows.append((f"{pad}, left and right" + (
            ", while you type" if callable(mode.typing) else ""),
            "Choose a character to type. "
                     f"A types it. {sentence(mode.chars_words)}"))
    for label, words in mode.arrows:
        if mode.grid:
            continue
        ways = [way for way in WAYS
                if way in re.sub("Page Up|Page Down", "", label).lower()]
        name = pad + ("" if len(ways) in (0, 4) or "Arrows" in label
                      or "Arrow keys" in label
                      else ", " + " and ".join(ways))
        for button, key in (("Left", "left"), ("Right", "right")):
            if label.startswith(f"{button} Arrow, "):
                name = f"{pad}, {key}"
        extra = {"while you hold": ", while you hold A",
                 "after a hand": ", after a hand",
                 "Hold Space": ", while you hold A"}
        name += next((words_ for part, words_ in extra.items()
                      if part in label), "")
        rows.append((name, words))
    if mode.stick == "corners":
        rows.append(("Left stick, across a corner",
                     "The same, one step across the corner"))
    elif mode.stick == "eight":
        rows.append(("Left stick", "It goes in eight directions"))
    grouped: dict[str, list[str]] = {}
    for button in BUTTONS:
        key, words = mode.binds.get(button, ("", ""))
        if words:
            grouped.setdefault(words, []).append(NAMES[button])
    typed = mode.typing and mode.typing != "pick"
    for words, names in grouped.items():
        if mode.grid and "A" in names:
            names.remove("A")
            rows.append(("A", "Press the button that you chose. If you chose "
                         "none: " + words))
        if typed and "A" in names and "Type" not in words:
            names.remove("A")
            rows.append(("A", "Type the character that you chose. If you "
                         "chose none: " + words[0] + words[1:]))
        if names:
            rows.append((" or ".join(names), words))
    if mode.chars and not typed and mode.typing != "pick":
        rows.append(("Right stick, left and right", "Choose a character. "
                     "Press the stick to type it. "
                     + sentence(mode.chars_words)))
    if mode.more:
        rows.append((
            "Right stick, up and down",
            "Choose one of these, and press the stick to do it: "
            + "; ".join(words for _, words in mode.more)))
    if mode.second:
        rows.append(("Second controller", mode.second))
    return [(name, sentence(words)) for name, words in rows]


def common_rows(folder: str) -> list[tuple[str, str]]:
    """What is the same in every game."""
    if folder == "led-football":
        start = "Pause, or go on"
    elif folder == "led-card-table":
        start = "Choose, like A"
    else:
        start = "Stop the game and open the game menu, or go on"
    return [("Start", sentence(start)),
            ("Back", "What to do now. Press it again for the full help "
             "page."),
            ("Press the left stick", "The last message again.")]


MENUS = [("Directional pad or left stick", "Up and down choose a line. Hold "
          "it to go on. Left goes back."),
         ("A", "Choose the line."), ("B", "Go back."),
         ("X", "The last message again."),
         ("Left and right bumper", "The first and the last line."),
         ("Back", "Help.")]
VIBRATION = ("The controller vibrates with what happens in the game, if it "
             "can. Controller vibration, in Settings, turns that on or off.")
INTRO = ("You can play with a game controller, but you never need one. Turn "
         "on Game controllers in Settings, and it works as soon as you "
         "connect it. ")
LANTERN = [
    ("Left stick, or left and right on the directional pad",
     "Turn. The stick can turn slowly too."),
    ("Right trigger, or up", "Push."), ("Left trigger, or down", "Brake."),
    ("A, or right bumper", "Start a sector, shoot. Hold it to go on "
     "shooting."),
    ("X, or left bumper", "Hold it to turn toward the nearest target."),
    ("Y", "The three nearest things, and where they are."),
    ("Back", "Score, sector and how many targets are left."),
    ("Start", "Stop the game and open the game menu."),
    ("Press the left stick", "The last message again.")]


def sections(folder: str, modes: dict[str, Mode]
             ) -> list[tuple[str, list[tuple[str, str]]]]:
    """The whole help about the controller: headings and their rows."""
    found = []
    for mode in modes.values():
        rows = rows_for(mode)
        if folder == "led-lantern":
            rows = LANTERN + [each for each in rows
                              if each[0].startswith("Right stick")]
        title = mode.title or "In the game"
        for i, (other, same) in enumerate(found):
            if same == rows:             # one table for both
                if title not in other.split(", "):
                    found[i] = f"{other}, {title}", same
                break
        else:
            found.append((title, rows))
    if folder not in ("led-lantern", "led-card-table"):
        found.append(("In every game", common_rows(folder)))
    found.append(("In the menus", MENUS))
    return found


def text_pages(folder: str, modes: dict[str, Mode]) -> list[str]:
    """The same as pages to read in the game's own Help menu."""
    lines = [INTRO + LAYOUT]
    for title, rows in sections(folder, modes):
        parts = [f"{name}: {words}" for name, words in rows]
        for start in range(0, len(parts), 5):
            head = f"{title}" + (", continued" if start else "")
            lines.append(f"{head}. " + " ".join(parts[start:start + 5]))
    return [*lines, VIBRATION]


def folder_of(name: str) -> str:
    """Where a game lives, from the name in its window."""
    return {"Brain Baffler": "led-word-arcade"}.get(
        name, name.lower().replace(" ", "-"))


def readme_section(folder: str, modes: dict[str, Mode]) -> str:
    """The same as a part of README.md, from which a game makes its help."""
    def wrapped(text: str) -> str:
        return textwrap.fill(text, 78, break_on_hyphens=False)
    out = [f"## {HEADING}", wrapped(
        INTRO + LAYOUT)]
    for title, rows in sections(folder, modes):
        out += [f"### {title}", "\n".join(
            ["| Control | What it does |", "| --- | --- |",
             *(f"| {name} | {words} |" for name, words in rows)])]
    return "\n\n".join([*out, wrapped(VIBRATION)]) + "\n\n"


def help_section(folder: str, modes: dict[str, Mode]) -> str:
    """The same as a part of the help page."""
    out = [f'<h2 id="game-controller">{HEADING}</h2>',
           f"<p>{INTRO}{LAYOUT}</p>"]
    for title, rows in sections(folder, modes):
        out.append(f"<h3>{html.escape(title)}</h3>")
        out.append('<table><thead><tr><th scope="col">Control</th>'
                   '<th scope="col">What it does</th></tr></thead><tbody>')
        out += [f'<tr><th scope="row">{html.escape(name)}</th>'
                f"<td>{html.escape(words)}</td></tr>" for name, words in rows]
        out.append("</tbody></table>")
    return "\n".join([*out, f"<p>{VIBRATION}</p>"]) + "\n"


def add_to_page(text: str, section: str) -> str:
    """Put the part into a help page, before the menus or the rules."""
    # Lantern has such a part already. Ours says the same, and more.
    for own, end in ("h2", "<h2|</main>"), ("h3", "<h[23]|</main>"):
        text = re.sub(rf'<{own} id="[^"]*">{HEADING}</{own}>.*?(?={end})',
                      "", text, flags=re.S)
    text = re.sub(rf'<li><a href="#[^"]*">{HEADING}</a></li>\n?', "", text)
    link = f'<li><a href="#game-controller">{HEADING}</a></li>\n'
    for place in ("menus", "settings", "hear"):
        heading, entry = (f'<h2 id="{place}">',
                          f'<li><a href="#{place}">')
        if heading in text and entry in text:
            text = text.replace(entry, link + entry, 1)
            return text.replace(heading, section + heading, 1)
    if "</ul>\n</nav>" in text and "</main>" in text:
        text = text.replace("</ul>\n</nav>", link + "</ul>\n</nav>", 1)
        return text.replace("</main>", section + "</main>", 1)
    raise ValueError("The help page has no place for the controller")
