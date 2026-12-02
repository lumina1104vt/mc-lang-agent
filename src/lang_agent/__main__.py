from __future__ import annotations

import argparse

from . import lang_codes
from .config import Config


def main() -> int:
    ap = argparse.ArgumentParser(prog="lang_agent", description="Minecraft 模組語言檔翻譯 Agent")
    ap.add_argument("--path", help="語言檔、模組 jar 或模組包資料夾")
    ap.add_argument("--lang", help="目標語言，例如 zh_tw 或 繁體中文")
    ap.add_argument("--ref", help="參照語言（可省略）")
    ap.add_argument("--plain", action="store_true", help="不開 TUI，直接在終端機輸出（評估用）")
    args = ap.parse_args()
    cfg = Config()

    if args.plain:
        from .cli import run_plain
        target = lang_codes.normalize(args.lang or "")
        if not args.path or not target:
            ap.error("--plain 需要 --path 與 --lang")
        ref = lang_codes.normalize(args.ref) if args.ref else None
        res = run_plain(args.path, target, ref, cfg)
        return 0 if res["ok"] else 1

    from .tui import LangAgentApp
    LangAgentApp(cfg, path=args.path, lang=args.lang, ref=args.ref).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
