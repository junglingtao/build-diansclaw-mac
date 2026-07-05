"""Configuration loading utilities for DiansClaw.

Policy:
- Prefer an explicit config path when provided.
- Otherwise prefer a local project/bundle config.json beside the current
  DiansClaw source tree or packaged executable.
- Fall back to the user's home profile under ``~/.diansclaw/`` only when no
  local project/bundle context is detected.

Unlike the original upstream layout, the DiansClaw fork does **not** mirror
config bundles back into a second root. The active config root is the single
source of truth so source-tree runs and packaged runs stay self-contained.
"""

from __future__ import annotations

import json
from pathlib import Path

from DiansClaw.config.schema import Config, ProviderConfig


_HOME_CONFIG_PATH = Path.home() / ".diansclaw" / "config.json"

# Global variable to store current config path (for multi-instance support)
_current_config_path: Path | None = None


def _source_tree_root() -> Path | None:
    """Return the unpacked DiansClaw project root when available.

    ``loader.py`` lives at ``<root>/DiansClaw/config/loader.py`` in the source
    tree, so walking two parents up lands at the project root. For wheel-style
    installs this may instead point inside site-packages; callers should pair
    this with :func:`_looks_like_project_root`.
    """
    try:
        return Path(__file__).resolve().parents[2]
    except Exception:
        return None


def _bundle_root() -> Path | None:
    """Return the packaged app root when running from a bundled executable."""
    raw = __import__('os').environ.get("DIANSCLAW_BUNDLE_DIR")
    return Path(raw).resolve() if raw else None


def _looks_like_project_root(path: Path) -> bool:
    """Heuristic: does *path* look like a DiansClaw project root?"""
    return (
        (path / "DiansClaw").is_dir()
        and (path / "pyproject.toml").exists()
        and (path / "resources").is_dir()
    )


def _default_local_root() -> Path | None:
    """Return the preferred self-contained root for this runtime.

    Order:
    1. Packaged bundle directory (for end users unpacking anywhere)
    2. Source-tree project root (for editable/dev usage)
    3. Current working directory if it looks like a DiansClaw project root
    4. ``None`` (caller should fall back to ``~/.diansclaw``)
    """
    bundle = _bundle_root()
    if bundle is not None:
        return bundle

    source_root = _source_tree_root()
    if source_root is not None and _looks_like_project_root(source_root):
        return source_root

    cwd = Path.cwd().resolve()
    if _looks_like_project_root(cwd):
        return cwd

    return None


def default_local_config_path() -> Path | None:
    """Return the preferred local ``config.json`` path, if any."""
    root = _default_local_root()
    return root / "config.json" if root is not None else None


def set_config_path(path: Path) -> None:
    """Set the current config path (used to derive data directory)."""
    global _current_config_path
    _current_config_path = path.resolve()


def get_config_path() -> Path:
    """Get the active configuration file path.

    Resolution order:
    1. Explicit runtime override via :func:`set_config_path`
    2. Local project/bundle ``config.json``
    3. User home ``~/.diansclaw/config.json``
    """
    if _current_config_path:
        return _current_config_path

    local = default_local_config_path()
    if local is not None:
        return local

    return _HOME_CONFIG_PATH


def _get_providers_path(config_path: Path) -> Path:
    return config_path.parent / "providers.json"


def _get_channels_path(config_path: Path) -> Path:
    return config_path.parent / "channels.json"


def _get_tools_path(config_path: Path) -> Path:
    return config_path.parent / "tools.json"


def _all_config_paths(config_path: Path) -> list[Path]:
    return [
        config_path,
        _get_providers_path(config_path),
        _get_channels_path(config_path),
        _get_tools_path(config_path),
    ]


