"""Draws the game as the 1977 handheld: cream case, stadium, red LEDs, keys."""
import pygame

from game import COLUMNS, LANES, LIVE

WIDTH, HEIGHT = 800, 1280
ROOM, CASE, SHADE = (44, 26, 20), (236, 224, 200), (196, 180, 152)
EDGE, BLUE, GREEN = (150, 134, 108), (24, 74, 150), (30, 92, 34)
BLACK, WHITE, ENDZONE = (12, 8, 10), (244, 244, 240), (62, 140, 205)
YELLOW = (255, 214, 64)
TEAL, ORANGE, RED = (22, 104, 128), (244, 142, 26), (226, 62, 26)
KEY_TEXT = (226, 236, 214)
LED, LED_OFF = (255, 44, 56), (30, 8, 12)

FIELD = pygame.Rect(166, 262, 468, 168)      # the nine black yards
CELL_W, CELL_H = FIELD.w // COLUMNS, FIELD.h // LANES
SCORE = pygame.Rect(200, 128, 400, 74)       # three windows of digits
KEYS = {                                     # key: rectangle, face, colour
    "s": (pygame.Rect(142, 604, 78, 72), "ST", TEAL),
    "c": (pygame.Rect(142, 700, 78, 72), "SC", TEAL),
    "k": (pygame.Rect(256, 652, 78, 72), "K", TEAL),
    "run": (pygame.Rect(452, 652, 78, 72), "run", ORANGE),
    "up": (pygame.Rect(566, 604, 78, 72), "up", RED),
    "down": (pygame.Rect(566, 700, 78, 72), "down", RED),
}
CARD = pygame.Rect(40, 40, 720, 1040)        # menus and help
ROW = 52                                     # height of a menu line
TIP = pygame.Rect(76, 560, 648, 500)         # what to do now
SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc",
            "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg",
            "9": "abcdfg"}


def scaled(rect, k):
    return pygame.Rect(rect[0] * k, rect[1] * k, rect[2] * k, rect[3] * k)


