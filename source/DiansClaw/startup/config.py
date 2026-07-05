"""Runtime config bootstrap for DiansClaw.

Resolves the active config file path, creates default sidecar files on first
launch, and prompts the user for any required gateway settings that have not
been provided yet.
"""

from __future__ import annotations

import sys
from pathlib import Path

from rich.console import Console

from DiansClaw.config.schema import Config

console = Console()


def _effective_provider(config: Config):
    active = config.providers.active_preset
    if active and active in config.providers.presets:
        return config.providers.presets[active]
    return config.providers.openai


def missing_gateway_config_keys(config: Config) -> list[str]:
    missing: list[str] = []
    p = _effective_provider(config)

    if not (p.api_base or "").strip():
        missing.append("openai_base_url")
    if not p.api_key.strip():
        missing.append("openai_api_key")
    if not config.agents.defaults.model.strip():
        missing.append("model")

    return missing


def _apply_local_runtime_defaults(cfg: Config, config_path: Path, workspace: str | None) -> None:
    """When using a local project/bundle config, lock defaults to that root."""
    import os as _os
    root = config_path.parent.resolve()

    # Explicit CLI workspace still wins.
    # macOS .app bundle: prefer the env-var workspace (always writable)
    if workspace:
        cfg.agents.defaults.workspace = workspace
    elif _os.environ.get("DIANSCLAW_WORKSPACE"):
        cfg.agents.defaults.workspace = _os.environ["DIANSCLAW_WORKSPACE"]
    else:
        cfg.agents.defaults.workspace = str((root / "workspace").as_posix())

    # Keep browser/profile state co-located with the unpacked project/bundle.
    cfg.tools.web.user_data_dir = str((root / "browser_data").as_posix())
    cfg.tools.exec.profile_files = [
        ".profile",
        str((root / ".profile").as_posix()),
    ]


def load_runtime_config(
    config_path_str: str | None = None,
    workspace: str | None = None,
) -> Config:
    """Load config and optionally override the active workspace.

    Resolution policy:
    - If ``config_path_str`` is provided, use it.
    - Otherwise prefer a local project/bundle ``config.json`` via
      :func:`DiansClaw.config.loader.get_config_path`.
    - If no local root exists, fall back to ``~/.diansclaw/``.
    """
    from DiansClaw.config.loader import (
        create_default_configs,
        get_config_path,
        prompt_configs,
        save_config,
        set_config_path,
    )
    from DiansClaw.config.manager import get_global_config, set_global_config

    if config_path_str:
        config_path = Path(config_path_str).expanduser().resolve()
        if not config_path.exists():
            console.print(f"[red]找不到配置文件：{config_path}[/red]")
            sys.exit(1)
        set_config_path(config_path)
    else:
        config_path = get_config_path().resolve()
        set_config_path(config_path)

    created = create_default_configs(config_path)
    if created:
        console.print(
            f"  [dim]已在 {created[0].parent} 初始化默认配置。[/dim]"
        )

    loaded = get_global_config()
    _apply_local_runtime_defaults(loaded, config_path, workspace)

    missing = missing_gateway_config_keys(loaded)
    if missing:
        console.print(
            "[yellow]还有几项必填配置未完成："
            f"{', '.join(missing)}，请现在补齐。[/yellow]"
        )
        loaded = prompt_configs(config_path)
        _apply_local_runtime_defaults(loaded, config_path, workspace)
        set_global_config(loaded)
        missing = missing_gateway_config_keys(loaded)
        if missing:
            console.print(
                "[red]网关无法启动，必须先补齐这些配置："
                f"{', '.join(missing)}[/red]"
            )
            sys.exit(1)

    save_config(loaded, config_path)
    set_global_config(loaded)
    return loaded
