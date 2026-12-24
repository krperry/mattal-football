"""Rules for the 1977-style handheld football game. No sound or graphics here.

The field is 9 columns by 3 rows and is played left to right:
  column 0 is where the runner starts and column 8 is the far end. Home runs
  to the right and Visitor to the left, so the screen mirrors the columns
  when Visitor has the ball.
  lane 0 is the top row, 1 the middle, 2 the bottom row.
"""
import random

LANES = 3
COLUMNS = 9            # "The playing field is 9 yards long"
QUARTER_MINUTES = 15.0
QUARTER_SECONDS = 150  # a 15 minute quarter lasts 2 1/2 real minutes
TEAMS = ("Home", "Visitor")

# Seconds between defensive moves. Regular is Pro 1, timed from video of a real
# unit. The manual says Pro 2 is 50 percent faster. Half speed and super fast,
# which is twice the regular speed, are our additions.
LEVELS = {"half": 1.0, "regular": 0.5, "50 percent faster": 0.5 / 1.5,
          "super fast": 0.25}

# How often a tackler steps in any direction instead of toward the runner.
# In the original every step was toward the runner.
DIFFICULTIES = {"easy": 0.5, "medium": 0.25, "original": 0.0}

# (lane, column) of the five tacklers, as seen on a real unit: three across
# the line, one behind them, and the "safety man" at the far end.
FORMATION = ((0, 3), (1, 3), (2, 3), (1, 5), (1, 8))

READY, LIVE, DEAD, OVER = "ready", "live", "dead", "over"


