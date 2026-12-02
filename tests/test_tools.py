import json
import zipfile

from lang_agent.session import Session
from lang_agent.tools import build_tools, finalize_pack


def setup(config, jar, vanilla_assets, ask=lambda q: "ok"):
    s = Session(config=config, target="zh_tw", ref="zh_cn")
    s.load_terms()
    t = {x.name: x for x in build_tools(s, ask)}
    return s, t


def call(t, tool_name, **kw):
    return json.loads(t[tool_name].invoke(kw))


def test_scan_skips_symbol_only_values(config, jar, vanilla_assets):
    s, t = setup(config, jar, vanilla_assets)
    r = call(t, "list_lang_files", path=str(jar))
    row = r["files"][0]
    assert row["file_id"] == "examplemod" and row["total"] == 7
    assert row["to_translate"] == 6          # "1.0" 沒有字母，自動沿用
    assert row["has_reference"] is True


def test_read_returns_batch_and_reference(config, jar, vanilla_assets):
    s, t = setup(config, jar, vanilla_assets)
    call(t, "list_lang_files", path=str(jar))
    r = call(t, "read_lang_file", file_id="examplemod")
    assert len(r["entries"]) == 3 and r["remaining"] == 6
    assert r["reference"]["item.examplemod.ruby"] == "红宝石"
    assert call(t, "read_lang_file", file_id="nope")["error"]


def test_validate_accepts_good_rejects_bad_and_gives_up(config, jar, vanilla_assets):
    s, t = setup(config, jar, vanilla_assets)
    call(t, "list_lang_files", path=str(jar))
    batch = call(t, "read_lang_file", file_id="examplemod")["entries"]
    keys = list(batch)
    good = {keys[0]: "紅寶石", keys[1]: "紅寶石劍", keys[2]: "紅寶石礦石"}
    r = call(t, "validate_translation", file_id="examplemod", translations=good)
    assert r["accepted"] == 3 and r["rejected"] == {}

    batch = call(t, "read_lang_file", file_id="examplemod")["entries"]
    keys = list(batch)           # energy / color / hello
    bad = {k: "壞" for k in keys}
    for attempt in range(3):     # max_retries=2：第 3 次失敗就放棄
        r = call(t, "validate_translation", file_id="examplemod", translations=bad)
    assert r["gave_up"] and set(r["gave_up"]) == set(keys)
    assert s.files["examplemod"].failed


def test_validate_accepts_json_string_and_rejects_nonsense(config, jar, vanilla_assets):
    s, t = setup(config, jar, vanilla_assets)
    call(t, "list_lang_files", path=str(jar))
    keys = list(call(t, "read_lang_file", file_id="examplemod")["entries"])
    r = call(t, "validate_translation", file_id="examplemod",
             translations=json.dumps({keys[0]: "紅寶石"}, ensure_ascii=False))
    assert r["accepted"] == 1 and keys[1] in r["rejected"]    # 漏掉的算失敗
    assert "error" in call(t, "validate_translation", file_id="examplemod", translations="not json")


def test_validate_before_read_is_an_error(config, jar, vanilla_assets):
    s, t = setup(config, jar, vanilla_assets)
    call(t, "list_lang_files", path=str(jar))
    assert "error" in call(t, "validate_translation", file_id="examplemod", translations={})


def test_partial_resubmit_only_counts_rejected_keys(config, jar, vanilla_assets):
    s, t = setup(config, jar, vanilla_assets)
    call(t, "list_lang_files", path=str(jar))
    k = list(call(t, "read_lang_file", file_id="examplemod")["entries"])
    r = call(t, "validate_translation", file_id="examplemod", translations={k[0]: "甲", k[1]: "乙"})
    assert r["accepted"] == 2 and list(r["rejected"]) == [k[2]]
    r = call(t, "validate_translation", file_id="examplemod", translations={k[2]: "丙"})
    assert r["accepted"] == 1 and r["rejected"] == {}
    assert s.files["examplemod"].attempts.get(k[0]) is None


