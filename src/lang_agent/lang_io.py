"""判斷輸入路徑、找出語言檔、讀取內容。

支援三種輸入（由 classify 自動判斷）：
- lang_file：單一 .json 語言檔
- mod_jar：單一模組 jar（內含 assets/<modid>/lang/*.json）
- modpack_dir：模組包資料夾（底下有 jar，或有 mods/ 子資料夾，或是解開的 assets/）
"""
from __future__ import annotations

import json
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

_LANG_RE = re.compile(r"^assets/([^/]+)/lang/([^/]+)\.json$", re.IGNORECASE)


class LangFileError(Exception):
    pass


def parse_lang_json(raw: bytes | str) -> dict[str, str]:
    """讀語言檔 JSON。有 BOM 或值不是字串時盡量處理，真的壞掉才丟 LangFileError。"""
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8-sig", errors="replace")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise LangFileError(f"JSON 格式錯誤：{e}") from e
    if not isinstance(data, dict):
        raise LangFileError("語言檔最外層必須是物件")
    return {str(k): v for k, v in data.items() if isinstance(v, str)}


@dataclass
class ModLang:
    """一個模組的語言檔來源。files 是 語言代碼 -> 讀取位置。"""

    file_id: str                 # 給模型用的短 id，例如 "examplemod"
    modid: str
    origin: str                  # 人看的來源（jar 檔名或資料夾）
    files: dict[str, tuple[str, str]] = field(default_factory=dict)  # lang -> (container, member)

    def read(self, lang: str) -> dict[str, str] | None:
        loc = self.files.get(lang)
        if loc is None:
            return None
        container, member = loc
        if member == "":
            return parse_lang_json(Path(container).read_bytes())
        with zipfile.ZipFile(container) as z:
            return parse_lang_json(z.read(member))


def classify(path: str) -> dict:
    p = Path(path)
    if not p.exists():
        return {"kind": "not_found", "path": path}
    if p.is_file():
        if p.suffix.lower() == ".json":
            return {"kind": "lang_file", "path": path}
        if p.suffix.lower() in (".jar", ".zip"):
            return {"kind": "mod_jar", "path": path}
        return {"kind": "unknown", "path": path}
    if (p / "assets").is_dir() or any(p.glob("*.jar")) or (p / "mods").is_dir():
        return {"kind": "modpack_dir", "path": path}
    # 一個直接放 json 的資料夾
    if any(p.glob("*.json")):
        return {"kind": "modpack_dir", "path": path}
    return {"kind": "unknown", "path": path}


def _scan_jar(jar: Path) -> dict[str, dict[str, tuple[str, str]]]:
    found: dict[str, dict[str, tuple[str, str]]] = {}
    try:
        with zipfile.ZipFile(jar) as z:
            for name in z.namelist():
                m = _LANG_RE.match(name)
                if m:
                    found.setdefault(m.group(1), {})[m.group(2).lower()] = (str(jar), name)
    except zipfile.BadZipFile:
        pass
    return found


def _scan_assets_dir(root: Path) -> dict[str, dict[str, tuple[str, str]]]:
    found: dict[str, dict[str, tuple[str, str]]] = {}
    for f in root.glob("assets/*/lang/*.json"):
        modid = f.parent.parent.name
        found.setdefault(modid, {})[f.stem.lower()] = (str(f), "")
    return found


def discover(path: str) -> tuple[list[ModLang], list[str]]:
    """回傳 (找到的模組語言檔, 讀取時的警告)。同一個 modid 出現在多個 jar 時 file_id 會加上 jar 名。"""
    info = classify(path)
    kind = info["kind"]
    p = Path(path)
    sources: list[tuple[str, dict[str, dict[str, tuple[str, str]]]]] = []
    warnings: list[str] = []

    if kind == "lang_file":
        modid = p.parent.parent.name if p.parent.name == "lang" else "custom"
        sources.append((p.name, {modid: {p.stem.lower(): (str(p), "")}}))
    elif kind == "mod_jar":
        sources.append((p.name, _scan_jar(p)))
    elif kind == "modpack_dir":
        jars = list(p.glob("*.jar"))
        if (p / "mods").is_dir():
            jars += list((p / "mods").glob("*.jar"))
        jars.sort()
        for jar in jars:
            sources.append((jar.name, _scan_jar(jar)))
        if (p / "assets").is_dir():
            sources.append((p.name, _scan_assets_dir(p)))
        for j in p.glob("*.json"):
            sources.append((j.name, {"custom": {j.stem.lower(): (str(j), "")}}))
    else:
        return [], [f"無法辨識的輸入：{kind}"]

    mods: list[ModLang] = []
    seen: dict[str, int] = {}
    for origin, by_mod in sources:
        for modid, files in sorted(by_mod.items()):
            n = seen.get(modid, 0)
            seen[modid] = n + 1
            fid = modid if n == 0 else f"{modid}#{n + 1}"
            mods.append(ModLang(file_id=fid, modid=modid, origin=origin, files=files))
    return mods, warnings
