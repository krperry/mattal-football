"""Keeps the tests away from the player: from real settings, reports, the
internet, and windows that wait for an answer.

This file is the same in all the games. led-games has it in shared/.
"""
import os
import sys
import tempfile
from pathlib import Path

# Before anything of the game is loaded, as it looks for its folder then.
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="led-tests-")
os.environ["SDL_VIDEODRIVER"] = os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ.pop("LED_GAMES_PACK", None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest                                                  # noqa: E402

import dialog                                                  # noqa: E402
import together                                                # noqa: E402
import updates                                                 # noqa: E402


@pytest.fixture(autouse=True)
def nobody_there(request, monkeypatch):
    """Windows with buttons close at once, and nothing opens."""
    def offline(*_, **__):
        raise updates.Trouble("No internet in the tests.")
    monkeypatch.setattr(together, "open_file", lambda path: True)
    monkeypatch.setattr(together, "read", lambda path: True)
    monkeypatch.setattr(together.webbrowser, "open", lambda *_: True)
    if request.module.__name__.endswith("test_together"):
        return                           # it tests these two
    monkeypatch.setattr(updates, "get", offline)
    monkeypatch.setattr(dialog.Dialog, "run",
                        lambda self: self.buttons[-1])