def test_lookup_term(config, jar, vanilla_assets):
    s, t = setup(config, jar, vanilla_assets)
    r = call(t, "lookup_term", term="Iron Ore")
    assert r["matches"][0]["target"] == "鐵礦石"


def test_lookup_term_disabled_or_missing(config, jar, tmp_path):
    config.use_terms = False
    s = Session(config=config, target="zh_tw")
    t = {x.name: x for x in build_tools(s, lambda q: "")}
    assert call(t, "lookup_term", term="x")["matches"] == []
    config.use_terms = True
    s2 = Session(config=config, target="zh_tw")
    assert "不可用" in s2.load_terms()
    t2 = {x.name: x for x in build_tools(s2, lambda q: "")}
    assert call(t2, "lookup_term", term="x")["matches"] == []


def test_ask_user_passes_question(config, jar, vanilla_assets):
    asked = []
    s, t = setup(config, jar, vanilla_assets, ask=lambda q: asked.append(q) or "用這個")
    r = call(t, "ask_user", question="Ruby 要譯成什麼？")
    assert r["answer"] == "用這個" and asked == ["Ruby 要譯成什麼？"]


def test_build_pack_fills_untranslated_with_source(config, jar, vanilla_assets):
    s, t = setup(config, jar, vanilla_assets)
    call(t, "list_lang_files", path=str(jar))
    k = list(call(t, "read_lang_file", file_id="examplemod")["entries"])
    call(t, "validate_translation", file_id="examplemod", translations={k[0]: "紅寶石", k[1]: "紅寶石劍", k[2]: "紅寶石礦石"})
    r = call(t, "build_resource_pack", name="my pack!")
    with zipfile.ZipFile(r["pack"]) as z:
        data = json.loads(z.read("assets/examplemod/lang/zh_tw.json"))
    assert data["item.examplemod.ruby"] == "紅寶石"
    assert data["tooltip.examplemod.energy"] == "Stored: %s / %s FE"   # 沒翻到的沿用原文
    assert data["config.examplemod.version"] == "1.0"
    assert set(data) == set(s.files["examplemod"].source)               # key 集合與原檔一致
    assert "my_pack" not in r["pack"] and r["pack"].endswith("mypack_zh_tw.zip")


def test_inspect_path(config, jar, vanilla_assets):
    s, t = setup(config, jar, vanilla_assets)
    assert call(t, "inspect_path", path=str(jar))["kind"] == "mod_jar"


def test_empty_source_is_skipped_and_no_pack_is_built(config, tmp_path, vanilla_assets):
    f = tmp_path / "en_us.json"
    f.write_text("{}")
    s = Session(config=config, target="zh_tw")
    t = {x.name: x for x in build_tools(s, lambda q: "")}
    r = call(t, "list_lang_files", path=str(f))
    assert r["files"] == [] and any("空的" in w for w in r["warnings"])
    assert "error" in call(t, "build_resource_pack", name="x")
    assert s.pack_path is None


def test_broken_json_is_reported_as_warning(config, tmp_path):
    f = tmp_path / "en_us.json"
    f.write_text('{"a": "Ruby", "b": ')
    s = Session(config=config, target="zh_tw")
    t = {x.name: x for x in build_tools(s, lambda q: "")}
    r = call(t, "list_lang_files", path=str(f))
    assert r["files"] == [] and any("讀取失敗" in w for w in r["warnings"])


def test_repeated_list_does_not_duplicate_warnings_and_guides_model_to_stop(config, tmp_path):
    f = tmp_path / "en_us.json"
    f.write_text('{"a": "Ruby", "b": ')
    s = Session(config=config, target="zh_tw")
    s.scan(str(f))
    t = {x.name: x for x in build_tools(s, lambda q: "")}
    r = call(t, "list_lang_files", path=str(f))
    r = call(t, "list_lang_files", path=str(f))
    assert len(r["warnings"]) == 1 and "不要再呼叫" in r["message"]
    assert "hint" in call(t, "read_lang_file", file_id=str(f))
