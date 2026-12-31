# LED Football

An accessible Python version of the 1977 Mattel Electronics Football
handheld. You can play it entirely by ear. It also draws the handheld, with
its red LED field and keys, for sighted players.

## Start

On Windows, download the installer from the
[latest release](https://github.com/krperry/mattal-football/releases/latest)
and run it. You do not need Python or an administrator password. The installer
is not signed, so Windows may warn about it.

To run from the source code instead, install
[uv](https://docs.astral.sh/uv/) and use:

    uv run main.py

It speaks through JAWS, NVDA or another running screen reader, and uses
Windows speech if there is none.

## Opening announcement

An announcer welcomes you each time the game starts. Press any key to skip
it. To turn it off or back on, choose Settings in the main menu. Its words are
in `make_announcement.py`, which made `assets/welcome.wav`:

    uv run make_announcement.py

That uses Windows speech. To use a better voice, record the words and the last
line as two 16-bit WAV files:

    uv run make_announcement.py --voice words.wav --call shout.wav

The drums, crowd and kickoff are made by the script.

## What you hear

- A beep means a tackler is in your row, in front of you.
- High and fast means he is right next to you. Deep and slow means he is
  farther away.
- Silence means nobody is in front of you.
- A soft tick is the game clock running. A longer beep means you have made
  the first down.
- A low thud means you are at the sideline or have no room to back up.
- One whistle means you were tackled. Two mean the other team gets the ball.

"Learn the sounds" in the Help menu plays every sound with its name.

## Keys

- Right Arrow: Home runs one yard; Visitor backs up one yard
- Left Arrow: Visitor runs one yard; Home backs up one yard
- Up and Down Arrow: change rows
- Shift with an arrow: listen that way without moving
- S: status, and set up the next play
- C: score and time, and set up the next play
- K: kick, on fourth down only
- F: pause (freeze), and go on
- R, or Grave (`), the key above Tab: repeat the last message
- F1 or H: show and speak what to do now; press again for the full help page
- F2: also hear the rows beside you, one in each ear
- Escape: menu
- In the menus, Right Arrow: choose, like Enter
- In the menus, Left Arrow: go back

Shift with an arrow and F2 work only when the sounds for blind players are on.
Many laptops need Fn for the F keys, so H does the same as F1. You can also
click the menu and the keys drawn on the handheld.

## The menu

- **Play:** start a game
- **Settings:** the game remembers your choices.
  - Speed: how often the tacklers move. Choose half, regular, 50 percent
    faster or super fast. It starts on regular.
  - Difficulty: how well the tacklers move. Choose easy, medium or original.
    It starts on original.
  - Opening announcement: on or off. It starts on.
  - Sounds for blind players: on or off. It starts on.
  - Game sounds: on or off. It starts on.
- **Help:** learn the sounds, how to play, and about, which gives the version

Players who can see the field can turn off the sounds for blind players. A
game then has only the clock tick, whistles, first down beep and touchdown
tune. Those are the game sounds, and they can be off too. Turning off one of
the opening announcement, the sounds for blind players and the game sounds
never changes the other two.

Without the sounds for blind players there is no speech, unless a screen
reader is running, which still reads the menus and help. The score and what to
press next always show under the handheld.

## Game controller

You can play with a game controller, but you never need one. Turn on Game
controllers in Settings, and it works as soon as you connect it. The names are
those of an Xbox controller. On a PlayStation controller, A is Cross, B is
Circle, X is Square and Y is Triangle.

### In the game

| Control | What it does |
| --- | --- |
| Directional pad or left stick, right | Home: run one yard. Visitor: run one yard backward, if there is room. |
| Directional pad or left stick, left | Visitor: run one yard. Home: run one yard backward, if there is room. |
| Directional pad or left stick, up and down | Change rows. |
| A or Right trigger | Run one yard ahead. After a play: the next play. After the game: go on. |
| B | Score and time left. Sets up the next play. |
| X | Kick, on fourth down only. |
| Y | Also hear the rows beside you, one in each ear. |
| Left bumper | Hold it and press an arrow to listen that way. |
| Right bumper | Status: down, field position and yards to go. Sets up the next play. |
| Right stick, up and down | Choose one of these, and press the stick to do it: Go back to the menu. |

### In every game

| Control | What it does |
| --- | --- |
| Start | Pause, or go on. |
| Back | What to do now. Press it again for the full help page. |
| Press the left stick | The last message again. |

### In the menus

| Control | What it does |
| --- | --- |
| Directional pad or left stick | Up and down choose a line. Hold it to go on. Left goes back. |
| A | Choose the line. |
| B | Go back. |
| X | The last message again. |
| Left and right bumper | The first and the last line. |
| Back | Help. |

The controller vibrates with what happens in the game, if it can. Controller
vibration, in Settings, turns that on or off.

## Updates and problem reports

If you installed this game by itself, it can look for a new version. Choose
Check for updates in the main menu. If there is one, you hear its number, and
you decide whether to install it. Your scores and settings stay. The game
looks by itself only if you turn on Look for updates at the start, in
Settings. Then it asks GitHub, where the game is published, and tells it
nothing about you.

If the game stops with an error or does not answer any more, it writes a
report. The next time you open the game, it asks what to do with it. You can
also choose Send a problem report in the Help menu. You can read the report,
save a copy, write an email with it, or delete it. Nothing is ever sent until
you send the email yourself.

The report tells what went wrong in the game, and the versions of the game, of
Windows and of your screen reader. Your name, your files and other personal
information are not in it. Open the log folder shows where the reports are.
Only the last five are kept.

If you play this game in LED Games, the lines for updates and reports are in
the Settings of LED Games instead. Game controllers, Controller vibration,
Sounds for blind players and the Opening announcement follow the Settings of
LED Games there, until you change one of them in this game.

## How to get past the line

Three tacklers start in a wall across all three rows, so running straight
ahead gains only 2 yards. Move up and down first to pull the wall apart, then
run through a row that goes silent.

## Rules from the original manual

- The field is 9 yards long and 3 rows high, with one runner and five
  tacklers. Running off the end brings you back to the start of the field.
- Four downs to go 10 yards. A touchdown is 7 points, a field goal is 3.
- Four quarters of 15 game minutes, each 2 1/2 real minutes. The clock runs
  only during a play.
- A kick goes 1 to 65 yards. The computer decides punt or field goal.
- The regular speed is the original Pro 1, and 50 percent faster is Pro 2.
  Half speed and super fast, which is twice the regular speed, are additions.
- Two players take turns on offense. The computer plays defense.

Manual: <https://archive.org/details/manuals-handheld-games-Mattel-Football>

## How close is it to the original?

- **Touchdown tune:** rebuilt from notes measured in a
  [recording of the real game](https://www.youtube.com/watch?v=h_bCTuFInao).
- **Whistle:** rebuilt from the frequencies Sean Riddle
  [captured from a real unit](https://www.seanriddle.com/footballproto.html).
- **Tacklers:** they line up as in that recording. They choose their moves
  the way the designers' 1977 prototype program does, described on the same
  page. The time between moves is slightly uneven, as it was there. The game
  that was sold may differ. This is new code, not a copy of the original
  program.
- **Difficulty:** original keeps those rules, where every step is toward the
  runner. Our addition is that about a quarter of the steps go any way at all
  on medium, and about half on easy.
- **Speed:** Regular is estimated from a few seconds of the recording.
- **Running backward:** the designers' prototype and the manual have only
  forward and sideways moves. We added it because players remember it.
- **Our own:** the tackler beeps, step, tick, first down, kick and sideline
  sounds.

## Build the Windows installer

    pwsh -File build.ps1

This compiles the game with PyInstaller, runs a self-test on the result and
makes `dist/LEDFootballSetup-<version>.exe` with Inno Setup 6. It then
deletes older installers from `dist`. The installer needs no administrator
password, and players do not need Python. If Inno Setup is not in
`C:\tools\Inno Setup 6`, change the path in `build.ps1`.

## Make a release

1. Set the new version in `main.py` and `pyproject.toml`.
2. Add a part for it to the top of `CHANGELOG.md`.
3. Commit and push to `main`.
4. Run `pwsh -File release.ps1`.

This runs the tests, builds the installer as above, and publishes it on
GitHub with the changelog's part as the notes. Older installers are deleted
from `dist`. Older releases stay on GitHub, and the link to the latest release
always leads to the newest. You need the
[GitHub command line](https://cli.github.com/).

## Files

- `game.py`: the rules, with no sound or graphics
- `sounds.py`: every sound, made from square waves
- `gamepad.py` and `gamepad_keys.py`: game controllers, the same in all LED
  games
- `main.py`: keys, speech and sound playback
- `picture.py`: draws the handheld
- `make_announcement.py`: makes the opening announcement
- `assets/`: the help page and the opening announcement
- `tests/`: run with `uv run pytest`

This is a fan-made game and is not connected with Mattel.
