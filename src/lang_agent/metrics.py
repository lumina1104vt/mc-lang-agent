"""獨立於 Agent 的成果檢查：直接拿輸出 zip 和原始輸入重新算，不信任 Agent 自己的回報。"""
from __future__ import annotations

import json
import re
import zipfile
from collections import defaultdict
from pathlib import Path

from .lang_io import discover
from .terms import TermLibrary
from .validate import has_letters, tokens


def evaluate_pack(input_path: str, pack_path: str | None, target: str, vanilla: TermLibrary | None = None,
                  parts: list[str] | None = None) -> dict:
    """parts：組合詞裡的原版單字（如 Furnace）。條目含這個單字、且原版語言檔有同名條目時，檢查譯文是否含原版譯名。"""
    mods, _ = discover(input_path)
    src_by_mod: dict[str, dict[str, str]] = {}
    for m in mods:
        try:
            src = m.read("en_us")
        except Exception:
            continue
        if src is not None:
            src_by_mod.setdefault(m.modid, {}).update({k: v for k, v in src.items() if k not in src_by_mod.get(m.modid, {})})
    out = {"entries": sum(len(v) for v in src_by_mod.values()), "placeholder_errors": 0, "missing_keys": 0,
           "extra_keys": 0, "unchanged_with_letters": 0, "pack_valid": False,
           "same_term_same_translation": None, "vanilla_term_match": None, "vanilla_term_total": 0,
           "vanilla_part_match": None, "vanilla_part_total": 0}
    if not pack_path or not Path(pack_path).is_file():
        out["missing_keys"] = out["entries"]
        return out
    translated: dict[str, dict[str, str]] = {}
    with zipfile.ZipFile(pack_path) as z:
        names = set(z.namelist())
        out["pack_valid"] = "pack.mcmeta" in names
        for modid in src_by_mod:
            name = f"assets/{modid}/lang/{target}.json"
            if name in names:
                translated[modid] = json.loads(z.read(name))
    by_text: dict[str, set[str]] = defaultdict(set)
    vanilla_hits = vanilla_total = part_hits = part_total = 0
    vanilla_map = {e.en: e.target for e in vanilla.entries} if vanilla else {}
    for modid, src in src_by_mod.items():
        got = translated.get(modid, {})
        out["missing_keys"] += len([k for k in src if k not in got])
        out["extra_keys"] += len([k for k in got if k not in src])
        for k, v in src.items():
            t = got.get(k)
            if t is None:
                continue
            if tokens(v) != tokens(t):
                out["placeholder_errors"] += 1
            if t == v and has_letters(v):
                out["unchanged_with_letters"] += 1
            by_text[v].add(t)
            if v in vanilla_map:
                vanilla_total += 1
                vanilla_hits += t == vanilla_map[v]
            elif parts:
                for word in parts:
                    if word in vanilla_map and v != word and re.search(rf"\b{re.escape(word)}\b", v):
                        part_total += 1
                        part_hits += vanilla_map[word] in t
    repeated = [s for s in by_text.values()]
    texts_multi = [v for v in by_text if sum(1 for m in src_by_mod.values() for x in m.values() if x == v) > 1]
    if texts_multi:
        out["same_term_same_translation"] = round(sum(len(by_text[v]) == 1 for v in texts_multi) / len(texts_multi), 3)
    out["vanilla_term_total"] = vanilla_total
    out["vanilla_part_total"] = part_total
    if part_total:
        out["vanilla_part_match"] = round(part_hits / part_total, 3)
    if vanilla_total:
        out["vanilla_term_match"] = round(vanilla_hits / vanilla_total, 3)
    return out
