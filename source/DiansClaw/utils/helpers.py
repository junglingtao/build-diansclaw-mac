"""Utility functions for DiansClaw."""

import base64
import mimetypes
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path


def detect_image_mime(data: bytes) -> str | None:
    """Detect image MIME type from magic bytes, ignoring file extension."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


@lru_cache(maxsize=256)
def _cached_media_payload(path_str: str, stat_key: tuple[int, int, int]) -> tuple[str | None, str | None, str | None]:
    """Return cached media payload data keyed by path + file stat.

    Returns ``(mime, data_url, file_uri)`` where image files prefer ``data_url``
    and non-image files fall back to ``file_uri``.
    """
    del stat_key
    path = Path(path_str)
    raw = path.read_bytes()
    mime = detect_image_mime(raw) or mimetypes.guess_type(path.name)[0]
    if mime and mime.startswith("image/"):
        b64 = base64.b64encode(raw).decode()
        return mime, f"data:{mime};base64,{b64}", None
    return mime, None, path.resolve().as_uri()


def get_cached_media_payload(path: str | Path) -> tuple[str | None, str | None, str | None]:
    """Return a stable media payload for prompt construction.

    Cache invalidates automatically when file size or modification time changes.
    """
    p = Path(path)
    stat = p.stat()
    stat_key = (stat.st_size, getattr(stat, "st_mtime_ns", 0), getattr(stat, "st_ctime_ns", 0))
    return _cached_media_payload(str(p.resolve()), stat_key)


def ensure_dir(path: Path) -> Path:
    """Ensure directory exists, return it."""
    path.mkdir(parents=True, exist_ok=True)
    return path


def timestamp() -> str:
    """Current ISO timestamp."""
    return datetime.now().isoformat()


_UNSAFE_CHARS = re.compile(r'[<>:"/\\|?*]')

def safe_filename(name: str) -> str:
    """Replace unsafe path characters with underscores."""
    return _UNSAFE_CHARS.sub("_", name).strip()


def split_message(content: str, max_len: int = 2000) -> list[str]:
    """
    Split content into chunks within max_len, preferring line breaks.

    Args:
        content: The text content to split.
        max_len: Maximum length per chunk (default 2000 for Discord compatibility).

    Returns:
        List of message chunks, each within max_len.
    """
    if not content:
        return []
    if len(content) <= max_len:
        return [content]
    chunks: list[str] = []
    while content:
        if len(content) <= max_len:
            chunks.append(content)
            break
        cut = content[:max_len]
        # Try to break at newline first, then space, then hard break
        pos = cut.rfind('\n')
        if pos <= 0:
            pos = cut.rfind(' ')
        if pos <= 0:
            pos = max_len
        chunks.append(content[:pos])
        content = content[pos:].lstrip()
    return chunks


def sync_workspace_templates(
    workspace: Path, silent: bool = False, template_locale: str = "en"
) -> list[str]:
    """Sync bundled templates to workspace. Only creates missing files.

    Templates live under ``DiansClaw/templates/<locale>/`` (e.g. ``en``, ``cn``).
    Unknown or missing locales fall back to ``en``.
    """
    from importlib.resources import files as pkg_files
    try:
        tpl = pkg_files("DiansClaw") / "templates"
    except Exception:
        return []
    if not tpl.is_dir():
        return []

    locale_dir = tpl / template_locale
    if not locale_dir.is_dir():
        locale_dir = tpl / "en"
    if not locale_dir.is_dir():
        return []

    added: list[str] = []

    def _write(src, dest: Path):
        if dest.exists():
            return
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(src.read_text(encoding="utf-8") if src else "", encoding="utf-8")
        added.append(str(dest.relative_to(workspace)))

    for item in locale_dir.iterdir():
        if item.is_file() and item.name.endswith(".md"):
            _write(item, workspace / item.name)
    mem_tpl = locale_dir / "memory" / "MEMORY.md"
    if mem_tpl.is_file():
        _write(mem_tpl, workspace / "memory" / "MEMORY.md")
    _write(None, workspace / "memory" / "HISTORY.md")
    (workspace / "skills").mkdir(exist_ok=True)
    (workspace / "desktop").mkdir(exist_ok=True)
    (workspace / "tmp").mkdir(exist_ok=True)

    if added and not silent:
        from rich.console import Console
        for name in added:
            Console().print(f"  [dim]Created {name}[/dim]")
    return added
