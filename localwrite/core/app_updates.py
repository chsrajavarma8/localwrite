"""Optional check for a newer LocalWrite release on GitHub.

Runs only when the user has turned on "Check online for updates" (off by default).
The request carries no user text, settings or usage data - only a generic
User-Agent - and any failure is ignored. LocalWrite never downloads or installs
anything itself; it only shows a notice with a link to the release page.
"""
from __future__ import annotations

from dataclasses import dataclass

from localwrite import __releases_url__, __repo__
from localwrite.core.ollama_updates import is_newer, latest_github_release

RELEASES_API = f"https://api.github.com/repos/{__repo__}/releases/latest"
RELEASES_PAGE = f"{__releases_url__}/latest"


@dataclass(frozen=True)
class AppUpdate:
    installed: str
    latest: str
    url: str = RELEASES_PAGE


def check_app_update(installed: str, timeout: float = 5.0) -> AppUpdate | None:
    """Return update info if GitHub has a newer LocalWrite release than ``installed``."""
    latest = latest_github_release(RELEASES_API, timeout)
    if latest and is_newer(latest, installed):
        return AppUpdate(installed, latest)
    return None
