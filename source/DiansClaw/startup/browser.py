"""Helpers for opening the DiansClaw web UI in the user's default browser.

Kept under :mod:`DiansClaw.startup` so ``__main__`` only has to wire the call
into the post-startup banner, while the URL-resolution and platform-specific
``webbrowser`` quirks live in one place.
"""

from __future__ import annotations

import webbrowser

from rich.console import Console

from DiansClaw.config.schema import Config

console = Console()


def diansclaw_url(cfg: Config) -> str | None:
    """Return the user-facing DiansClaw URL, or ``None`` when disabled.

    ``0.0.0.0`` / ``::`` bind addresses are rewritten to ``127.0.0.1`` because
    they aren't routable from a browser.
    """
    nc = cfg.channels.diansclaw
    if not nc.enabled:
        return None
    host = nc.host
    if host in ("0.0.0.0", "::", ""):
        host = "127.0.0.1"
    return f"http://{host}:{nc.port}"


def open_diansclaw_browser(cfg: Config) -> None:
    """Best-effort open the DiansClaw front-end in the default browser."""
    url = diansclaw_url(cfg)
    if not url:
        return
    try:
        if webbrowser.open(url, new=2):
            console.print(
                f"  [dim]已在浏览器中打开 DiansClaw：{url}[/dim]"
            )
        else:
            console.print(
                "  [dim]浏览器未能自动打开，请手动访问 "
                f"[cyan]{url}[/cyan][/dim]"
            )
    except Exception as exc:  # pragma: no cover - depends on host browser
        console.print(
            f"[yellow]浏览器未能自动打开 ({exc})，请手动访问 {url}[/yellow]"
        )
