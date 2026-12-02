"""批次執行 documents/test-cases.json 的測試案例，輸出指標與結果表。

用法：python -m lang_agent.eval_cases [--only T01,T02] [--tag baseline] [--no-terms] [--retries 0]
每個案例跑完就寫一份 JSON，中途中斷不會丟掉已完成的結果。
"""
from __future__ import annotations

import argparse
import io
import json
import time
from pathlib import Path

from . import lang_codes
from .cli import run_plain
from .config import Config
from .metrics import evaluate_pack
from .terms import TermLibrary

ROOT = Path(__file__).resolve().parents[2]


def check_expectations(expect: dict, res: dict, m: dict) -> list[str]:
    fails = []
    if "ok" in expect and bool(res["ok"]) != expect["ok"]:
        fails.append(f"ok 應為 {expect['ok']}，實際 {res['ok']}")
    for key in ("placeholder_errors", "missing_keys", "extra_keys"):
        if key in expect and m.get(key, 0) > expect[key]:
            fails.append(f"{key} 應 ≤ {expect[key]}，實際 {m.get(key)}")
    if expect.get("pack") is True and not res["pack"]:
        fails.append("應該要有輸出資源包")
    if expect.get("pack") is False and res["pack"]:
        fails.append("不該輸出資源包")
    if "min_ask_user" in expect and res["stats"]["ask_user"] < expect["min_ask_user"]:
        fails.append("應該要詢問使用者")
    return fails


def run_case(case: dict, cfg: Config, out_dir: Path, vanilla: TermLibrary | None, llm=None) -> dict:
    path = case["path"]
    if not Path(path).is_absolute():
        path = str(ROOT / path)
    target = lang_codes.normalize(case.get("lang", "zh_tw")) or "zh_tw"
    ref = lang_codes.normalize(case["ref"]) if case.get("ref") else None
    cfg.output_dir = str(out_dir / case["id"])
    buf = io.StringIO()
    answers = iter(case.get("user_answers", []))
    t0 = time.time()
    res = run_plain(path, target, ref, cfg, llm=llm, ask_fn=lambda q: next(answers, "請依你的判斷"), out=buf)
    seconds = round(time.time() - t0, 1)
    m = evaluate_pack(path, res["pack"], target, vanilla)
    fails = check_expectations(case.get("expect", {}), res, m)
    row = {"id": case["id"], "name": case["name"], "passed": not fails, "failures": fails, "seconds": seconds,
           "agent_ok": res["ok"], "error": res["error"], "stats": res["stats"], "metrics": m, "pack": res["pack"]}
    (out_dir / f"{case['id']}.json").write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / f"{case['id']}.log").write_text(buf.getvalue(), encoding="utf-8")
    return row


def write_table(rows: list[dict], out_dir: Path, tag: str) -> None:
    lines = [f"# 測試結果（{tag}）", "",
             "| 案例 | 名稱 | 結果 | 耗時(s) | 模型呼叫 | 驗證 | 被退回 | 佔位符錯誤 | 缺 key | 同詞同譯 | 原版譯名吻合 |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        m, s = r["metrics"], r["stats"]
        lines.append(f"| {r['id']} | {r['name']} | {'通過' if r['passed'] else '失敗'} | {r['seconds']} | {s['llm_calls']} | "
                     f"{s['validations']} | {s['rejected_entries']} | {m['placeholder_errors']} | {m['missing_keys']} | "
                     f"{m['same_term_same_translation']} | {m['vanilla_term_match']} |")
    passed = sum(r["passed"] for r in rows)
    lines += ["", f"通過 {passed} / {len(rows)}；總耗時 {round(sum(r['seconds'] for r in rows), 1)} 秒；"
                  f"模型呼叫共 {sum(r['stats']['llm_calls'] for r in rows)} 次。", ""]
    for r in rows:
        if r["failures"]:
            lines.append(f"- {r['id']} 未通過：{'；'.join(r['failures'])}")
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=str(ROOT / "documents" / "test-cases.json"))
    ap.add_argument("--only", help="只跑這些案例，用逗號分隔")
    ap.add_argument("--tag", default="baseline", help="結果資料夾名稱，例如 baseline、with-terms")
    ap.add_argument("--no-terms", action="store_true")
    ap.add_argument("--retries", type=int)
    args = ap.parse_args()

    cfg = Config()
    if args.no_terms:
        cfg.use_terms = False
    if args.retries is not None:
        cfg.max_retries = args.retries
    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    if args.only:
        wanted = set(args.only.split(","))
        cases = [c for c in cases if c["id"] in wanted]
    out_dir = ROOT / "documents" / "results" / args.tag
    out_dir.mkdir(parents=True, exist_ok=True)
    vanilla = TermLibrary.load(cfg.assets_dir, "zh_tw", None, backend="lexical") if cfg.use_terms else None

    rows = []
    for c in cases:
        print(f"== {c['id']} {c['name']}", flush=True)
        rows.append(run_case(c, cfg, out_dir, vanilla))
        print(f"   {'通過' if rows[-1]['passed'] else '失敗'} {rows[-1]['seconds']}s {rows[-1]['failures']}", flush=True)
        write_table(rows, out_dir, args.tag)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
