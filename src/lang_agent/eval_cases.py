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


_VANILLA_CACHE: dict[tuple[str, str], TermLibrary | None] = {}


def vanilla_for(cfg: Config, lang: str) -> TermLibrary | None:
    """評估用的原版術語對照，與 Agent 有沒有開術語檢索無關（--no-terms 時指標也要算得出來）。"""
    key = (cfg.assets_dir, lang)
    if key not in _VANILLA_CACHE:
        _VANILLA_CACHE[key] = TermLibrary.load(cfg.assets_dir, lang, None, backend="lexical")
    return _VANILLA_CACHE[key]


def run_case(case: dict, cfg: Config, out_dir: Path, vanilla: TermLibrary | None = None, llm=None) -> dict:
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
    m = evaluate_pack(path, res["pack"], target, vanilla or vanilla_for(cfg, target), case.get("parts"))
    fails = check_expectations(case.get("expect", {}), res, m)
    row = {"id": case["id"], "name": case["name"], "passed": not fails, "failures": fails, "seconds": seconds,
           "agent_ok": res["ok"], "error": res["error"], "stats": res["stats"], "metrics": m, "pack": res["pack"]}
    (out_dir / f"{case['id']}.json").write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / f"{case['id']}.log").write_text(buf.getvalue(), encoding="utf-8")
    return row


def write_table(rows: list[dict], out_dir: Path, tag: str) -> None:
    lines = [f"# 測試結果（{tag}）", "",
             "| 案例 | 名稱 | 結果 | 耗時(s) | 模型呼叫 | 驗證 | 被退回 | 佔位符錯誤 | 缺 key | 同詞同譯 | 原版譯名吻合 | 可比對條目 |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        m, s = r["metrics"], r["stats"]
        lines.append(f"| {r['id']} | {r['name']} | {'通過' if r['passed'] else '失敗'} | {r['seconds']} | {s['llm_calls']} | "
                     f"{s['validations']} | {s['rejected_entries']} | {m['placeholder_errors']} | {m['missing_keys']} | "
                     f"{m['same_term_same_translation']} | {m['vanilla_term_match']} | {m['vanilla_term_total']} |")
    passed = sum(r["passed"] for r in rows)
    lines += ["", f"通過 {passed} / {len(rows)}；總耗時 {round(sum(r['seconds'] for r in rows), 1)} 秒；"
                  f"模型呼叫共 {sum(r['stats']['llm_calls'] for r in rows)} 次。", ""]
    for r in rows:
        if r["failures"]:
            lines.append(f"- {r['id']} 未通過：{'；'.join(r['failures'])}")
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def compare(tags: list[str], out_path: Path) -> None:
    """把不同 tag 的結果並排：每個案例的原版譯名吻合數，以及整體吻合率、耗時、模型呼叫。"""
    data = {}
    for t in tags:
        d = ROOT / "documents" / "results" / t
        data[t] = {r["id"]: r for r in (json.loads(f.read_text(encoding="utf-8")) for f in sorted(d.glob("*.json")))}
    ids = sorted(set().union(*[set(v) for v in data.values()]))
    lines = ["# 改進實驗：結果對照", "", f"組別：{' vs '.join(tags)}", "",
             "| 案例 | 可比對條目 | " + " | ".join(f"{t} 吻合" for t in tags) + " |", "| --- | --- | " + " | ".join("---" for _ in tags) + " |"]
    totals = {t: {"hit": 0, "total": 0, "sec": 0.0, "llm": 0, "fail": 0, "phit": 0, "ptotal": 0, "cons": []} for t in tags}
    for i in ids:
        cells, tot = [], 0
        for t in tags:
            r = data[t].get(i)
            if not r:
                cells.append("—")
                continue
            m = r["metrics"]
            tot = m["vanilla_term_total"]
            hit = round((m["vanilla_term_match"] or 0) * tot)
            cells.append(f"{hit}/{tot}")
            totals[t]["hit"] += hit
            totals[t]["total"] += tot
            totals[t]["sec"] += r["seconds"]
            totals[t]["llm"] += r["stats"]["llm_calls"]
            totals[t]["fail"] += m["placeholder_errors"] + m["missing_keys"]
            ptot = m.get("vanilla_part_total", 0)
            totals[t]["ptotal"] += ptot
            totals[t]["phit"] += round((m.get("vanilla_part_match") or 0) * ptot)
            if m.get("same_term_same_translation") is not None:
                totals[t]["cons"].append(m["same_term_same_translation"])
        lines.append(f"| {i} | {tot} | " + " | ".join(cells) + " |")
    lines += ["", "| 組別 | 原版譯名吻合率 | 原版部分吻合率 | 同詞同譯率 | 總耗時(s) | 模型呼叫 | 佔位符錯誤＋缺 key |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
    for t, v in totals.items():
        rate = f"{v['hit'] / v['total']:.1%}（{v['hit']}/{v['total']}）" if v["total"] else "—"
        prate = f"{v['phit'] / v['ptotal']:.1%}（{v['phit']}/{v['ptotal']}）" if v["ptotal"] else "—"
        cons = f"{sum(v['cons']) / len(v['cons']):.1%}（{len(v['cons'])} 個案例平均）" if v["cons"] else "—"
        lines.append(f"| {t} | {rate} | {prate} | {cons} | {round(v['sec'], 1)} | {v['llm']} | {v['fail']} |")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=str(ROOT / "documents" / "test-cases.json"))
    ap.add_argument("--only", help="只跑這些案例，用逗號分隔")
    ap.add_argument("--tag", default="baseline", help="結果資料夾名稱，例如 baseline、with-terms")
    ap.add_argument("--no-terms", action="store_true")
    ap.add_argument("--retries", type=int)
    ap.add_argument("--compare", help="不執行，只把這些 tag 的結果並排，例如 without-terms,with-terms")
    args = ap.parse_args()
    if args.compare:
        out = ROOT / "documents" / "results" / "comparison.md"
        compare(args.compare.split(","), out)
        print(out.read_text(encoding="utf-8"))
        return 0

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

    rows = []
    for c in cases:
        print(f"== {c['id']} {c['name']}", flush=True)
        rows.append(run_case(c, cfg, out_dir))
        print(f"   {'通過' if rows[-1]['passed'] else '失敗'} {rows[-1]['seconds']}s {rows[-1]['failures']}", flush=True)
        write_table(rows, out_dir, args.tag)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
