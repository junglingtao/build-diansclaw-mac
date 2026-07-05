"""Utilities for reading, writing, and checking skill-local env config files."""

from __future__ import annotations

import os
import re
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import Any

_VALID_SKILL_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_ENV_KEY_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=")
_SECRET_TOKENS = ("KEY", "TOKEN", "SECRET", "PASSWORD")


def resolve_skill_dir(workspace: Path, skill_name: str) -> Path:
    if not _VALID_SKILL_RE.match(skill_name):
        raise ValueError(f"Invalid skill name: {skill_name}")
    path = (workspace / "skills" / skill_name).resolve()
    if not path.exists() or not path.is_dir():
        raise FileNotFoundError(f"Skill not found: {skill_name}")
    return path


def _parse_env_map(path: Path) -> tuple[list[str], dict[str, str]]:
    if not path.exists():
        return [], {}
    lines = path.read_text(encoding="utf-8").splitlines()
    values: dict[str, str] = {}
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return lines, values


def _serialize_env_value(value: str) -> str:
    return value.replace("\r", " ").replace("\n", " ").strip()


def _field_label(key: str) -> str:
    label = key
    for prefix in ("CCTQ_TEXT2IMG_", "CCTQ_IMG2IMG_", "CCTQ_"):
        if label.startswith(prefix):
            label = label[len(prefix):]
            break
    return label.replace("_", " ")


def _is_secret_key(key: str) -> bool:
    upper = key.upper()
    return any(token in upper for token in _SECRET_TOKENS)


def read_skill_env_config(workspace: Path, skill_name: str) -> dict[str, Any]:
    skill_dir = resolve_skill_dir(workspace, skill_name)
    config_path = skill_dir / "config.env"
    example_path = skill_dir / "config.example.env"

    _, config_values = _parse_env_map(config_path)
    _, example_values = _parse_env_map(example_path)

    ordered_keys: list[str] = []
    for source in (example_values, config_values):
        for key in source:
            if key not in ordered_keys:
                ordered_keys.append(key)

    fields = []
    for key in ordered_keys:
        current = os.environ.get(key, config_values.get(key, ""))
        example = example_values.get(key, "")
        fields.append({
            "key": key,
            "label": _field_label(key),
            "value": current,
            "example": example,
            "secret": _is_secret_key(key),
        })

    return {
        "skill_name": skill_name,
        "config_path": str(config_path),
        "example_path": str(example_path),
        "has_config_env": config_path.exists(),
        "has_example_env": example_path.exists(),
        "fields": fields,
    }


def write_skill_env_config(workspace: Path, skill_name: str, values: dict[str, str]) -> dict[str, Any]:
    skill_dir = resolve_skill_dir(workspace, skill_name)
    config_path = skill_dir / "config.env"
    example_path = skill_dir / "config.example.env"

    if config_path.exists():
        lines = config_path.read_text(encoding="utf-8").splitlines()
    elif example_path.exists():
        lines = example_path.read_text(encoding="utf-8").splitlines()
    else:
        lines = []

    normalized = {k: _serialize_env_value(v) for k, v in values.items() if isinstance(k, str)}
    seen: set[str] = set()
    out_lines: list[str] = []

    for line in lines:
        match = _ENV_KEY_RE.match(line)
        if not match:
            out_lines.append(line)
            continue
        key = match.group(1)
        if key in normalized:
            out_lines.append(f"{key}={normalized[key]}")
            seen.add(key)
        else:
            out_lines.append(line)

    if out_lines and out_lines[-1].strip():
        out_lines.append("")

    missing_keys = [key for key in normalized if key not in seen]
    for key in missing_keys:
        out_lines.append(f"{key}={normalized[key]}")

    content = "\n".join(out_lines).rstrip() + "\n"
    config_path.write_text(content, encoding="utf-8")

    for key, value in normalized.items():
        if value:
            os.environ[key] = value
        else:
            os.environ.pop(key, None)

    return read_skill_env_config(workspace, skill_name)


def load_skill_health_report(workspace: Path, skill_name: str) -> dict[str, Any]:
    skill_dir = resolve_skill_dir(workspace, skill_name)
    script_path = skill_dir / "scripts" / "healthcheck.py"
    if not script_path.exists():
        raise FileNotFoundError(f"Healthcheck not found for skill: {skill_name}")

    spec = spec_from_file_location(f"{skill_name.replace('-', '_')}_healthcheck", script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load healthcheck module for skill: {skill_name}")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "build_report"):
        raise RuntimeError(f"Healthcheck module missing build_report(): {script_path}")
    return module.build_report()
