"""不開 TUI 的純文字模式，給評估腳本與除錯用。"""
from __future__ import annotations

import sys
from typing import Callable

from .agent import run
from .config import Config
from .session import Session


def format_event(e: dict) -> str:
    t = e["type"]
    if t == "llm":
        calls = "; ".join(f"{c['name']}({c['args']})" for c in e["tool_calls"])
        return f"[模型] {e['text']} {('→ ' + calls) if calls else ''}".strip()
    if t == "tool":
        return f"[工具 {e['name']}] {e['text']}"
    if t == "error":
        return f"[錯誤] {e['text']}"
    return f"[資訊] {e['text']}"


def report_lines(result: dict) -> list[str]:
    lines = []
    for r in result["summary"]:
        lines.append(f"{r['modid']:<24} 總數 {r['total']:>5}  已翻譯 {r['translated']:>5}  "
                     f"沿用原文 {r['auto_kept']:>4}  失敗 {r['failed']:>3}  未處理 {r['pending']:>4}")
    for w in result["warnings"]:
        lines.append(f"警告：{w}")
    s = result["stats"]
    lines.append(f"模型呼叫 {s['llm_calls']} 次、工具呼叫 {s['tool_calls']} 次、驗證 {s['validations']} 次、"
                 f"被退回條目 {s['rejected_entries']}、詢問使用者 {s['ask_user']} 次")
    lines.append(f"輸出：{result['pack']}" if result["pack"] else "沒有輸出資源包")
    if result["error"]:
        lines.append(f"Agent 中途失敗：{result['error']}")
    return lines


def run_plain(path: str, target: str, ref: str | None, cfg: Config | None = None, llm=None,
              ask_fn: Callable[[str], str] | None = None, out=sys.stdout) -> dict:
    cfg = cfg or Config()
    s = Session(config=cfg, target=target, ref=ref, path=path)
    s.scan(path)
    ask = ask_fn or (lambda q: input(f"\n[Agent 提問] {q}\n> "))
    result = run(s, ask, lambda e: print(format_event(e), file=out, flush=True), llm=llm)
    for line in report_lines(result):
        print(line, file=out)
    return result
