"""Looks for a newer version on GitHub, and gets it if the player says so.

Nothing here runs by itself. together.py calls it, and only after the player
asked for it or turned on "Look for updates at the start".

This file is the same in all the games. It is kept in led-games, and
share_gamepad.py there copies it.
"""
import hashlib
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

OWNER = "krperry"
API = "https://api.github.com/repos/{}/{}/releases{}"
OTHER_NAMES = {"led-football": "mattal-football"}
HEADERS = {"User-Agent": "LED-Games", "Accept": "application/vnd.github+json"}
SOME = 256 * 1024                        # bytes to get at a time
MOST = 400 * 1024 * 1024
FAILS = OSError, http.client.HTTPException


class Trouble(Exception):
    """Words for the player."""


@dataclass(frozen=True)
class Newer:
    version: str
    url: str
    size: int
    digest: str                          # sha256, in hexadecimal
    page: str


def order(version: str) -> tuple | None:
    """To compare versions. 1.5.0-beta.2 comes before 1.5.0."""
    found = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)(?:-beta\.(\d+))?", version)
    if not found:
        return None                      # such as the one for Android
    first = tuple(int(each) for each in found.groups()[:3])
    return *first, int(found[4]) if found[4] else 10 ** 6


def get(url: str, seconds: float = 15):
    if not url.startswith("https://"):
        raise Trouble("The address of the new version is not safe.")
    try:
        return urllib.request.urlopen(
            urllib.request.Request(url, headers=HEADERS), timeout=seconds)
    except urllib.error.HTTPError as error:
        if error.code in (403, 429):     # 60 in an hour are allowed
            raise Trouble("GitHub had too many questions from your internet "
                          "address. Try again in an hour.") from error
        raise Trouble("GitHub does not have it just now. Try again "
                      "later.") from error
    except (*FAILS, ValueError) as error:
        raise Trouble("GitHub could not be reached. Check the internet "
                      "connection, and try again.") from error


def repository(folder: str) -> str:
    return OTHER_NAMES.get(folder, folder)


def look(folder: str, version: str) -> Newer | None:
    """The newest version, if it is newer than this one.

    GitHub's own "latest" is never a beta. Only a beta looks at betas too.
    """
    mine = order(version)
    beta = "-" in version
    try:
        with get(API.format(OWNER, repository(folder),
                            "?per_page=30" if beta else "/latest")) as page:
            found = json.loads(page.read(8 * 1024 * 1024))
    except (*FAILS, ValueError) as error:
        raise Trouble("GitHub gave no useful answer. Try again "
                      "later.") from error
    best = None
    for release in found if isinstance(found, list) else [found]:
        newer = read_release(release, beta)
        if newer and mine and order(newer.version) > mine and (
                best is None or order(newer.version) > order(best.version)):
            best = newer
    return best


def read_release(release: dict, beta: bool) -> Newer | None:
    try:
        version = release["tag_name"].removeprefix("v")
        if order(version) is None or release.get("draft") \
                or ("-" in version and not beta):
            return None
        for asset in release["assets"]:
            digest = re.fullmatch(r"sha256:([0-9a-f]{64})",
                                  asset.get("digest") or "")
            if re.fullmatch(rf"LED\w+Setup-{re.escape(version)}\.exe",
                            asset["name"]) and digest and asset[
                    "browser_download_url"].startswith(
                    f"https://github.com/{OWNER}/"):
                return Newer(version, asset["browser_download_url"],
                             int(asset["size"]), digest[1],
                             str(release.get("html_url", "")))
    except (KeyError, TypeError, AttributeError, ValueError):
        pass
    return None


def download(newer: Newer, progress: Callable[[float], bool],
             place: Path | None = None) -> Path | None:
    """Get the installer. progress hears how much is done, from 0 to 1, and
    says whether to go on. Returns None if the player stopped it."""
    if not 0 < newer.size <= MOST:
        raise Trouble("The new version has a size that cannot be right.")
    folder = place or Path(tempfile.mkdtemp(prefix="led-update-"))
    path = folder / newer.url.rsplit("/", 1)[-1]
    check, done, stopped = hashlib.sha256(), 0, False
    try:
        with get(newer.url, 30) as source, open(path, "wb") as target:
            while part := source.read(SOME):
                done += len(part)
                if done > newer.size:
                    break
                check.update(part)
                target.write(part)
                stopped = not progress(done / newer.size)
                if stopped:
                    break
    except FAILS as error:
        path.unlink(missing_ok=True)
        raise Trouble("The download stopped. Try again later.") from error
    if stopped:
        path.unlink(missing_ok=True)
        return None
    if done != newer.size or check.hexdigest() != newer.digest:
        path.unlink(missing_ok=True)
        raise Trouble("The download is damaged, so it was not installed. "
                      "Try again.")
    return path


def can_install() -> bool:
    return sys.platform == "win32" and bool(getattr(sys, "frozen", False))


def install(path: Path) -> None:
    """Start the installer. It waits until this program has closed, and
    opens the new version."""
    try:
        subprocess.Popen(
            [str(path), "/SILENT", "/NORESTART", "/REOPEN=1",
             f"/WAITFOR={os.getpid()}"],
            env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
    except OSError as error:
        raise Trouble("Windows did not start the installer.") from error
