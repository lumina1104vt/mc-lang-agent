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


def test_hw3_cases_run_and_vanilla_metric_works_without_terms(config, tmp_path, vanilla_assets):
    """關掉術語檢索（對照組）時，原版譯名吻合率仍要能算出來；有 3 筆原版詞可比對。"""
    from lang_agent.eval_cases import compare
    cases = json.loads((ROOT / "documents" / "hw3-cases.json").read_text(encoding="utf-8"))
    assert len(cases) >= 10
    config.use_terms = False
    zh = {"Diamond": "鑽石", "Iron Ore": "鐵礦石", "Iron Sword": "鐵劍"}
    # 把第一個案例的資料換成可與假原版比對的內容
    d = tmp_path / "h"
    d.mkdir()
    (d / "en_us.json").write_text(json.dumps({"a": "Diamond", "b": "Iron Ore", "c": "Iron Sword"}))
    case = {"id": "H00", "name": "x", "path": str(d / "en_us.json"), "lang": "zh_tw", "expect": {}}
    row = run_case(case, config, tmp_path / "res",
                   llm=FakeToolModel(responder=good_policy(case["path"], lambda v: zh[v])))
    assert row["metrics"]["vanilla_term_total"] == 3 and row["metrics"]["vanilla_term_match"] == 1.0
    row2 = run_case(case, config, tmp_path / "res2", llm=FakeToolModel(responder=good_policy(case["path"])))
    assert row2["metrics"]["vanilla_term_match"] == 0.0     # 「譯:Diamond」不是原版譯名
    assert all((ROOT / c["path"]).is_file() for c in cases)


def test_compare_table(tmp_path, monkeypatch):
    import lang_agent.eval_cases as ev
    monkeypatch.setattr(ev, "ROOT", tmp_path)
    for tag, hit in (("without-terms", 0.5), ("with-terms", 1.0)):
        d = tmp_path / "documents" / "results" / tag
        d.mkdir(parents=True)
        (d / "H01.json").write_text(json.dumps({"id": "H01", "seconds": 10.0, "stats": {"llm_calls": 5},
            "metrics": {"vanilla_term_total": 12, "vanilla_term_match": hit, "placeholder_errors": 0, "missing_keys": 0}}))
    out = tmp_path / "c.md"
    ev.compare(["without-terms", "with-terms"], out)
    text = out.read_text(encoding="utf-8")
    assert "| H01 | 12 | 6/12 | 12/12 |" in text and "100.0%（12/12）" in text


def test_vanilla_part_metric_counts_vanilla_words_inside_compound_names(config, tmp_path, vanilla_assets):
    d = tmp_path / "n"
    d.mkdir()
    (d / "en_us.json").write_text(json.dumps({"a": "Quantum Diamond", "b": "Quantum Iron Sword"}))
    case = {"id": "N00", "name": "x", "path": str(d / "en_us.json"), "lang": "zh_tw", "parts": ["Diamond"], "expect": {}}
    config.use_terms = False
    good = run_case(case, config, tmp_path / "r1", llm=FakeToolModel(responder=good_policy(case["path"], lambda v: "量子鑽石" if "Diamond" in v else "量子鐵劍")))
    assert good["metrics"]["vanilla_part_total"] == 1 and good["metrics"]["vanilla_part_match"] == 1.0
    bad = run_case(case, config, tmp_path / "r2", llm=FakeToolModel(responder=good_policy(case["path"], lambda v: "量子金剛石" if "Diamond" in v else "量子鐵劍")))
    assert bad["metrics"]["vanilla_part_match"] == 0.0


def test_nonvanilla_cases_exist():
    cases = json.loads((ROOT / "documents" / "nonvanilla-cases.json").read_text(encoding="utf-8"))
    assert len(cases) == 5 and all((ROOT / c["path"]).is_file() and c["parts"] for c in cases)
