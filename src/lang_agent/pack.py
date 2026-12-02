"""輸出資源包 zip。"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path


def build_pack(out_path: Path, target: str, mods: dict[str, dict[str, str]], pack_format: int,
               description: str | None = None) -> Path:
    """mods: modid -> {key: 譯文}。回傳寫好的 zip 路徑。"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    meta = {"pack": {"pack_format": pack_format,
                     "description": description or f"自動翻譯語言包（{target}）"}}
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("pack.mcmeta", json.dumps(meta, ensure_ascii=False, indent=2))
        for modid, entries in sorted(mods.items()):
            z.writestr(f"assets/{modid}/lang/{target}.json",
                       json.dumps(entries, ensure_ascii=False, indent=2))
    return out_path
