"""術語庫：原版 Minecraft 的語言檔。

給一個英文詞，回傳原版裡相近條目的「英文 → 目標語言（→ 參照語言）」對照。
原版語言檔由使用者提供的 assets 路徑讀入，不放進 repo。
"""
from __future__ import annotations

import json
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

from .lang_io import parse_lang_json


@dataclass
class TermEntry:
    key: str
    en: str
    target: str
    ref: str | None = None


def _read_lang_from_assets(assets_dir: Path, lang: str) -> dict[str, str] | None:
    """從 launcher 的 assets（indexes + objects）或直接放的 json 取得原版語言檔。"""
    idx_dir = assets_dir / "indexes"
    if idx_dir.is_dir():
        indexes = sorted(idx_dir.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
        for idx in indexes:
            try:
                objs = json.loads(idx.read_text(encoding="utf-8")).get("objects", {})
            except (json.JSONDecodeError, OSError):
                continue
            entry = objs.get(f"minecraft/lang/{lang}.json")
            if entry:
                h = entry["hash"]
                f = assets_dir / "objects" / h[:2] / h
                if f.is_file():
                    return parse_lang_json(f.read_bytes())
    for f in [assets_dir / f"{lang}.json", *assets_dir.rglob(f"{lang}.json")]:
        if f.is_file():
            return parse_lang_json(f.read_bytes())
    # 新版 Minecraft 的 en_us 在 client jar 裡，不在 assets 索引：到資料夾內的 jar 找
    for jar in sorted(assets_dir.rglob("*.jar")):
        try:
            with zipfile.ZipFile(jar) as z:
                name = f"assets/minecraft/lang/{lang}.json"
                if name in z.namelist():
                    return parse_lang_json(z.read(name))
        except (zipfile.BadZipFile, OSError):
            continue
    return None


class TermLibrary:
    def __init__(self, entries: list[TermEntry], backend: str = "chroma", index_dir: str | None = None):
        self.entries = entries
        self.backend = backend
        self._chroma = None
        if backend == "chroma" and entries:
            self._build_chroma(index_dir)

    @classmethod
    def load(cls, assets_dir: str, target: str, ref: str | None, backend: str = "chroma",
             index_dir: str | None = None) -> "TermLibrary | None":
        root = Path(assets_dir)
        if not root.is_dir():
            return None
        en = _read_lang_from_assets(root, "en_us")
        tgt = _read_lang_from_assets(root, target)
        if not en or not tgt:
            return None
        ref_map = _read_lang_from_assets(root, ref) if ref else None
        entries = [TermEntry(k, v, tgt[k], (ref_map or {}).get(k)) for k, v in en.items() if k in tgt]
        return cls(entries, backend, index_dir)

    # --- 檢索 ---
    def _build_chroma(self, index_dir: str | None) -> None:
        import chromadb
        client = chromadb.PersistentClient(path=index_dir) if index_dir else chromadb.EphemeralClient()
        try:
            client.delete_collection("vanilla_terms")
        except Exception:
            pass
        col = client.create_collection("vanilla_terms")
        short = [(i, e) for i, e in enumerate(self.entries) if len(e.en) <= 80]
        for s in range(0, len(short), 500):
            chunk = short[s:s + 500]
            col.add(ids=[str(i) for i, _ in chunk], documents=[e.en for _, e in chunk])
        self._chroma = col

    @staticmethod
    def _tokens(text: str) -> set[str]:
        return set(re.findall(r"[a-z0-9]+", text.lower()))

    def _lexical(self, term: str, k: int) -> list[TermEntry]:
        q = self._tokens(term)
        if not q:
            return []
        scored = []
        for e in self.entries:
            t = self._tokens(e.en)
            if not t:
                continue
            inter = len(q & t)
            if inter:
                # 命中比例高、條目短的優先（短條目多半是名詞）
                scored.append((inter / len(q | t), -len(e.en), e))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return [e for _, _, e in scored[:k]]

    def search(self, term: str, k: int = 5) -> list[TermEntry]:
        if self._chroma is not None:
            res = self._chroma.query(query_texts=[term], n_results=k)
            return [self.entries[int(i)] for i in res["ids"][0]]
        return self._lexical(term, k)
