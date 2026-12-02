import json

import pytest

from lang_agent.lang_io import LangFileError, classify, discover, parse_lang_json


def test_classify_kinds(tmp_path, jar, modpack):
    f = tmp_path / "en_us.json"
    f.write_text("{}")
    assert classify(str(f))["kind"] == "lang_file"
    assert classify(str(jar))["kind"] == "mod_jar"
    assert classify(str(modpack))["kind"] == "modpack_dir"
    assert classify(str(tmp_path / "nope"))["kind"] == "not_found"
    (tmp_path / "x.txt").write_text("hi")
    assert classify(str(tmp_path / "x.txt"))["kind"] == "unknown"


def test_discover_jar_and_ref_language(jar):
    mods, _ = discover(str(jar))
    assert [m.modid for m in mods] == ["examplemod"]
    assert set(mods[0].files) == {"en_us", "zh_cn"}
    assert mods[0].read("zh_cn")["item.examplemod.ruby"] == "红宝石"
    assert mods[0].read("ja_jp") is None


def test_discover_modpack_skips_broken_jar(modpack):
    mods, _ = discover(str(modpack))
    assert sorted(m.modid for m in mods) == ["examplemod", "othermod"]


def test_discover_single_lang_file_uses_path_modid(tmp_path):
    d = tmp_path / "assets" / "foo" / "lang"
    d.mkdir(parents=True)
    f = d / "en_us.json"
    f.write_text(json.dumps({"a": "A"}))
    mods, _ = discover(str(f))
    assert mods[0].modid == "foo"


def test_duplicate_modid_gets_distinct_file_id(tmp_path):
    from conftest import make_jar
    (tmp_path / "a").mkdir()
    make_jar(tmp_path / "a" / "one.jar")
    make_jar(tmp_path / "a" / "two.jar")
    mods, _ = discover(str(tmp_path / "a"))
    assert len({m.file_id for m in mods}) == 2


def test_parse_handles_bom_and_rejects_garbage():
    assert parse_lang_json(b"\xef\xbb\xbf{\"a\": \"b\"}") == {"a": "b"}
    with pytest.raises(LangFileError):
        parse_lang_json("{not json")
    with pytest.raises(LangFileError):
        parse_lang_json("[1,2]")
