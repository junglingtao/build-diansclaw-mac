"""Curated Rich startup banner pieces for DiansClaw."""

from __future__ import annotations

from rich.console import Console


DIANSCLAW_STARTUP_ART = r"""
██████╗  ██╗  █████╗  ███╗   ██╗ ███████╗  ██████╗ ██╗       █████╗  ██╗    ██╗
██╔══██╗ ██║ ██╔══██╗ ████╗  ██║ ██╔════╝ ██╔════╝ ██║      ██╔══██╗ ██║    ██║
██║  ██║ ██║ ███████║ ██╔██╗ ██║ ███████╗ ██║      ██║      ███████║ ██║ █╗ ██║
██║  ██║ ██║ ██╔══██║ ██║╚██╗██║ ╚════██║ ██║      ██║      ██╔══██║ ██║███╗██║
██████╔╝ ██║ ██║  ██║ ██║ ╚████║ ███████║ ╚██████╗ ███████╗ ██║  ██║ ╚███╔███╔╝
╚═════╝  ╚═╝ ╚═╝  ╚═╝ ╚═╝  ╚═══╝ ╚══════╝  ╚═════╝ ╚══════╝ ╚═╝  ╚═╝  ╚══╝╚══╝ 
                         D i a n s C l a w
"""


def print_diansclaw_startup_art(console: Console) -> None:
    """Print the DiansClaw ASCII art used during gateway startup."""
    console.print(DIANSCLAW_STARTUP_ART, style="bold magenta")
