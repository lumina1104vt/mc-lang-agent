import json
import zipfile
from pathlib import Path

from lang_agent.pack import build_pack
from lang_agent.terms import TermLibrary


def test_load_from_launcher_assets_and_search(vanilla_assets):
    lib = TermLibrary.load(str(vanilla_assets), "zh_tw", "zh_cn", backend="lexical")
    assert len(lib.entries) == 3
    hits = lib.search("Iron Sword")
    assert hits[0].target == "鐵劍"
    assert hits[0].ref == "铁剑"


def test_missing_assets_returns_none(tmp_path):
    assert TermLibrary.load(str(tmp_path / "nope"), "zh_tw", None) is None
    (tmp_path / "empty").mkdir()
    assert TermLibrary.load(str(tmp_path / "empty"), "zh_tw", None) is None


def test_build_pack_structure(tmp_path):
    out = build_pack(tmp_path / "p.zip", "zh_tw", {"examplemod": {"a": "甲"}}, 15)
    with zipfile.ZipFile(out) as z:
        assert set(z.namelist()) == {"pack.mcmeta", "assets/examplemod/lang/zh_tw.json"}
        assert json.loads(z.read("pack.mcmeta"))["pack"]["pack_format"] == 15
        assert json.loads(z.read("assets/examplemod/lang/zh_tw.json")) == {"a": "甲"}
