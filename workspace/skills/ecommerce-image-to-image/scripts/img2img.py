"""
img2img — 电商图生图（cctq gpt-image-2 edits）。

结构：
  find_workspace_dir / load_env_file   → 环境与路径
  resolve_input_path / guess_mime      → 输入图片处理
  build_prompt                         → 提示词拼装
  validate_config                      → 配置校验（独立，抛异常）
  _request_fingerprint / _check_idempotent / _write_idempotent  → 幂等保护
  request_images / save_images …       → API 调用与存储
  core_run                             → 唯一核心入口
  main (CLI)                           → argparse → core_run
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import mimetypes
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

# ══════════════════════════════════════════════════════════════════════
#  Paths & constants
# ══════════════════════════════════════════════════════════════════════

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
SKILL_NAME = SKILL_DIR.name

ENV_BASE_URL    = "CCTQ_IMG2IMG_BASE_URL"
ENV_API_KEY     = "CCTQ_IMG2IMG_API_KEY"
ENV_MODEL       = "CCTQ_IMG2IMG_MODEL"
ENV_OUTPUT_DIR  = "CCTQ_IMG2IMG_OUTPUT_DIR"
ENV_USER_AGENT  = "CCTQ_IMG2IMG_USER_AGENT"
ENV_PRESET      = "CCTQ_IMG2IMG_PRESET"
ENV_PLATFORM    = "CCTQ_IMG2IMG_PLATFORM"
ENV_USAGE       = "CCTQ_IMG2IMG_USAGE"
ENV_TIMEOUT     = "CCTQ_IMG2IMG_TIMEOUT"
ENV_RETRIES     = "CCTQ_IMG2IMG_RETRIES"

DEFAULT_TIMEOUT = int(os.environ.get(ENV_TIMEOUT, "180"))
DEFAULT_RETRIES = int(os.environ.get(ENV_RETRIES, "0"))

# ══════════════════════════════════════════════════════════════════════
#  Workspace detection
# ══════════════════════════════════════════════════════════════════════

def find_workspace_dir() -> Path:
    env_value = os.environ.get("CCTQ_WORKSPACE_DIR", "").strip()
    if env_value:
        return Path(env_value).expanduser().resolve()

    for candidate in [SKILL_DIR, *SKILL_DIR.parents]:
        try:
            has_skills   = (candidate / "skills").is_dir()
            has_desktop  = (candidate / "desktop").is_dir()
            has_bootstrap = (candidate / "AGENTS.md").is_file() or (candidate / "SOUL.md").is_file()
            if has_skills and (has_desktop or has_bootstrap):
                return candidate
        except OSError:
            continue

    if SKILL_DIR.parent.name.lower() == "skills":
        return SKILL_DIR.parent.parent
    return SKILL_DIR.parent


WORKSPACE_DIR = find_workspace_dir()
DEFAULT_OUTPUT_DIR = Path(
    os.environ.get(ENV_OUTPUT_DIR, str(WORKSPACE_DIR / "desktop" / "image-output"))
).expanduser()

# ══════════════════════════════════════════════════════════════════════
#  Environment loading
# ══════════════════════════════════════════════════════════════════════

def load_env_file(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key   = key.strip()
        value = value.strip().strip('"').strip("'")
        if not key or not value:
            continue
        if not os.environ.get(key, "").strip():
            os.environ[key] = value


load_env_file(SKILL_DIR / "config.env")
load_env_file(SKILL_DIR / "config.example.env")

DEFAULT_IMAGE_MODEL = "gpt-image-2"
DEFAULT_MODEL = os.environ.get(ENV_MODEL, DEFAULT_IMAGE_MODEL)
DEFAULT_FALLBACK_MODEL = os.environ.get("CCTQ_IMG2IMG_FALLBACK_MODEL", DEFAULT_IMAGE_MODEL)
DEFAULT_USER_AGENT = os.environ.get(
    ENV_USER_AGENT,
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36",
)
DEFAULT_PRESET   = os.environ.get(ENV_PRESET, "balanced").strip().lower() or "balanced"
DEFAULT_PLATFORM = os.environ.get(ENV_PLATFORM, "电商")
DEFAULT_USAGE    = os.environ.get(ENV_USAGE, "商品图片")

# ══════════════════════════════════════════════════════════════════════
#  Presets
# ══════════════════════════════════════════════════════════════════════

RETRYABLE_HTTP_CODES = {408, 409, 429, 500, 502, 503, 504}

PRESET_MAP = {
    "fast": {
        "quality": "high", "size": "1024x1024", "output_format": None,
        "style_hint": "优先速度与保真度，尽量保留主体结构和基础细节。",
    },
    "balanced": {
        "quality": "high", "size": "1024x1024", "output_format": None,
        "style_hint": "兼顾保真度、质感与生成速度，适合大多数电商图生图场景。",
    },
    "hq": {
        "quality": "high", "size": "1536x1024", "output_format": None,
        "style_hint": "优先画面质感、细节和商业成片感，适合高要求视觉优化。",
    },
}

IDEMPOTENCY_WINDOW_SEC = 300

# ══════════════════════════════════════════════════════════════════════
#  Utilities
# ══════════════════════════════════════════════════════════════════════

def sanitize_filename(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|\r\n]+', '_', name.strip())
    name = re.sub(r'\s+', '_', name)
    return name[:80] or 'image'


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def clean_text(text: str | None) -> str:
    return re.sub(r"\s+", " ", text).strip() if text else ""


def normalize_image_model(model: str | None) -> str:
    """Return a valid image-generation model for img2img.

    The dialog LLM may be deepseek/kimi/qwen, but this skill must call the
    dedicated image API model. If a chat/text model is accidentally passed in
    through env or CLI, fall back to gpt-image-2 instead of sending that model
    to /v1/images/edits and getting HTTP 404.
    """
    candidate = clean_text(model) or DEFAULT_MODEL or DEFAULT_IMAGE_MODEL
    lower = candidate.lower()
    text_model_markers = (
        "deepseek", "kimi", "qwen", "moonshot", "minimax", "claude",
        "gemini", "llama", "glm", "yi-", "doubao", "chat",
    )
    image_model_markers = ("gpt-image", "dall-e", "image")
    if any(marker in lower for marker in text_model_markers) and not any(marker in lower for marker in image_model_markers):
        return DEFAULT_FALLBACK_MODEL
    return candidate


def resolve_input_path(raw_path: str) -> Path:
    p = Path(raw_path).expanduser()
    if p.is_file():
        return p.resolve()
    if not p.is_absolute():
        for cand in [Path.cwd() / p, WORKSPACE_DIR / p, WORKSPACE_DIR / "desktop" / p]:
            if cand.is_file():
                return cand.resolve()
    raise FileNotFoundError(f"未找到输入图片：{raw_path}")


def guess_mime(path: Path) -> str:
    return mimetypes.guess_type(str(path))[0] or "application/octet-stream"


# ══════════════════════════════════════════════════════════════════════
#  Prompt builder
# ══════════════════════════════════════════════════════════════════════

def build_prompt(
    prompt: str,
    product: str | None,
    platform: str | None,
    usage: str | None,
    negative_prompt: str | None,
    preserve_subject: bool,
    preset: str,
) -> str:
    platform = clean_text(platform) or DEFAULT_PLATFORM
    usage    = clean_text(usage) or DEFAULT_USAGE
    product  = clean_text(product)
    prompt   = clean_text(prompt)
    negative_prompt = clean_text(negative_prompt)
    style_hint = PRESET_MAP.get(preset, PRESET_MAP["balanced"])["style_hint"]

    parts: list[str] = [
        "请基于输入图片进行图生图编辑。",
        f"平台：{platform}",
        f"用途：{usage}",
    ]
    if product:
        parts.append(f"商品：{product}")
    if preserve_subject:
        parts.append(
            "默认保留要求：尽量保留商品主体、包装识别性、主体角度和核心构图，"
            "不要把一个产品改造成其他品类。"
        )
    parts.extend([
        f"修改要求：{prompt}",
        "请输出适合电商使用的高质量编辑结果，主体清晰，构图干净，商业摄影感明确。",
        "默认限制：避免杂乱背景、避免畸形、避免重复主体、避免低清晰度、"
        "避免错误透视、避免脏污文字。",
        style_hint,
    ])
    if negative_prompt:
        parts.append(f"额外限制：{negative_prompt}")
    return "\n".join(parts)


# ══════════════════════════════════════════════════════════════════════
#  Idempotency guard
# ══════════════════════════════════════════════════════════════════════

def _request_fingerprint(
    model: str, prompt: str, size: str, quality: str | None,
    background: str | None, output_format: str | None, user: str | None,
    image_hash: str,
) -> str:
    raw = json.dumps(
        [model, prompt, size, quality, background, output_format, user, image_hash],
        sort_keys=True, ensure_ascii=False,
    )
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _check_idempotent(output_dir: Path, fingerprint: str) -> list[Path] | None:
    lock_file = output_dir / f".lock_{fingerprint}.json"
    if not lock_file.is_file():
        return None
    try:
        data = json.loads(lock_file.read_text(encoding="utf-8"))
        if time.time() - data.get("ts", 0) > IDEMPOTENCY_WINDOW_SEC:
            return None
        files = [Path(p) for p in data.get("files", [])]
        if all(f.is_file() for f in files):
            return files
    except Exception:
        pass
    return None


def _write_idempotent(output_dir: Path, fingerprint: str, files: list[Path]) -> None:
    lock_file = output_dir / f".lock_{fingerprint}.json"
    lock_file.write_text(json.dumps({
        "ts": time.time(),
        "files": [str(f) for f in files],
    }, ensure_ascii=False), encoding="utf-8")


# ══════════════════════════════════════════════════════════════════════
#  API helpers
# ══════════════════════════════════════════════════════════════════════

def build_edits_url(base_url: str) -> str:
    """从任意格式的 base_url 推导出 /v1/images/edits URL。

    注意：这里使用的是图片 skill 自己的 CCTQ_IMG2IMG_MODEL，默认 gpt-image-2；
    不应受主对话 LLM（deepseek/kimi/qwen 等）影响。
    """
    base = base_url.rstrip('/')
    if base.endswith('/images/edits'):
        return base
    if base.endswith('/v1'):
        return base + '/images/edits'
    return base + '/v1/images/edits'


def should_retry_http(code: int) -> bool:
    return code in RETRYABLE_HTTP_CODES


def request_images(
    base_url: str, api_key: str,
    payload: dict,
    user_agent: str, timeout: int, retries: int,
) -> dict:
    """cctq edits 接口使用 JSON（非 multipart），图片通过 images[].image_url 传 base64 data URL。"""
    url = build_edits_url(base_url)
    data = json.dumps(payload).encode("utf-8")
    last_error: Exception | None = None

    for attempt in range(retries + 1):
        req = urllib.request.Request(url=url, data=data, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", f"Bearer {api_key}")
        req.add_header("User-Agent", user_agent)
        req.add_header("Accept", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body_text = e.read().decode("utf-8", errors="replace")
            last_error = RuntimeError(f"HTTP {e.code}: {body_text}")
            if attempt < retries and should_retry_http(e.code):
                time.sleep(1.2 * (attempt + 1))
                continue
            raise last_error from e
        except urllib.error.URLError as e:
            last_error = RuntimeError(f"Request failed: {e}")
            if attempt < retries:
                time.sleep(1.2 * (attempt + 1))
                continue
            raise last_error from e
        except json.JSONDecodeError as e:
            raise RuntimeError("接口返回不是有效 JSON，无法解析") from e

    raise last_error or RuntimeError("请求失败")


def extract_items(response_json: dict) -> list[dict]:
    data = response_json.get("data")
    if not isinstance(data, list) or not data:
        snippet = json.dumps(response_json, ensure_ascii=False)[:1200]
        raise RuntimeError(f"接口返回中未找到 data 图片数据：{snippet}")
    return data


def pick_extension(item: dict, default_ext: str = ".png") -> str:
    if isinstance(item.get("url"), str):
        parsed = urllib.parse.urlparse(item["url"])
        ext = Path(parsed.path).suffix.lower()
        if ext in {".png", ".jpg", ".jpeg", ".webp"}:
            return ext
    fmt = item.get("output_format")
    if isinstance(fmt, str) and fmt.lower() in {"png", "jpg", "jpeg", "webp"}:
        return ".jpg" if fmt.lower() == "jpeg" else f'.{fmt.lower()}'
    return default_ext


def save_b64_image(b64_string: str, output_path: Path) -> None:
    output_path.write_bytes(base64.b64decode(b64_string))


def download_image(url: str, output_path: Path, user_agent: str, timeout: int) -> None:
    req = urllib.request.Request(url=url, method="GET")
    req.add_header("User-Agent", user_agent)
    req.add_header("Accept", "image/*,*/*;q=0.8")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        output_path.write_bytes(resp.read())


def save_images(
    items: list[dict], output_dir: Path, prefix: str,
    user_agent: str, timeout: int,
) -> list[Path]:
    ensure_dir(output_dir)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    saved: list[Path] = []
    for idx, item in enumerate(items, 1):
        ext  = pick_extension(item)
        path = output_dir / f"{prefix}_{timestamp}_{idx}{ext}"
        if item.get("b64_json"):
            save_b64_image(item["b64_json"], path)
        elif item.get("url"):
            download_image(item["url"], path, user_agent, timeout)
        else:
            raise RuntimeError(
                f"第 {idx} 张图片缺少 b64_json/url 字段。"
                f"revised_prompt={item.get('revised_prompt')!r}"
            )
        saved.append(path)
    return saved


# ══════════════════════════════════════════════════════════════════════
#  Config validation
# ══════════════════════════════════════════════════════════════════════

def validate_config() -> tuple[str, str]:
    base_url = os.environ.get(ENV_BASE_URL, "").strip()
    api_key  = os.environ.get(ENV_API_KEY, "").strip()

    config_env = SKILL_DIR / "config.env"
    if not config_env.exists():
        print(
            f"提示：未检测到 {config_env.name}，将继续尝试读取系统环境变量或 config.example.env。\n"
            f"建议：复制 config.example.env 为 config.env 并填写真实配置。",
            file=sys.stderr,
        )
    if not base_url or "your-api-host" in base_url:
        raise ValueError("未设置有效的 CCTQ_IMG2IMG_BASE_URL")
    if not api_key or api_key == "your_api_key_here":
        raise ValueError("未设置有效的 CCTQ_IMG2IMG_API_KEY")
    return base_url, api_key


# ══════════════════════════════════════════════════════════════════════
#  Core  —  唯一核心入口
# ══════════════════════════════════════════════════════════════════════

def core_run(
    *,
    image: str,
    prompt: str,
    product: str | None = None,
    platform: str | None = None,
    usage: str = DEFAULT_USAGE,
    preset: str = DEFAULT_PRESET,
    model: str | None = None,
    size: str | None = None,
    n: int = 1,
    quality: str | None = None,
    background: str | None = None,
    output_format: str | None = None,
    negative_prompt: str | None = None,
    allow_subject_change: bool = False,
    user: str | None = None,
    output_dir: str | None = None,
    user_agent: str | None = None,
    timeout: int | None = None,
    retries: int | None = None,
) -> dict:
    """图生图核心逻辑。

    Returns:
        {"ok": bool, "files": [str, ...], "error": str | None}
    """
    preset_cfg = PRESET_MAP.get(preset, PRESET_MAP["balanced"])
    _size          = size or preset_cfg["size"]
    _quality       = quality or preset_cfg["quality"]
    _output_format = output_format or preset_cfg.get("output_format")
    _model         = normalize_image_model(model or DEFAULT_MODEL)
    _timeout       = timeout if timeout is not None else DEFAULT_TIMEOUT
    _retries       = retries if retries is not None else DEFAULT_RETRIES
    _user_agent    = user_agent or DEFAULT_USER_AGENT
    _output_dir    = Path(output_dir).expanduser() if output_dir else DEFAULT_OUTPUT_DIR
    _n             = max(1, n)

    # ── 解析输入图片 ──
    try:
        image_path  = resolve_input_path(image)
        image_bytes = image_path.read_bytes()
        image_mime  = guess_mime(image_path)
        image_hash  = hashlib.sha256(image_bytes).hexdigest()[:16]
    except Exception as e:
        return {"ok": False, "files": [], "error": f"读取输入图片失败：{e}"}

    final_prompt = build_prompt(
        prompt=prompt, product=product, platform=platform,
        usage=usage, negative_prompt=negative_prompt,
        preserve_subject=not allow_subject_change, preset=preset,
    )

    # ── 幂等检查 ──
    fingerprint = _request_fingerprint(
        _model, final_prompt, _size, _quality, background,
        _output_format, user, image_hash,
    )
    cached = _check_idempotent(_output_dir, fingerprint)
    if cached:
        return {"ok": True, "files": [str(p) for p in cached], "error": None}

    # ── 校验 & 调用 ──
    try:
        base_url, api_key = validate_config()
    except ValueError as e:
        return {"ok": False, "files": [], "error": str(e)}

    # ── 构建 JSON payload（cctq 格式）──
    image_b64 = base64.b64encode(image_bytes).decode("ascii")
    image_data_url = f"data:{image_mime};base64,{image_b64}"

    payload: dict = {
        "model": _model,
        "prompt": final_prompt,
        "size": _size,
        "n": _n,
        "images": [{"image_url": image_data_url}],
    }
    if _quality:       payload["quality"] = _quality
    if background:     payload["background"] = background
    if _output_format: payload["output_format"] = _output_format
    if user:           payload["user"] = user

    try:
        response_json = request_images(
            base_url, api_key, payload,
            _user_agent, _timeout, _retries,
        )
        items  = extract_items(response_json)
        prefix = sanitize_filename(product or usage or SKILL_NAME or "image")
        saved  = save_images(items, _output_dir, prefix, _user_agent, _timeout)
        _write_idempotent(_output_dir, fingerprint, saved)
        return {"ok": True, "files": [str(p) for p in saved], "error": None}
    except Exception as e:
        return {"ok": False, "files": [], "error": str(e)}


# ══════════════════════════════════════════════════════════════════════
#  CLI
# ══════════════════════════════════════════════════════════════════════

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="使用 cctq gpt-image-2 接口进行图生图")
    parser.add_argument("--image")
    parser.add_argument("--prompt")
    parser.add_argument("--product")
    parser.add_argument("--platform")
    parser.add_argument("--usage", default=DEFAULT_USAGE)
    parser.add_argument("--preset", default=DEFAULT_PRESET, choices=["fast", "balanced", "hq"])
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--size")
    parser.add_argument("--n", type=int, default=1)
    parser.add_argument("--quality")
    parser.add_argument("--background")
    parser.add_argument("--output-format", dest="output_format")
    parser.add_argument("--negative-prompt")
    parser.add_argument("--allow-subject-change", action="store_true")
    parser.add_argument("--user")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--user-agent", default=DEFAULT_USER_AGENT)
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    parser.add_argument("--retries", type=int, default=DEFAULT_RETRIES)
    parser.add_argument("--print-workspace", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.print_workspace:
        print(str(WORKSPACE_DIR))
        return 0
    if not args.image:
        print("错误：未提供 --image", file=sys.stderr)
        return 2
    if not args.prompt:
        print("错误：未提供 --prompt", file=sys.stderr)
        return 2

    result = core_run(
        image=args.image, prompt=args.prompt,
        product=args.product, platform=args.platform,
        usage=args.usage, preset=args.preset, model=args.model,
        size=args.size, n=args.n, quality=args.quality,
        background=args.background, output_format=args.output_format,
        negative_prompt=args.negative_prompt,
        allow_subject_change=args.allow_subject_change,
        user=args.user, output_dir=args.output_dir,
        user_agent=args.user_agent, timeout=args.timeout,
        retries=args.retries,
    )
    if not result["ok"]:
        print(f"生成失败：{result['error']}", file=sys.stderr)
        return 1
    print("生成成功，输出文件：")
    for path in result["files"]:
        print(str(path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