class Picture:
    def __init__(self):
        self.fonts = {}
        big = pygame.Surface((WIDTH * 2, HEIGHT * 2))
        self.draw_case(big)
        # Drawn double size, then shrunk, so that curves look smooth.
        self.case = pygame.transform.smoothscale(big, (WIDTH, HEIGHT))
        self.glows = {}

    def font(self, size, bold=False):
        if (size, bold) not in self.fonts:
            self.fonts[size, bold] = pygame.font.SysFont(
                "arial,helvetica,freesans", size, bold=bold)
        return self.fonts[size, bold]

    def text(self, surface, text, center, size, color, bold=True):
        image = self.font(size, bold).render(text, True, color)
        surface.blit(image, image.get_rect(center=center))

    # ---- the parts that never change -------------------------------------
    def draw_case(self, s):
        def box(rect, color, radius=0, width=0):
            pygame.draw.rect(s, color, scaled(rect, 2), width * 2,
                             border_radius=radius * 2)

        def label(text, x, y, size, color, bold=True):
            self.text(s, text, (x * 2, y * 2), size * 2, color, bold)

        s.fill(ROOM)
        box((72, 28, 664, 1064), (26, 14, 10), 26)      # shadow
        box((66, 18, 668, 1064), EDGE, 24)
        box((68, 18, 664, 1060), CASE, 22)
        box((118, 34, 564, 52), EDGE, 4)                # nameplate
        box((121, 37, 558, 46), BLUE, 3)
        label("LED ELECTRONICS", 400, 60, 34, WHITE)

        # The stadium: an oval bowl with rings of seats.
        box((26, 104, 748, 412), EDGE, 206)
        box((28, 102, 744, 408), CASE, 204)
        for ring in range(5):
            d = 10 + ring * 11
            box((28 + d, 102 + d, 744 - 2 * d, 408 - 2 * d), SHADE,
                204 - d, 2)
        box((94, 172, 612, 282), EDGE, 141)
        box((96, 174, 608, 278), GREEN, 139)
        # Scoreboard set into the top of the bowl.
        box((184, 102, 432, 128), EDGE, 6)
        box((188, 100, 424, 128), CASE, 4)
        box(SCORE.inflate(8, 8), WHITE, 3)
        for i in range(3):
            box((SCORE.x + i * 134, SCORE.y, 132, SCORE.h), BLACK)
        names = (("DOWN", "HOME"), ("FIELD POSITION", "TIME REMAINING"),
                 ("YARDS TO GO", "VISITOR"))
        for i, (above, below) in enumerate(names):
            x = SCORE.x + i * 134 + 66
            label(above, x, SCORE.y - 13, 12, BLUE)
            label(below, x, SCORE.bottom + 14, 12, BLUE)

        # The field, with blue end zones and goal posts.
        box((FIELD.x - 32, FIELD.y - 8, FIELD.w + 64, FIELD.h + 16), WHITE, 2)
        box((FIELD.x - 26, FIELD.y - 3, 22, FIELD.h + 6), ENDZONE)
        box((FIELD.right + 4, FIELD.y - 3, 22, FIELD.h + 6), ENDZONE)
        box(FIELD, BLACK)
        for column in range(COLUMNS + 1):
            x = FIELD.x + column * CELL_W
            box((x - 1, FIELD.y, 3, FIELD.h), WHITE)
            for lane in (1, 2):
                box((x - 6, FIELD.y + lane * CELL_H - 1, 13, 3), WHITE)
        middle = FIELD.centery
        for x, out in ((FIELD.x - 38, -1), (FIELD.right + 38, 1)):
            for a, b in (((0, 0), (12, 0)), ((12, -22), (12, 22)),
                         ((12, -22), (26, -26)), ((12, 22), (26, 26))):
                pygame.draw.line(
                    s, WHITE, ((x + a[0] * out) * 2, (middle + a[1]) * 2),
                    ((x + b[0] * out) * 2, (middle + b[1]) * 2), 5)

        # Keys.
        box((98, 560, 604, 256), EDGE, 6)
        box((101, 563, 598, 250), BLACK, 4)
        for rect, face, color in KEYS.values():
            box(rect.inflate(6, 6), (60, 56, 56), 8)
            box(rect, color, 7)
            self.draw_face(s, rect, face)
        label("PRO 1        OFF        PRO 2", 400, 794, 15, WHITE)

        # Speaker, football player and badge.
        for i in range(9):
            y = 846 + i * 23
            box((108, y, 252, 12), EDGE, 6)
            box((110, y + 2, 248, 8), (52, 40, 32), 4)
        for x, y, r in ((474, 962, 60), (548, 912, 58), (622, 962, 60)):
            pygame.draw.circle(s, SHADE, (x * 2, y * 2), r * 2, 10)
            pygame.draw.circle(s, CASE, (x * 2, y * 2), r * 2 - 9)
        for i in range(3):                              # helmet face guard
            box((524, 900 + i * 16, 48, 7), SHADE, 3)
        box((545, 860, 6, 80), SHADE)
        box((402, 966, 294, 88), EDGE, 4)
        box((404, 966, 290, 84), CASE, 4)
        box((412, 974, 274, 68), BLUE, 3)
        label("FOOTBALL", 549, 1009, 44, WHITE)
        label("FOOTBALL", 549, 1008, 43, BLUE)
        label("FOOTBALL", 549, 1008, 42, (206, 214, 222))

    def draw_face(self, s, rect, face):
        cx, cy = rect.center
        shapes = {"up": [((0, -18), (18, 15), (-18, 15))],
                  "down": [((0, 18), (18, -15), (-18, -15))],
                  "run": [((-24, 0), (-4, -16), (-4, 16)),
                          ((24, 0), (4, -16), (4, 16))]}
        if face in shapes:
            for points in shapes[face]:
                pygame.draw.polygon(s, KEY_TEXT, [
                    ((cx + x) * 2, (cy + y) * 2) for x, y in points])
        else:
            self.text(s, face, (cx * 2, cy * 2), 80, KEY_TEXT)

    # ---- the lights ------------------------------------------------------
    def light(self, surface, lane, column, bright):
        """One LED dash. The runner is bright, the tacklers are dim."""
        if bright not in self.glows:
            w, h = CELL_W + 16, CELL_H
            glow = pygame.Surface((w, h))
            steps = 14 if bright else 7
            for i in range(steps):
                part = (i + 1) / steps
                shade = [int(c * part ** 2 * (0.6 if bright else 0.35))
                         for c in LED]
                size = pygame.Rect(0, 0, 58 - 42 * part, 44 - 38 * part)
                size.center = w // 2, h // 2
                pygame.draw.rect(glow, shade, size, border_radius=16)
            core = pygame.Rect(0, 0, 32, 11) if bright else (
                pygame.Rect(0, 0, 22, 7))
            core.center = w // 2, h // 2
            pygame.draw.rect(glow, (255, 120, 120) if bright
                             else (214, 26, 40), core, border_radius=3)
            self.glows[bright] = glow
        glow = self.glows[bright]
        spot = glow.get_rect(center=(
            FIELD.x + column * CELL_W + CELL_W // 2,
            FIELD.y + lane * CELL_H + CELL_H // 2))
        surface.blit(glow, spot, special_flags=pygame.BLEND_RGB_ADD)

    def digits(self, surface, text, center, lit):
        """Seven-segment numbers. A dot lights the decimal point."""
        size, gap = 21, 36
        x = center[0] - len(text.replace(".", "")) * gap // 2 + 5
        y = center[1] - size - 2
        s = size
        spots = {"a": (3, 0, s - 2, 4), "g": (3, s, s - 2, 4),
                 "d": (3, 2 * s, s - 2, 4), "f": (0, 3, 4, s - 3),
                 "e": (0, s + 3, 4, s - 3), "b": (s, 3, 4, s - 3),
                 "c": (s, s + 3, 4, s - 3)}
        for char in text:
            if char == ".":
                pygame.draw.rect(surface, LED if lit else LED_OFF,
                                 (x - 8, y + 2 * s, 5, 5))
                continue
            for name, (dx, dy, w, h) in spots.items():
                on = lit and name in SEGMENTS.get(char, "")
                pygame.draw.rect(surface, LED if on else LED_OFF,
                                 (x + dx, y + dy, w, h))
            x += gap

    def draw_scoreboard(self, surface, game, panel):
        # Like the original, the numbers are dark while a play is running.
        lit = game.state != LIVE
        centers = [(SCORE.x + i * 134 + 66, SCORE.centery) for i in range(3)]
        if panel == "status":
            side, yard = game.side_and_yard
            values = (str(game.down), f"{yard:2}",
                      "  " if game.to_go is None else f"{game.to_go:2}")
            if yard != 50 and lit:      # which side of the 50 the ball is on
                x, y = centers[1]
                d = -1 if side == 0 else 1
                pygame.draw.polygon(surface, LED, (
                    (x + 42 * d, y - 10), (x + 42 * d, y + 10),
                    (x + 56 * d, y)))
        else:
            values = (f"{game.scores[0]:2}", f"{game.clock:4.1f}",
                      f"{game.scores[1]:2}")
        for value, center in zip(values, centers):
            self.digits(surface, value, center, lit)

    def draw_game(self, surface, game, panel, blink, pressed):
        surface.blit(self.case, (0, 0))
        self.draw_scoreboard(surface, game, panel)
        mirror = game.team == 1
        for i, (lane, column) in enumerate(game.tacklers):
            if i == game.tackled_by and int(blink * 4) % 2:
                continue
            self.light(surface, lane,
                       COLUMNS - 1 - column if mirror else column, False)
        column = COLUMNS - 1 - game.column if mirror else game.column
        self.light(surface, game.lane, column, True)
        if pressed in KEYS:
            pygame.draw.rect(surface, WHITE, KEYS[pressed][0].inflate(8, 8),
                             4, border_radius=9)

    # ---- words -----------------------------------------------------------
    def wrap(self, text, size, width):
        lines, line = [], ""
        for word in text.split():
            trial = f"{line} {word}".strip()
            if self.font(size).size(trial)[0] > width:
                lines.append(line)
                trial = word
            line = trial
        return lines + [line]

    def draw_caption(self, surface, score, text, prompt, hint):
        """The score, the last message, what to do now, and the keys."""
        pygame.draw.rect(surface, ROOM, (0, 1092, WIDTH, HEIGHT - 1092))
        middle = WIDTH // 2
        self.text(surface, score, (middle, 1112), 24, WHITE)
        for i, line in enumerate(self.wrap(text, 22, 760)[:2]):
            self.text(surface, line, (middle, 1146 + i * 27), 22, WHITE,
                      False)
        self.text(surface, prompt, (middle, 1213), 26, YELLOW)
        self.text(surface, hint, (middle, 1254), 18, (214, 196, 170), False)

    def draw_tip(self, surface, text):
        """A box over the keys that says what to do now."""
        pygame.draw.rect(surface, BLACK, TIP, border_radius=8)
        pygame.draw.rect(surface, YELLOW, TIP, 4, border_radius=8)
        for i, line in enumerate(self.wrap(text, 28, TIP.w - 60)):
            image = self.font(28).render(line, True, WHITE)
            surface.blit(image, (TIP.x + 30, TIP.y + 28 + i * 40))

    def item_at(self, x, y, count):
        """Which menu line is at this point, or None."""
        row = (y - CARD.y - 36) // ROW
        inside = CARD.collidepoint(x, y) and 0 <= row < count
        return row if inside else None

    def draw_list(self, surface, items, choice, whole_item):
        """A menu, or one page of help when whole_item is set."""
        surface.blit(self.case, (0, 0))
        shade = pygame.Surface(CARD.size)
        shade.fill(BLACK)
        shade.set_alpha(232)
        surface.blit(shade, CARD)
        if whole_item:
            for i, line in enumerate(self.wrap(items[choice], 32, 640)):
                image = self.font(32).render(line, True, WHITE)
                surface.blit(image, (CARD.x + 40, CARD.y + 60 + i * 46))
            return
        for i, item in enumerate(items):
            y = CARD.y + 36 + i * ROW
            if i == choice:
                pygame.draw.rect(surface, BLUE, (CARD.x + 20, y, 680, 48),
                                 border_radius=6)
            image = self.font(26, i == choice).render(item, True, WHITE)
            surface.blit(image, (CARD.x + 36, y + 9))
