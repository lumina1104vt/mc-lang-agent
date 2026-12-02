"""一次翻譯工作的狀態：輸入、進度、已通過的譯文、統計。工具都透過它讀寫。"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from .config import Config
from .lang_io import ModLang, discover
from .terms import TermLibrary
from .validate import has_letters


@dataclass
class FileState:
    mod: ModLang
    source: dict[str, str]
    reference: dict[str, str]          # 模組自帶的參照語言譯文（沒有就空）
    todo: list[str]                    # 需要交給模型翻譯的 key（依原檔順序）
    auto: dict[str, str]               # 不需翻譯、直接沿用原文的 key
    done: dict[str, str] = field(default_factory=dict)       # 通過驗證的譯文
    failed: dict[str, list[str]] = field(default_factory=dict)  # 重試用盡的 key -> 最後的錯誤
    attempts: dict[str, int] = field(default_factory=dict)   # key -> 已驗證失敗次數
    last_batch: list[str] = field(default_factory=list)      # 最近一次交給模型的那批 key

    def pending(self) -> list[str]:
        return [k for k in self.todo if k not in self.done and k not in self.failed]


@dataclass
class Session:
    config: Config
    target: str
    ref: str | None = None
    path: str = ""
    files: dict[str, FileState] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    terms: TermLibrary | None = None
    stats: dict[str, int] = field(default_factory=lambda: {"tool_calls": 0, "llm_calls": 0, "validations": 0,
                                                           "rejected_entries": 0, "ask_user": 0})
    pack_path: str | None = None
    scanned: set[str] = field(default_factory=set)
    started: float = field(default_factory=time.time)

    # --- 載入 ---
    def load_terms(self) -> str:
        if not self.config.use_terms:
            return "術語檢索已停用"
        self.terms = TermLibrary.load(self.config.assets_dir, self.target, self.ref,
                                      self.config.term_backend, self.config.index_dir)
        if self.terms is None:
            return f"找不到原版語言檔（assets 路徑：{self.config.assets_dir}），術語檢索不可用"
        return f"術語庫已載入，共 {len(self.terms.entries)} 筆"

    def scan(self, path: str) -> None:
        if path in self.scanned:      # 同一個路徑不重複掃描（否則警告會重複）
            return
        self.scanned.add(path)
        self.path = path
        mods, warns = discover(path)
        self.warnings += warns
        for m in mods:
            if "en_us" not in m.files:
                self.warnings.append(f"{m.file_id}：沒有 en_us.json，略過")
                continue
            try:
                src = m.read("en_us") or {}
                ref = (m.read(self.ref) if self.ref else None) or {}
            except Exception as e:  # 壞掉的語言檔不讓整個流程中斷
                self.warnings.append(f"{m.file_id}：讀取失敗（{e}）")
                continue
            if not src:
                self.warnings.append(f"{m.file_id}：en_us.json 是空的，略過")
                continue
            auto = {k: v for k, v in src.items() if not has_letters(v)}
            todo = [k for k, v in src.items() if k not in auto]
            self.files[m.file_id] = FileState(m, src, ref, todo, auto)

    # --- 統計 ---
    def summary(self) -> list[dict]:
        rows = []
        for fid, st in self.files.items():
            rows.append({
                "file_id": fid, "modid": st.mod.modid, "total": len(st.source),
                "translated": len(st.done), "auto_kept": len(st.auto),
                "failed": len(st.failed), "pending": len(st.pending()),
            })
        return rows
