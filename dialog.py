"""A question with buttons, in the window of the game or of the pack.

Tab and Shift+Tab go from button to button, and Enter or Space presses one.
Escape is the same as the last button, which never changes anything.

This file is the same in all the games. It is kept in led-games, and
share_gamepad.py there copies it.
"""
from typing import Any, Callable

import pygame

import crashlog

BLACK, WHITE, YELLOW, BLUE = ((10, 9, 12), (244, 244, 240), (255, 214, 64),
                              (24, 74, 150))
KEYS = ("Press Tab or Shift+Tab to go to a button, and Enter to press it. "
        "Backspace, or Grave, the key above Tab, says the text again.")
AGAIN = pygame.K_BACKSPACE, pygame.K_BACKQUOTE    # the last message again


def key_of(event: Any) -> int:
    """The key of an event. The key above Tab has another letter on many
    keyboards, so it is found by its place and is always Grave."""
    if getattr(event, "scancode", 0) == pygame.KSCAN_GRAVE:
        return pygame.K_BACKQUOTE
    return event.key


def tell(app: Any, text: str) -> None:
    """Menus speak to a screen reader even if the game itself is silent."""
    if getattr(app, "indicators", True) or app.reader_running():
        app.speaker(text, interrupt=True)


class Dialog:
    def __init__(self, app: Any, title: str, text: str, buttons: list[str],
                 step: Callable[["Dialog"], None] | None = None,
                 at: int = 0) -> None:
        """step is called all the time, for work that goes on meanwhile.
        at: the button to begin with."""
        self.app, self.title, self.text = app, title, text
        self.buttons, self.step = buttons, step
        self.at = at
        self.pressed: str | None = None
        self.drawn: Any = None
        self.places: list[pygame.Rect] = []
        self.deaf = 0.0

    def run(self) -> str:
        """Returns the button that was pressed."""
        app, end = self.app, pygame.time.get_ticks() + 250
        self.pressed = None
        tell(app, f"{self.title}. {self.text} {self.button()}")
        while self.pressed is None:
            crashlog.alive()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    app.running = False
                    self.pressed = self.buttons[-1]
                elif event.type == pygame.KEYDOWN:
                    # The key that opened this may still be on its way.
                    if pygame.time.get_ticks() > end \
                            and not event.mod & pygame.KMOD_ALT:
                        self.key(key_of(event), bool(
                            event.mod & pygame.KMOD_SHIFT))
                elif event.type == pygame.MOUSEBUTTONDOWN \
                        and event.button == 1:
                    self.click(event.pos)
            if self.step and self.pressed is None:
                self.step(self)
            self.draw()
            pygame.time.wait(10)
        app.drawn, app.deaf = None, 0.3
        return self.pressed

    def button(self) -> str:
        return f"{self.buttons[self.at]}, button"

    def change(self, text: str, buttons: list[str] | None = None,
               aloud: bool = True) -> None:
        self.text = text
        if buttons:
            self.buttons, self.at = buttons, 0
        if aloud:
            tell(self.app, text + (f" {self.button()}" if buttons else ""))

    def key(self, key: int, shift: bool = False) -> None:
        back = key in (pygame.K_UP, pygame.K_LEFT) or (
            key == pygame.K_TAB and shift)
        if back or key in (pygame.K_TAB, pygame.K_DOWN, pygame.K_RIGHT):
            self.at = (self.at + (-1 if back else 1)) % len(self.buttons)
            tell(self.app, self.button())
        elif key in (pygame.K_HOME, pygame.K_END):
            self.at = 0 if key == pygame.K_HOME else len(self.buttons) - 1
            tell(self.app, self.button())
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            self.pressed = self.buttons[self.at]
        elif key == pygame.K_ESCAPE:
            self.pressed = self.buttons[-1]
        elif key in AGAIN:
            tell(self.app, f"{self.text} {self.button()}")
        elif key == pygame.K_F1:
            tell(self.app, KEYS)

    def click(self, position: tuple[int, int]) -> None:
        for number, place in enumerate(self.places):
            if place.collidepoint(position):
                self.at, self.pressed = number, self.buttons[number]

    # ---- picture ---------------------------------------------------------
    def draw(self) -> None:
        window = self.app.window
        view = window.get_size(), self.text, tuple(self.buttons), self.at
        if view == self.drawn:
            return
        self.drawn = view
        wide, high = window.get_size()
        size = max(14, min(high // 30, wide // 40))
        plain = pygame.font.SysFont("arial,helvetica,freesans", size)
        bold = pygame.font.SysFont("arial,helvetica,freesans", size + 8,
                                   bold=True)
        window.fill(BLACK)
        window.blit(bold.render(self.title, True, WHITE), (size, size))
        y = size * 4
        for line in wrapped(self.text, plain, wide - 2 * size):
            window.blit(plain.render(line, True, WHITE), (size, y))
            y += int(size * 1.4)
        y += size
        self.places = []
        for number, words in enumerate(self.buttons):
            image = plain.render(words, True, WHITE)
            place = pygame.Rect(size, y, image.get_width() + 2 * size,
                                int(size * 1.9))
            chosen = number == self.at
            pygame.draw.rect(window, BLUE if chosen else (50, 54, 66), place,
                             border_radius=6)
            pygame.draw.rect(window, YELLOW if chosen else WHITE, place,
                             4 if chosen else 1, border_radius=6)
            window.blit(image, image.get_rect(center=place.center))
            self.places.append(place)
            y += int(size * 2.3)
        pygame.display.flip()


def wrapped(text: str, font: pygame.font.Font, wide: int) -> list[str]:
    lines = [""]
    for word in text.split():
        trial = f"{lines[-1]} {word}".strip()
        if lines[-1] and font.size(trial)[0] > wide:
            lines.append(word)
        else:
            lines[-1] = trial
    return lines
