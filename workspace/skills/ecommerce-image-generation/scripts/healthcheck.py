from __future__ import annotations

import os
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import text2img


def mask_key(value: str) -> str:
    if not value:
        return "未配置"
    if len(value) <= 8:
        return "已配置"
    return value[:4] + "***" + value[-4:]


def check_output_dir(path: Path) -> tuple[bool, str]:
    try:
        path.mkdir(parents=True, exist_ok=True)
        test_file = path / ".doctor_write_test.tmp"
        test_file.write_text("ok", encoding="utf-8")
        test_file.unlink(missing_ok=True)
        return True, f"可写：{path}"
    except Exception as e:
        return False, f"不可写：{path} | {e}"


def check_base_url(base_url: str) -> tuple[bool, str]:
    if not base_url:
        return False, "未配置 CCTQ_TEXT2IMG_BASE_URL"
    if not (base_url.startswith("http://") or base_url.startswith("https://")):
        return False, f"Base URL 格式异常：{base_url}"
    final_url = text2img.build_images_url(base_url)
    return True, f"接口地址可解析为：{final_url}"


def locate_config_status() -> list[str]:
    lines: list[str] = []
    config_env = text2img.SKILL_DIR / "config.env"
    example_env = text2img.SKILL_DIR / "config.example.env"
    lines.append(f"config.env: {'存在' if config_env.exists() else '缺失'}")
    lines.append(f"config.example.env: {'存在' if example_env.exists() else '缺失'}")
    return lines


def build_report() -> dict:
    base_url = os.environ.get(text2img.ENV_BASE_URL, "").strip()
    api_key = os.environ.get(text2img.ENV_API_KEY, "").strip()
    model = os.environ.get(text2img.ENV_MODEL, text2img.DEFAULT_MODEL).strip() or text2img.DEFAULT_MODEL
    output_dir = Path(os.environ.get(text2img.ENV_OUTPUT_DIR, str(text2img.DEFAULT_OUTPUT_DIR))).expanduser()

    out_ok, out_msg = check_output_dir(output_dir)
    url_ok, url_msg = check_base_url(base_url)
    key_ok = bool(api_key and api_key != "your_api_key_here")
    base_ok = bool(base_url and "your-api-host" not in base_url)

    return {
        "ok": out_ok and url_ok and key_ok and base_ok,
        "workspace_dir": str(text2img.WORKSPACE_DIR),
        "skill_dir": str(text2img.SKILL_DIR),
        "config": {
            "base_url": base_url or "",
            "api_key": mask_key(api_key),
            "model": model,
            "output_dir": str(output_dir),
        },
        "checks": [
            {
                "name": "workspace",
                "ok": text2img.WORKSPACE_DIR.exists(),
                "message": f"工作区目录：{text2img.WORKSPACE_DIR}",
            },
            {
                "name": "output_dir",
                "ok": out_ok,
                "message": out_msg,
            },
            {
                "name": "base_url",
                "ok": url_ok and base_ok,
                "message": url_msg if base_ok else "CCTQ_TEXT2IMG_BASE_URL 仍是示例值，请改成真实接口地址",
            },
            {
                "name": "api_key",
                "ok": key_ok,
                "message": "已配置 API Key" if key_ok else "CCTQ_TEXT2IMG_API_KEY 未配置或仍是示例值",
            },
            {
                "name": "model",
                "ok": bool(model),
                "message": f"当前模型：{model}",
            },
        ],
        "config_files": locate_config_status(),
        "tips": [
            "建议先在 skill 目录下创建 config.env，并填入真实 CCTQ_TEXT2IMG_BASE_URL / CCTQ_TEXT2IMG_API_KEY。",
            "若打包后目录层级变化，可用 CCTQ_WORKSPACE_DIR 显式指定工作区根目录。",
            "若需要自定义图片输出目录，可设置 CCTQ_TEXT2IMG_OUTPUT_DIR。",
        ],
    }
