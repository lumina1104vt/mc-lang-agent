import json
from pathlib import Path

from fakes import FakeToolModel, good_policy
from lang_agent.eval_cases import check_expectations, run_case, write_table
from lang_agent.metrics import evaluate_pack
from lang_agent.pack import build_pack

ROOT = Path(__file__).resolve().parents[1]


def test_metrics_catch_placeholder_missing_and_extra(tmp_path, jar):
    pack = build_pack(tmp_path / "p.zip", "zh_tw", {"examplemod": {
        "item.examplemod.ruby": "紅寶石",
        "tooltip.examplemod.energy": "儲存：%s FE",      # 少一個 %s
        "extra.key": "多的"}}, 15)
    m = evaluate_pack(str(jar), str(pack), "zh_tw")
    assert m["placeholder_errors"] == 1 and m["extra_keys"] == 1
    assert m["missing_keys"] == m["entries"] - 2 and m["pack_valid"]


def test_metrics_no_pack_means_everything_missing(jar):
    m = evaluate_pack(str(jar), None, "zh_tw")
    assert m["missing_keys"] == m["entries"] > 0


def test_expectation_checks():
    res = {"ok": False, "pack": None, "stats": {"ask_user": 0}}
    assert check_expectations({"ok": True}, res, {})
    assert not check_expectations({"pack": False}, res, {})


def test_every_sample_case_runs_with_scripted_model(config, tmp_path, vanilla_assets):
    cases = json.loads((ROOT / "documents" / "test-cases.json").read_text(encoding="utf-8"))
    assert len(cases) >= 10
    rows = []
    for c in cases:
        path = str(ROOT / c["path"])
        row = run_case(c, config, tmp_path / "res", None, llm=FakeToolModel(responder=good_policy(path)))
        rows.append(row)
    write_table(rows, tmp_path / "res", "test")
    by = {r["id"]: r for r in rows}
    # 正常案例用腳本化模型應全數通過；壞輸入案例沒有輸出包
    for cid in ("T01", "T02", "T03", "T04", "T05", "T06", "T10", "T12"):
        assert by[cid]["passed"], (cid, by[cid]["failures"], by[cid]["error"])
    for cid in ("T07", "T08", "T09", "T11"):
        assert by[cid]["metrics"]["pack_valid"] is False
    assert (tmp_path / "res" / "summary.md").read_text(encoding="utf-8").startswith("# 測試結果")