def _write_config_bundle(config: Config, config_path: Path) -> None:
    config_path.parent.mkdir(parents=True, exist_ok=True)
    data = config.model_dump(by_alias=True)

    for key, sidecar_path in (
        ("providers", _get_providers_path(config_path)),
        ("channels", _get_channels_path(config_path)),
        ("tools", _get_tools_path(config_path)),
    ):
        section_data = data.pop(key, {})
        with open(sidecar_path, "w", encoding="utf-8") as f:
            json.dump(section_data, f, indent=2, ensure_ascii=False)

    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def create_default_configs(config_path: Path | None = None) -> list[Path]:
    """Ensure the full config bundle exists on disk.

    Missing files are materialized from the currently loaded configuration.
    """
    path = (config_path or get_config_path()).resolve()
    paths = _all_config_paths(path)

    missing = [p for p in paths if not p.exists()]
    if not missing:
        return []

    cfg = load_config(path)
    save_config(cfg, path)
    return missing


def load_config(config_path: Path | None = None) -> Config:
    """Load configuration from disk or fall back to schema defaults."""
    path = (config_path or get_config_path()).resolve()

    if path.exists():
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            data = _migrate_config(data)

            for key, sidecar_path in (
                ("providers", _get_providers_path(path)),
                ("channels", _get_channels_path(path)),
                ("tools", _get_tools_path(path)),
            ):
                if sidecar_path.exists():
                    try:
                        with open(sidecar_path, encoding="utf-8") as f:
                            data[key] = json.load(f)
                    except (json.JSONDecodeError, ValueError) as e:
                        print(f"Warning: Failed to load {key} from {sidecar_path}: {e}")

            return Config.model_validate(data)
        except (json.JSONDecodeError, ValueError) as e:
            print(f"Warning: Failed to load config from {path}: {e}")
            print("Using default configuration.")

    return Config()


def save_config(config: Config, config_path: Path | None = None) -> None:
    """Save the full config bundle to a single active root."""
    path = (config_path or get_config_path()).resolve()
    _write_config_bundle(config, path)


def prompt_configs(config_path: Path | None = None) -> Config:
    """Interactively prompt the user for essential configuration keys."""
    from rich.console import Console
    from rich.prompt import Prompt

    console = Console()
    path = (config_path or get_config_path()).resolve()

    create_default_configs(path)
    cfg = load_config(path)

    console.rule("[bold magenta]· DiansClaw 配置向导 ·[/bold magenta]")
    console.print("[dim]按 Enter 保留当前值。[/dim]\n")

    console.print("[bold]OpenAI 服务设置[/bold]")
    openai = cfg.providers.openai

    previous_base = openai.api_base
    new_base = Prompt.ask(
        "  openai_base_url",
        default=openai.api_base or "",
        show_default=bool(openai.api_base),
    ).strip()
    openai.api_base = new_base or None

    if openai.api_base != previous_base or not openai.recommended_models:
        inferred = ProviderConfig.infer_models(openai.api_base)
        if inferred:
            openai.recommended_models = inferred
            cfg.agents.defaults.model = inferred[0]

    current_key = openai.api_key
    new_key = Prompt.ask(
        "  openai_api_key",
        default=current_key,
        show_default=bool(current_key),
    )
    if new_key and new_key != current_key:
        openai.api_key = new_key.strip()

    new_model = Prompt.ask("  model", default=cfg.agents.defaults.model).strip()
    if new_model:
        cfg.agents.defaults.model = new_model

    console.print("\n[bold]界面语言[/bold]")
    new_locale = Prompt.ask(
        "  locale",
        choices=["en", "cn"],
        default=cfg.agents.defaults.template_locale,
    )
    cfg.agents.defaults.template_locale = new_locale  # type: ignore[assignment]

    save_config(cfg, path)
    console.print(f"\n[green]✓[/green] 配置已保存到 [cyan]{path}[/cyan]。")
    console.rule("[dim]· 配置完成，继续启动 ·[/dim]")

    return cfg


def _migrate_config(data: dict) -> dict:
    """Migrate old config formats to current."""
    tools = data.get("tools", {})
    exec_cfg = tools.get("exec", {})
    if "restrictToWorkspace" in exec_cfg and "restrictToWorkspace" not in tools:
        tools["restrictToWorkspace"] = exec_cfg.pop("restrictToWorkspace")
    return data