class Game:
    def __init__(self, level="regular", rng=None, difficulty="original"):
        self.move_delay = LEVELS[level]
        self.level = level
        self.difficulty = difficulty
        self.mistakes = DIFFICULTIES[difficulty]
        self.rng = rng or random.Random()
        self.scores = [0, 0]
        self.quarter = 1
        self.clock = QUARTER_MINUTES
        self.events = []
        self._new_possession(0, 20)
        self.set_up()

    # ---- field situation -------------------------------------------------
    def _new_possession(self, team, ball):
        self.team = team
        self.ball = ball          # yards from the offense's own goal line
        self._first_down()

    def _first_down(self):
        self.down = 1
        self.target = min(self.ball + 10, 100)

    @property
    def to_go(self):
        """Yards needed for a first down, or None when it is goal to go."""
        return None if self.target >= 100 else self.target - self.ball

    @property
    def side_and_yard(self):
        """Which team's side of the field the ball is on, and the yard line."""
        if self.ball <= 50:
            return self.team, self.ball
        return 1 - self.team, 100 - self.ball

    def set_up(self):
        """ST or SC pressed: line everybody up for the next play."""
        if self.state_is(LIVE, OVER):
            return
        if self.clock <= 0:
            self.clock = QUARTER_MINUTES
        self.lane, self.column = 1, 0
        self.tacklers = [list(p) for p in FORMATION]
        self.tackled_by = None
        self.gain = 0
        self.reached = False         # crossed the first down mark yet?
        self.timer = 0.0
        self.wait = self._next_wait()
        self.state = READY

    def state_is(self, *states):
        return getattr(self, "state", DEAD) in states

    def _tackler_at(self, lane, column):
        for i, spot in enumerate(self.tacklers):
            if spot == [lane, column]:
                return i
        return None

    def distance_ahead(self, lane=None):
        """Yards to the nearest tackler ahead in a lane, or None if clear.

        Running off the far end brings the runner back to the start, so the
        look ahead wraps the same way. In another lane, 0 means right beside.
        """
        first = 1
        if lane is None:
            lane = self.lane
        elif lane != self.lane:
            first = 0
        if not 0 <= lane < LANES:
            return None
        for distance in range(first, COLUMNS):
            if self._tackler_at(lane, (self.column + distance) % COLUMNS) \
                    is not None:
                return distance
        return None

    def distance_behind(self):
        """Yards to the nearest tackler behind the runner in his row."""
        for distance in range(1, self.column + 1):
            if self._tackler_at(self.lane, self.column - distance) \
                    is not None:
                return distance
        return None

    # ---- the player's keys -----------------------------------------------
    def forward(self):
        self._move(0, 1)

    def back(self):
        """Run backward, if there is room behind the runner."""
        if self.column == 0:
            self.events.append(("sideline",))
        else:
            self._move(0, -1)

    def dodge(self, direction):
        """-1 moves up a row, 1 moves down a row."""
        self._move(direction, 0)

    def _move(self, side, ahead):
        if not self.state_is(READY, LIVE):
            return
        lane = self.lane + side
        if not 0 <= lane < LANES:
            self.events.append(("sideline",))
            return
        self.state = LIVE
        column = (self.column + ahead) % COLUMNS
        tackler = self._tackler_at(lane, column)
        if tackler is not None:
            self._tackle(tackler)
            return
        self.lane, self.column = lane, column
        self.ball += ahead
        self.gain += ahead
        self.events.append(("step",))
        if self.ball == self.target < 100 and not self.reached:
            self.reached = True
            self.events.append(("ten yards",))
        if self.ball >= 100:
            self._score(7, "touchdown")

    def kick(self):
        if not self.state_is(READY, LIVE):
            return
        if self.down != 4:
            self.events.append(("no kick",))
            return
        distance = self.rng.randint(1, 65)
        if distance >= 100 - self.ball:
            self._score(3, "field goal")
            return
        self.events.append(("punt", distance))
        self._new_possession(1 - self.team, 100 - self.ball - distance)
        self._play_over()

    # ---- time and the defense --------------------------------------------
    def update(self, seconds):
        if self.state != LIVE:
            return
        before = self.clock
        self.clock = max(
            0.0, self.clock - seconds * QUARTER_MINUTES / QUARTER_SECONDS)
        if int(before * 10) != int(self.clock * 10):
            self.events.append(("tick",))
        self.timer += seconds
        while (self.timer >= self.wait and self.state == LIVE
               and self.tacklers):
            self.timer -= self.wait
            self.wait = self._next_wait()
            self._move_a_tackler()

    def _next_wait(self):
        """The 1977 prototype waited 5 to 6 units, at random, between moves."""
        return self.move_delay * self.rng.uniform(5, 6) / 5.5

    def _move_a_tackler(self):
        """One random tackler takes a random step closer to the runner.

        This follows the designers' 1977 prototype: if a teammate is already
        in that spot, nobody moves this time. On the easier difficulties the
        step is sometimes in any direction that stays on the field.
        """
        i = self.rng.randrange(len(self.tacklers))
        lane, column = self.tacklers[i]
        steps = []
        if lane != self.lane:
            steps.append((lane + (1 if self.lane > lane else -1), column))
        if column != self.column:
            steps.append(
                (lane, column + (1 if self.column > column else -1)))
        if self.mistakes and self.rng.random() < self.mistakes:
            steps = [(row, col) for row, col in (
                (lane - 1, column), (lane + 1, column),
                (lane, column - 1), (lane, column + 1))
                if 0 <= row < LANES and 0 <= col < COLUMNS]
        spot = self.rng.choice(steps)
        if spot == (self.lane, self.column):
            self._tackle(i)
        elif self._tackler_at(*spot) is None:
            self.tacklers[i] = list(spot)

    # ---- how plays end ---------------------------------------------------
    def _tackle(self, tackler):
        lane, column = self.tacklers[tackler]
        if lane != self.lane:
            side = "from above" if lane < self.lane else "from below"
        elif (column - self.column) % COLUMNS == 1:
            side = "from the front"
        else:
            side = "from behind"
        self.tackled_by = tackler
        result = "tackle"
        if self.ball >= self.target:
            self._first_down()
            result = "first down"
        elif self.down == 4:
            self._new_possession(1 - self.team, 100 - self.ball)
            result = "turnover"
        else:
            self.down += 1
        self.events.append(("tackle", side, self.gain, result))
        self._play_over()

    def _score(self, points, kind):
        self.scores[self.team] += points
        self.events.append((kind, self.team))
        self._new_possession(1 - self.team, 20)
        self._play_over()

    def _play_over(self):
        self.state = DEAD
        if self.clock > 0:
            return
        if self.quarter == 4:
            self.state = OVER
            self.events.append(("game over",))
            return
        self.events.append(("quarter over", self.quarter))
        self.quarter += 1
        if self.quarter == 3:      # the visitors open the second half
            self._new_possession(1, 20)
