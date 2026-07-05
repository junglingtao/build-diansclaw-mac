from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from text2img import core_run as text2img_core_run


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Agent-friendly wrapper for text2img.py")
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--product")
    parser.add_argument("--platform")
    parser.add_argument("--usage", default="商品图片")
    parser.add_argument("--preset", default="balanced", choices=["fast", "balanced", "hq"])
    parser.add_argument("--size")
    parser.add_argument("--quality")
    parser.add_argument("--negative-prompt")
    parser.add_argument("--output-dir")
    parser.add_argument("--timeout", type=int)
    parser.add_argument("--retries", type=int)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = text2img_core_run(
        prompt=args.prompt,
        product=args.product,
        platform=args.platform,
        usage=args.usage,
        preset=args.preset,
        size=args.size,
        quality=args.quality,
        negative_prompt=args.negative_prompt,
        output_dir=args.output_dir,
        timeout=args.timeout,
        retries=args.retries,
    )
    payload = {
        "ok": result["ok"],
        "returncode": 0 if result["ok"] else 1,
        "files": result["files"],
        "stdout": "",
        "stderr": result.get("error") or "",
    }
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
