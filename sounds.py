"""All the game's sounds, built from square waves like the one-bit original."""
import numpy as np

RATE = 44100

# The "charge" call measured from a recording of a real 1977 unit
# (youtube.com/watch?v=h_bCTuFInao, about 39.7 to 40.9 seconds in):
# six square-wave notes. (frequency in Hz, length in seconds)
CHARGE = ((645, 0.24), (889, 0.22), (1050, 0.18),
          (1279, 0.20), (1050, 0.18), (1279, 0.21))


def tone(frequency, seconds, volume=0.5, fade=0.003):
    """A square wave made of odd harmonics, so high notes stay clean."""
    t = np.arange(int(RATE * seconds)) / RATE
    wave = np.zeros_like(t)
    for n in range(1, 40, 2):
        if frequency * n > 12000:
            break
        wave += np.sin(2 * np.pi * frequency * n * t) / n
    ramp = max(1, int(RATE * fade))
    envelope = np.ones_like(t)
    envelope[:ramp] = np.linspace(0, 1, ramp)
    envelope[-ramp:] = np.linspace(1, 0, ramp)
    return wave * envelope * volume


def silence(seconds):
    return np.zeros(int(RATE * seconds))


def charge():
    return np.concatenate([tone(f, s) for f, s in CHARGE])


# The whistle as Sean Riddle captured it from a real unit's speaker
# (seanriddle.com/footballproto.html): (frequency in Hz, cycles).
WHISTLE = ((2088, 96), (2485, 96)) + ((3066, 64), (2485, 48)) * 8
# That unit ran faster than the one the tune was measured from. Slow the
# whistle to match, so all the sounds belong to one machine.
UNIT_SPEED = 1279 / 1400


def whistle():
    return np.concatenate([tone(f * UNIT_SPEED, cycles / (f * UNIT_SPEED),
                                0.35, 0.001) for f, cycles in WHISTLE])


def double_whistle():
    return np.concatenate([whistle(), silence(0.05), whistle()])


def defender_pitch(distance):
    """High when a tackler is next to you, deeper as he gets farther away."""
    return 1400 * 2 ** (-(distance - 1) / 3)


def defender(distance):
    return tone(defender_pitch(distance), 0.07, 0.4)


def step():
    return tone(110, 0.018, 0.35, 0.002)


def tick():
    """The game clock, heard only while a play is running."""
    return tone(90, 0.008, 0.2, 0.001)


def ten_yards():
    """Crossing the first down mark."""
    return tone(800, 0.25, 0.4)


def sideline():
    return tone(65, 0.12, 0.6)


def clear():
    return tone(180, 0.012, 0.15, 0.002)


def kick():
    sweep = [tone(f, 0.02, 0.4, 0.001) for f in range(300, 1200, 90)]
    return np.concatenate(sweep)


def to_pcm(wave):
    """Mono float wave to the 16-bit stereo array pygame wants."""
    mono = (np.clip(wave, -1, 1) * 32000).astype(np.int16)
    return np.column_stack((mono, mono)).copy(order="C")
