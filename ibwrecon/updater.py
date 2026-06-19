"""Best-effort auto-update check (v0.0.2).

The app is offline-first, so this module never blocks startup and never raises:
when there is no network (or no newer release) it simply returns None.  When a
newer release IS published on GitHub it returns the version, notes and the
direct installer download URL so the UI can offer it to the user.

The pure helpers (`parse_version`, `is_newer`, `parse_release_json`) are unit
tested; the single network call lives in `check_for_update`.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from dataclasses import dataclass
from typing import Optional

from . import GITHUB_REPO, __version__

_NUM_RE = re.compile(r"\d+")


@dataclass
class UpdateInfo:
    version: str             # normalised, e.g. "0.0.3"
    name: str                # release title
    notes: str               # release body / changelog
    html_url: str            # release page (fallback link)
    installer_url: Optional[str]  # direct .exe download, if a setup asset exists


def parse_version(value: str) -> tuple:
    """'v0.0.2' / '0.0.2' -> (0, 0, 2).  Non-numeric parts are ignored."""
    if not value:
        return (0,)
    parts = _NUM_RE.findall(str(value))
    return tuple(int(p) for p in parts) if parts else (0,)


def is_newer(latest: str, current: str) -> bool:
    """True if `latest` is a strictly higher version than `current`."""
    a, b = parse_version(latest), parse_version(current)
    n = max(len(a), len(b))
    a += (0,) * (n - len(a))
    b += (0,) * (n - len(b))
    return a > b


def update_repo() -> str:
    return os.environ.get("IBWRECON_UPDATE_REPO") or GITHUB_REPO


def parse_release_json(data: dict, current_version: str) -> Optional[UpdateInfo]:
    """Turn a GitHub 'latest release' payload into UpdateInfo, or None.

    Returns None for drafts/prereleases or when the release is not newer than
    the running version.
    """
    if not isinstance(data, dict):
        return None
    if data.get("draft") or data.get("prerelease"):
        return None
    tag = data.get("tag_name") or data.get("name")
    if not tag or not is_newer(tag, current_version):
        return None

    installer_url = None
    for asset in data.get("assets", []) or []:
        name = (asset.get("name") or "").lower()
        if name.endswith(".exe") and "setup" in name:
            installer_url = asset.get("browser_download_url")
            break

    norm = ".".join(str(n) for n in parse_version(tag))
    return UpdateInfo(
        version=norm,
        name=data.get("name") or str(tag),
        notes=data.get("body") or "",
        html_url=data.get("html_url") or "",
        installer_url=installer_url,
    )


def check_for_update(
    current_version: str = __version__,
    repo: Optional[str] = None,
    timeout: float = 4.0,
) -> Optional[UpdateInfo]:
    """Query GitHub for the latest release. Returns UpdateInfo or None.

    Never raises — any network/parse error yields None so the offline app is
    unaffected.
    """
    repo = repo or update_repo()
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"IBWReconApp/{current_version}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return parse_release_json(data, current_version)
    except Exception:
        return None
