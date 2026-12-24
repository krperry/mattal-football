# LED Football

An accessible Python version of the 1977 Mattel Electronics Football
handheld. You can play it entirely by ear. It also draws the handheld, with
its red LED field and keys, for sighted players.

## Start

    uv run main.py

The first run installs what it needs.

It speaks through JAWS, NVDA or another running screen reader, and uses
Windows speech if there is none.

## Opening announcement

An announcer welcomes you each time the game starts and tells you the main
keys. Press any key to skip it. Press F4 or A to turn it off, so you do not
hear it again, or back on. The setting is remembered.

## What you hear

- A beep means a tackler is in your row, in front of you.
- High and fast means he is right next to you. Deep and slow means he is
  farther away.
- Silence means nobody is in front of you.

- A soft tick is the game clock running. A longer beep means you have made
  the first down.

"Learn the sounds" in the menu plays every sound with its name.

## Keys

- Right Arrow: Home runs one yard; Visitor backs up one yard
- Left Arrow: Visitor runs one yard; Home backs up one yard
- Up and Down Arrow: change rows
- Shift with an arrow: listen that way without moving
- S: status, and set up the next play
- C: score and time, and set up the next play
- K: kick, on fourth down only
- P: pause
- R: repeat the last message
- F1 or H: show and speak what to do now; press again for the full help page
- F2: also hear the rows beside you, one in each ear
- F4 or A: opening announcement on or off
- Escape: menu

Many laptops need Fn for the F keys, so the letters do the same jobs. You can
also click the menu and the keys drawn on the handheld.

## Choosing a game

Pro 1 is the regular speed and Pro 2 is 50 percent faster. The menu has each
one twice:

- **With sound indicators**, for blind and visually impaired players: beeps
  for the tacklers, extra sounds and speech.
- **Without them**, for players who can see the field: only the clock tick,
  whistles, first down beep and touchdown tune. There is no speech, except
  that F1 help still goes to a screen reader if one is running.

Practice has a slow defense and sound indicators. The menus always speak. The
score and what to press next always show under the handheld.

## How to get past the line

Three tacklers start in a wall across all three rows, so running straight
ahead gains only 2 yards. Move up and down first to pull the wall apart, then
run through a row that goes silent. Start with Practice: the original speed
is hard to play by ear.

## Rules from the original manual

- The field is 9 yards long and 3 rows high, with one runner and five
  tacklers. Running off the end brings you back to the start of the field.
- Four downs to go 10 yards. A touchdown is 7 points, a field goal is 3.
- Four quarters of 15 game minutes, each 2 1/2 real minutes. The clock runs
  only during a play.
- A kick goes 1 to 65 yards. The computer decides punt or field goal.
- Pro 2 defense is 50 percent faster than Pro 1. Practice is an addition
  with a much slower defense.
- Two players take turns on offense. The computer plays defense.

Manual: <https://archive.org/details/manuals-handheld-games-Mattel-Football>

## How close is it to the original?

- **Touchdown tune:** rebuilt from notes measured in a
  [recording of the real game](https://www.youtube.com/watch?v=h_bCTuFInao).
- **Whistle:** rebuilt from the frequencies Sean Riddle
  [captured from a real unit](https://www.seanriddle.com/footballproto.html).
- **Tacklers:** they line up as in that recording. They choose their moves
  the way the designers' 1977 prototype program does, described on the same
  page. This is new code, not a copy of the original program.
- **Speed:** Pro 1 is estimated from a few seconds of the recording.
- **Running backward:** the designers' prototype and the manual have only
  forward and sideways moves. We added it because players remember it.
- **Our own:** the tackler beeps, step, tick, first down, kick and sideline
  sounds, and the Practice level.

## Build the Windows installer

    pwsh -File build.ps1

This compiles the game with PyInstaller, runs a self-test on the result and
makes `dist/LEDFootballSetup-<version>.exe` with Inno Setup 6. It then
deletes older installers from `dist`. The installer needs no administrator
password, and players do not need Python. If Inno Setup is not in
`C:\tools\Inno Setup 6`, change the path in `build.ps1`.

## Files

- `game.py`: the rules, with no sound or graphics
- `sounds.py`: every sound, made from square waves
- `main.py`: keys, speech and sound playback
- `picture.py`: draws the handheld
- `assets/`: the help page and the recorded opening announcement
- `tests/`: run with `uv run pytest`

This is a fan-made game and is not connected with Mattel.
