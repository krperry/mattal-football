# Changelog

The version is in `main.py` and `pyproject.toml`, and a test checks that they
match. Changes before 1.9.0 are in the Git history.

## 1.12.0, 30 December 2026

- Works with a game controller, in the menus and in the games. The part Game
  controller in the help tells what each button does, and so does Controller
  buttons in the Help menu. The keyboard works as before.
- The controller vibrates with what happens in a game. Controller vibration,
  in Settings, turns that off.

## 1.11.0, 29 December 2026

- Settings has a new line, Game sounds. Three kinds of sound can now each be
  on or off: the opening announcement, the sounds for blind players, and the
  game sounds. Turning one off never changes the other two.
- The opening announcement fits everybody. It no longer talks about listening.

## 1.10.0, 24 December 2026

- A new opening announcement, with stadium drums, a crowd and a kickoff
- The script that makes it
- Pressing Enter, Space, Right Arrow or Escape during the opening announcement
  now only skips it, and then the main menu speaks. Before, Enter also chose
  the first line of a menu that you had not heard.

## 1.9.0, 24 December 2026

The first release on GitHub.

- The 1977 handheld football game, played by ear, by sight, or both
- Sounds for the tacklers, the clock, first downs, tackles and touchdowns
- Speech through JAWS, NVDA, other screen readers or Windows
- A drawing of the handheld with its red lights and keys
- Four speeds, from half speed for learning to super fast
- Three difficulty levels: easy, medium and original
- Lessons for the sounds, and full help
- A Windows installer
