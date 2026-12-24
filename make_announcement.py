"""Makes assets/welcome.wav, the opening announcement.

    uv run make_announcement.py                   Windows speech
    uv run make_announcement.py --voice take.wav --call shout.wav
                                                  your own recordings

The voice is mixed with stadium drums and a crowd, then a kickoff made of the
game's own sounds. All of them are made from arithmetic.
"""
import argparse
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

import sounds
from sounds import RATE

ROOT = Path(__file__).parent
WORDS = ("Welcome to LED Football! The 1977 handheld classic is back. Listen "
         "for the tacklers, find the gap, and run for the end zone.")
CALL = "Now, let's play football!"


def windows_speech(text, voice, rate):
    """Speak into a file with the speech that comes with Windows."""
    with tempfile.TemporaryDirectory() as folder:
        words, out = Path(folder) / "words.txt", Path(folder) / "voice.wav"
        words.write_text(text, encoding="utf-8")
        # Paths and the voice name go in as arguments, not as script text.
        script = Path(folder) / "speak.ps1"
        script.write_text(
            "param($Words, $Out, $Voice, $Rate)\n"
            "Add-Type -AssemblyName System.Speech\n"
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer\n"
            "$s.SelectVoice($Voice)\n$s.Rate = $Rate\n"
            "$s.SetOutputToWaveFile($Out)\n"
            "$s.Speak([IO.File]::ReadAllText($Words))\n$s.Dispose()\n")
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(script), str(words), str(out), voice, str(rate)],
            check=True)
        return read(out)


def read(path):
    """A 16-bit WAV file as a mono wave at our own rate."""
    with wave.open(str(path)) as file:
        if file.getsampwidth() != 2:
            raise SystemExit(f"{path} must be a 16-bit WAV file")
        data = np.frombuffer(file.readframes(file.getnframes()), "<i2")
        data = data.reshape(-1, file.getnchannels()).mean(axis=1) / 32768
        rate = file.getframerate()
    count = int(len(data) * RATE / rate)
    data = np.interp(np.arange(count) * rate / RATE, np.arange(len(data)),
                     data)
    loud = np.flatnonzero(np.abs(data) > 0.01)
    data = data[loud[0]:loud[-1] + 1]
    return data / np.abs(data).max()


def echo(voice):
    """The stadium loudspeakers answer from across the field."""
    out = np.append(voice, np.zeros(int(RATE * 0.6)))
    for delay, level in ((0.13, 0.22), (0.27, 0.11), (0.41, 0.05)):
        start = int(RATE * delay)
        out[start:start + len(voice)] += voice * level
    return out


def noise(seconds, smooth):
    """A hiss. Smoothing over more samples makes it duller."""
    count = int(RATE * seconds)
    hiss = np.random.default_rng(1977).uniform(-1, 1, count + smooth)
    return np.convolve(hiss, np.ones(smooth) / smooth ** 0.5, "valid")[:count]


def crowd(seconds):
    """A far-off murmur that swells at the end."""
    hiss = noise(seconds, 40)
    t = np.linspace(0, 1, len(hiss))
    sway = 1 + 0.3 * np.sin(2 * np.pi * 0.7 * t * seconds)
    return hiss * sway * (0.35 + 0.65 * np.clip((t - 0.7) / 0.2, 0, 1))


def drum(deep):
    """One beat of a marching band: a big bass drum or a crisp snare."""
    seconds = 0.3 if deep else 0.12
    t = np.arange(int(RATE * seconds)) / RATE
    if deep:
        beat = np.sin(2 * np.pi * (62 * t + 2.5 * (1 - np.exp(-t * 30))))
    else:
        beat = noise(seconds, 2) * 0.6 + 0.4 * np.sin(2 * np.pi * 190 * t)
    return beat * np.exp(-t * (12 if deep else 35))


def drums():
    """A short cadence of our own before the voice."""
    track = np.zeros(int(RATE * 1.6))
    for at, deep in ((0, True), (0.3, False), (0.45, False), (0.6, True),
                     (0.9, False), (1.0, False), (1.1, False), (1.2, True)):
        place(track, drum(deep), at, 0.9 if deep else 0.5)
    return track


def place(track, sound, seconds, level):
    start = int(RATE * seconds)
    end = min(len(track), start + len(sound))
    track[start:end] += sound[:end - start] * level


def build(speech, call):
    """Drums, the voice, the call, then a whistle, a kick and the charge."""
    speech, call = echo(speech), echo(call)
    speech_at = 1.5
    call_at = speech_at + len(speech) / RATE - 0.4
    whistle_at = call_at + len(call) / RATE - 0.4
    whistle, kick, charge = sounds.whistle(), sounds.kick(), sounds.charge()
    kick_at = whistle_at + len(whistle) / RATE + 0.15
    charge_at = kick_at + len(kick) / RATE + 0.15
    track = np.zeros(int(RATE * (charge_at + len(charge) / RATE + 0.7)))
    place(track, drums(), 0, 0.6)
    place(track, speech, speech_at, 0.75)
    place(track, call, call_at, 0.9)
    place(track, whistle, whistle_at, 0.4)
    place(track, kick, kick_at, 0.5)
    place(track, charge, charge_at, 0.5)
    track += crowd(len(track) / RATE + 0.01)[:len(track)] * 0.05
    fade = np.linspace(0, 1, int(RATE * 0.4))
    track[:len(fade)] *= np.minimum(1, fade * 20)    # keep the first beat
    track[-len(fade):] *= fade[::-1]
    return track / np.abs(track).max() * 0.85


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--voice", type=Path, help="a recording of the words "
                        "before the call, as a 16-bit WAV file")
    parser.add_argument("--call", type=Path,
                        help="a recording of the call")
    parser.add_argument("--speaker", default="Microsoft David Desktop",
                        help="the Windows voice to use")
    parser.add_argument("--rate", type=int, default=1,
                        help="how fast Windows speaks, from -10 to 10")
    parser.add_argument("--out", type=Path,
                        default=ROOT / "assets" / "welcome.wav")
    options = parser.parse_args()
    speech = (read(options.voice) if options.voice else
              windows_speech(WORDS, options.speaker, options.rate))
    shout = (read(options.call) if options.call else
             windows_speech(CALL, options.speaker, options.rate - 1))
    track = build(speech, shout)
    options.out.parent.mkdir(exist_ok=True)
    with wave.open(str(options.out), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((track * 32767).astype("<i2").tobytes())
    print(f"{options.out}: {len(track) / RATE:.1f} seconds")


if __name__ == "__main__":
    main()
