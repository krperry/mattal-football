# LED Football

An accessible Python version of the 1977 Mattel Electronics Football
handheld. You can play it entirely by ear, and it draws the red LED field
for sighted players.

## Start

    uv run main.py

The first run installs what it needs.

It speaks through JAWS, NVDA or another running screen reader, and uses
Windows speech if there is none.

## What you hear

- A beep means a tackler is in your row, in front of you.
- High and fast means he is right next to you. Deep and slow means he is
  farther away.
- Silence means nobody is in front of you.

"Learn the sounds" in the menu plays every sound with its name.

## Keys

- Right Arrow: run one yard when Home has the ball
- Left Arrow: run one yard when Visitor has the ball
- Up and Down Arrow: change rows
- Shift with Up or Down Arrow: listen to that row without moving
- S: status, and set up the next play
- C: score and time, and set up the next play
- K: kick, on fourth down only
- P: pause
- R: repeat the last message
- F2: also hear the rows beside you, one in each ear
- Escape: menu

## Rules from the original manual

- The field is 9 yards long and 3 rows high, with one runner and five
  tacklers. Running off the end brings you back to the start of the field.
- Four downs to go 10 yards. A touchdown is 7 points, a field goal is 3.
- Four quarters of 15 game minutes, each 2 1/2 real minutes. The clock runs
  only during a play.
- A kick goes 1 to 65 yards. The computer decides punt or field goal.
- Pro 2 defense is 50 percent faster than Pro 1. Practice is an addition
  that runs at half the speed of Pro 1.
- Two players take turns on offense. The computer plays defense.

Manual: <https://archive.org/details/manuals-handheld-games-Mattel-Football>

## What is measured and what is a guess

The touchdown tune is rebuilt from notes measured in a
[recording of the real game](https://www.youtube.com/watch?v=h_bCTuFInao).
The whistle, the step sound, the tacklers' starting spots and how they
choose their moves are approximations, not copies of the original program.

## Build the Windows installer

    pwsh -File build.ps1

This compiles the game with PyInstaller, runs a self-test on the result and
makes `dist/LEDFootballSetup-<version>.exe` with Inno Setup 6. The installer
needs no administrator password, and players do not need Python. If Inno
Setup is not in `C:\tools\Inno Setup 6`, change the path in `build.ps1`.

## Files

- `game.py`: the rules, with no sound or graphics
- `sounds.py`: every sound, made from square waves
- `main.py`: keys, speech, sound playback and the LED picture
- `tests/`: run with `uv run pytest`

This is a fan-made game and is not connected with Mattel.
