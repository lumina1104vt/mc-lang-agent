import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from lang_agent.config import Config  # noqa: E402


EN = {
    "item.examplemod.ruby": "Ruby",
    "item.examplemod.ruby_sword": "Ruby Sword",
    "block.examplemod.ruby_ore": "Ruby Ore",
    "tooltip.examplemod.energy": "Stored: %s / %s FE",
    "tooltip.examplemod.color": "§aActive §7(%1$s of %2$s)",
    "message.examplemod.hello": "Hello, {0}!\nWelcome back.",
    "config.examplemod.version": "1.0",
}
ZH_CN = {"item.examplemod.ruby": "红宝石", "block.examplemod.ruby_ore": "红宝石矿石"}


@pytest.fixture
def config(tmp_path):
    return Config(llm_api_base="http://x/v1", llm_model="fake", max_retries=2, batch_size=3,
                  use_terms=True, term_backend="lexical", assets_dir=str(tmp_path / "assets"),
                  output_dir=str(tmp_path / "out"), index_dir=str(tmp_path / "idx"), pack_format=15)


@pytest.fixture
def vanilla_assets(tmp_path):
    """做一個長得像 launcher assets 的假原版語言檔。"""
    root = tmp_path / "assets"
    (root / "indexes").mkdir(parents=True)
    objs = {}
    for lang, data in {
        "en_us": {"item.minecraft.diamond": "Diamond", "block.minecraft.iron_ore": "Iron Ore",
                  "item.minecraft.iron_sword": "Iron Sword"},
        "zh_tw": {"item.minecraft.diamond": "鑽石", "block.minecraft.iron_ore": "鐵礦石",
                  "item.minecraft.iron_sword": "鐵劍"},
        "zh_cn": {"item.minecraft.diamond": "钻石", "block.minecraft.iron_ore": "铁矿石",
                  "item.minecraft.iron_sword": "铁剑"},
    }.items():
        raw = json.dumps(data, ensure_ascii=False).encode()
        h = f"{abs(hash(lang)) % 10**8:08x}" + "0" * 32
        d = root / "objects" / h[:2]
        d.mkdir(parents=True, exist_ok=True)
        (d / h).write_bytes(raw)
        objs[f"minecraft/lang/{lang}.json"] = {"hash": h, "size": len(raw)}
    (root / "indexes" / "5.json").write_text(json.dumps({"objects": objs}))
    return root


def make_jar(path: Path, modid="examplemod", with_ref=True):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(f"assets/{modid}/lang/en_us.json", json.dumps(EN, ensure_ascii=False))
        if with_ref:
            z.writestr(f"assets/{modid}/lang/zh_cn.json", json.dumps(ZH_CN, ensure_ascii=False))
        z.writestr("META-INF/MANIFEST.MF", "x")
    return path


@pytest.fixture
def jar(tmp_path):
    return make_jar(tmp_path / "examplemod.jar")


@pytest.fixture
def modpack(tmp_path):
    d = tmp_path / "pack" / "mods"
    d.mkdir(parents=True)
    make_jar(d / "examplemod.jar")
    make_jar(d / "other.jar", modid="othermod", with_ref=False)
    (d / "broken.jar").write_bytes(b"not a zip")
    return tmp_path / "pack"
