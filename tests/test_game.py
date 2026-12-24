import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
import sounds
from game import (COLUMNS, DEAD, DIFFICULTIES, FORMATION, LANES, LEVELS, LIVE,
                  OVER, READY, Game)


def new(**kw):
    return Game(rng=random.Random(1), **kw)


def clear_field(g):
    g.tacklers = []


def names(g):
    return [e[0] for e in g.events]


def test_opening_situation():
    g = new()
    assert (g.team, g.ball, g.down, g.to_go) == (0, 20, 1, 10)
    assert len(g.tacklers) == 5 and g.state == READY


def test_nothing_moves_until_first_key():
    g = new()
    before = [list(t) for t in g.tacklers]
    g.update(30)
    assert g.clock == 15 and g.tacklers == before


def test_tacklers_line_up_like_the_original():
    assert sorted(new().tacklers) == sorted(list(p) for p in FORMATION)


def test_blocked_tackler_means_nobody_moves():
    g = new()
    g.tacklers = [[1, 1], [1, 2]]
    g.rng.randrange = lambda n: 1
    g._move_a_tackler()
    assert g.tacklers == [[1, 1], [1, 2]]


def test_beep_on_crossing_ten_yards():
    g = new()
    clear_field(g)
    for _ in range(12):
        g.forward()
    assert names(g).count("ten yards") == 1
    assert names(g).index("ten yards") == 10


def test_distance_ahead_and_silence():
    g = new()
    g.tacklers = [[1, 3], [1, 6]]
    assert g.distance_ahead() == 3
    g.tacklers = [[0, 0], [2, 4]]
    assert g.distance_ahead() is None
    assert g.distance_ahead(0) == 0 and g.distance_ahead(2) == 4
    assert g.distance_ahead(3) is None


def test_distance_wraps_with_the_field():
    g = new()
    g.column, g.tacklers = 8, [[1, 0]]
    assert g.distance_ahead() == 1


def test_wrap_and_touchdown():
    g = new()
    clear_field(g)
    for _ in range(COLUMNS):
        g.forward()
    assert g.column == 0 and g.ball == 29
    for _ in range(71):
        g.forward()
    assert g.scores == [7, 0] and "touchdown" in names(g)
    assert g.state == DEAD and (g.team, g.ball, g.down) == (1, 20, 1)
    g.forward()
    assert g.ball == 20          # must press ST or SC first
    g.set_up()
    assert g.state == READY


def test_tackle_downs_first_down_turnover():
    g = new()
    g.tacklers = [[1, 5]]
    for _ in range(5):
        g.forward()
    assert g.events[-1] == ("tackle", "from the front", 4, "tackle")
    assert (g.down, g.to_go, g.ball) == (2, 6, 24)
    g.set_up()
    g.tacklers = [[1, 7]]
    for _ in range(7):
        g.forward()
    assert g.events[-1][3] == "first down" and (g.down, g.to_go) == (1, 10)
    for _ in range(4):
        g.set_up()
        g.tacklers = [[1, 1]]
        g.forward()
    assert g.events[-1][3] == "turnover"
    assert (g.team, g.ball) == (1, 70)


def test_sideline_does_not_start_play():
    g = new()
    g.lane = 0
    g.dodge(-1)
    assert names(g) == ["sideline"] and g.state == READY


def test_kick_only_on_fourth_down():
    g = new()
    g.kick()
    assert names(g) == ["no kick"] and g.state == READY
    g.down, g.ball = 4, 99
    g.kick()
    assert g.scores == [3, 0] and (g.team, g.ball) == (1, 20)


def test_punt():
    g = new()
    g.down = 4
    g.kick()
    kind, distance = g.events[-1]
    assert kind == "punt" and 1 <= distance <= 65
    assert (g.team, g.ball) == (1, 80 - distance)


def test_goal_to_go():
    g = new()
    g.ball = 93
    g._first_down()
    assert g.to_go is None


def test_quarter_is_150_seconds_and_game_ends():
    g = new()
    for quarter in range(1, 5):
        g.set_up()
        clear_field(g)
        g.dodge(1 if g.lane < 2 else -1)
        g.update(149)
        assert g.clock > 0 and g.state == LIVE
        g.update(2)
        g.tacklers = [[g.lane, 1]]
        g.forward()
        if quarter == 2:
            assert (g.team, g.ball, g.down) == (1, 20, 1)
    assert g.state == OVER and "game over" in names(g)


def test_pro_2_is_fifty_percent_faster():
    assert LEVELS["regular"] / LEVELS["50 percent faster"] == (
        pytest.approx(1.5))
    assert LEVELS["half"] == 2 * LEVELS["regular"]
    assert LEVELS["super fast"] == LEVELS["regular"] / 2


def steps_toward_the_runner(difficulty):
    """What share of 4000 steps by one tackler are toward the runner."""
    g = Game(rng=random.Random(5), difficulty=difficulty)
    closer = 0
    for _ in range(4000):
        g.tacklers = [[1, 5]]
        g.lane, g.column = 0, 2
        g._move_a_tackler()
        lane, column = g.tacklers[0]
        assert 0 <= lane < LANES and 0 <= column < COLUMNS
        closer += lane + abs(column - 2) < 4
    return closer / 4000


def test_difficulty_is_how_often_tacklers_step_the_wrong_way():
    # Half of the random steps are toward the runner by luck.
    assert steps_toward_the_runner("original") == 1
    assert steps_toward_the_runner("medium") == pytest.approx(0.875, abs=0.03)
    assert steps_toward_the_runner("easy") == pytest.approx(0.75, abs=0.03)


def test_waits_between_moves_are_uneven_like_the_prototype():
    g = new()
    waits = [g._next_wait() / g.move_delay for _ in range(2000)]
    assert min(waits) >= 5 / 5.5 and max(waits) <= 6 / 5.5
    assert sum(waits) / 2000 == pytest.approx(1, abs=0.01)


def test_pitch_is_higher_when_closer():
    p = [sounds.defender_pitch(d) for d in range(COLUMNS)]
    assert p == sorted(p, reverse=True) and p[-1] > 200


@pytest.mark.parametrize("seed", range(200))
def test_random_games_stay_legal(seed):
    r = random.Random(seed)
    g = Game("50 percent faster", random.Random(seed),
             random.Random(seed).choice(list(DIFFICULTIES)))
    for _ in range(100000):
        if g.state == OVER:
            break
        g.set_up()
        r.choice([g.forward, g.forward, lambda: g.dodge(1),
                  lambda: g.dodge(-1), g.back, g.kick])()
        g.update(0.25)
        spots = [tuple(t) for t in g.tacklers]
        assert len(set(spots)) == 5
        assert (g.lane, g.column) not in spots
        assert 1 <= g.ball <= 99 and 1 <= g.down <= 4
    assert g.state == OVER


def test_running_backward_needs_room():
    g = new()
    clear_field(g)
    g.back()
    assert names(g) == ["sideline"] and g.state == READY
    g.forward()
    g.forward()
    g.back()
    assert (g.column, g.ball, g.gain) == (1, 21, 1)
    g.tacklers = [[1, 0]]
    assert g.distance_behind() == 1
    g.back()
    assert g.events[-1] == ("tackle", "from behind", 1, "tackle")


def test_ten_yard_beep_sounds_once():
    g = new()
    clear_field(g)
    for _ in range(11):
        g.forward()
    g.back()
    g.back()
    g.forward()
    assert names(g).count("ten yards") == 1
