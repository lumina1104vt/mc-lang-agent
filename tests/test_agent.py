import json
import zipfile

from fakes import FakeToolModel, call, good_policy
from lang_agent.agent import run
from lang_agent.session import Session


def make_session(config, path):
    s = Session(config=config, target="zh_tw", ref="zh_cn")
    s.scan(path)
    return s


def test_full_run_with_scripted_model(config, jar, vanilla_assets):
    s = Session(config=config, target="zh_tw", ref="zh_cn", path=str(jar))
    events = []
    res = run(s, lambda q: "", events.append, llm=FakeToolModel(responder=good_policy(str(jar))))
    assert res["ok"] and res["pack"] and not res["fallback_pack"]
    with zipfile.ZipFile(res["pack"]) as z:
        data = json.loads(z.read("assets/examplemod/lang/zh_tw.json"))
    assert data["item.examplemod.ruby"] == "譯:Ruby"
    assert data["config.examplemod.version"] == "1.0"
    assert res["stats"]["llm_calls"] >= 6 and res["stats"]["validations"] >= 2
    assert any(e["type"] == "tool" and e["name"] == "validate_translation" for e in events)


def test_modpack_translates_every_mod(config, modpack, vanilla_assets):
    s = Session(config=config, target="zh_tw", path=str(modpack))
    res = run(s, lambda q: "", llm=FakeToolModel(responder=good_policy(str(modpack))))
    with zipfile.ZipFile(res["pack"]) as z:
        names = set(z.namelist())
    assert {"assets/examplemod/lang/zh_tw.json", "assets/othermod/lang/zh_tw.json"} <= names


def test_validation_failure_loop_then_fixed(config, jar, vanilla_assets):
    """模型第一次丟掉佔位符，被退回後修正，最後全部通過。"""
    calls = {"n": 0}
    base = good_policy(str(jar))

    def translate_bad_first(v):
        calls["n"] += 1
        return "壞" if calls["n"] <= 2 else "譯:" + v

    s = Session(config=config, target="zh_tw", path=str(jar))
    res = run(s, lambda q: "", llm=FakeToolModel(responder=good_policy(str(jar), translate_bad_first)))
    assert res["ok"]
    st = s.files["examplemod"]
    # 帶佔位符的條目第一次被退回；無佔位符的「壞」照樣通過（規則只擋格式，不評斷翻譯好壞）
    assert not st.failed


def test_agent_crash_still_builds_partial_pack(config, jar, vanilla_assets):
    state = {"n": 0}

    def responder(messages):
        state["n"] += 1
        if state["n"] == 1:
            return call("list_lang_files", path=str(jar))
        raise TimeoutError("LLM 逾時")

    s = Session(config=config, target="zh_tw", path=str(jar))
    res = run(s, lambda q: "", llm=FakeToolModel(responder=responder))
    assert res["error"] and "TimeoutError" in res["error"]
    assert res["pack"] is None and not res["ok"]      # 一筆都沒翻到就不輸出資源包


def test_agent_crash_after_some_progress_builds_partial_pack(config, jar, vanilla_assets):
    state = {"n": 0}
    inner = good_policy(str(jar))

    def responder(messages):
        state["n"] += 1
        if state["n"] > 5:
            raise TimeoutError("LLM 逾時")
        return inner(messages)

    s = Session(config=config, target="zh_tw", path=str(jar))
    res = run(s, lambda q: "", llm=FakeToolModel(responder=responder))
    assert res["error"] and res["pack"] and res["fallback_pack"] and not res["ok"]


def test_step_limit_stops_runaway_loop(config, jar, vanilla_assets):
    config.max_steps = 6
    s = Session(config=config, target="zh_tw", path=str(jar))
    res = run(s, lambda q: "", llm=FakeToolModel(responder=lambda m: call("inspect_path", path=str(jar))))
    assert res["error"] and res["fallback_pack"] is False   # 沒掃描過就沒有東西可打包
