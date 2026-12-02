"""Agent 可以呼叫的七個工具。每個工具都回傳 JSON 字串，錯誤也用 JSON 回報，不丟例外。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from langchain_core.tools import tool

from .lang_io import classify
from .pack import build_pack
from .session import Session
from .validate import check_batch


def _j(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False)


def _parse_translations(raw: Any) -> dict | None:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return None
        return data if isinstance(data, dict) else None
    return None


def build_tools(session: Session, ask_fn: Callable[[str], str]) -> list:
    cfg = session.config

    def counted(name: str):
        session.stats["tool_calls"] += 1

    @tool
    def inspect_path(path: str) -> str:
        """判斷使用者給的路徑是什麼：lang_file（單一語言檔）、mod_jar（單一模組 jar）、
        modpack_dir（模組包資料夾）、not_found 或 unknown。翻譯前一定要先呼叫這個。"""
        counted("inspect_path")
        info = classify(path)
        return _j(info)

    @tool
    def list_lang_files(path: str) -> str:
        """掃描路徑，列出所有可翻譯的模組語言檔（有 en_us.json 的）。
        每一筆有 file_id、modid、條目數、需要翻譯的條目數。之後的工具都用 file_id 指定檔案。"""
        counted("list_lang_files")
        session.scan(path)
        rows = [{"file_id": fid, "modid": s.mod.modid, "source": s.mod.origin, "total": len(s.source),
                 "to_translate": len(s.todo), "has_reference": bool(s.reference)}
                for fid, s in session.files.items()]
        out: dict[str, Any] = {"files": rows, "warnings": session.warnings}
        if not rows:
            out["message"] = "沒有任何可翻譯的語言檔。請不要再呼叫其他工具，直接用白話告訴使用者原因（見 warnings）並結束。"
        return _j(out)

    @tool
    def read_lang_file(file_id: str) -> str:
        """讀出某個語言檔「尚未翻譯」的下一批條目（每批約 15 筆）。已通過驗證的條目不會再出現，
        所以每次直接呼叫即可。回傳 entries（key→英文原文）、
        reference（key→參照語言既有譯文，沒有就不會出現）、remaining（還剩幾筆）。"""
        counted("read_lang_file")
        st = session.files.get(file_id)
        if st is None:
            return _j({"error": f"沒有這個 file_id：{file_id}", "available": list(session.files),
                       "hint": "file_id 要用 list_lang_files 回傳的值，不是路徑；如果 available 是空的，代表沒有可翻譯的檔案，請結束並回報使用者"})
        pending = st.pending()
        batch = pending[: cfg.batch_size]
        st.last_batch = list(batch)
        if not batch:
            return _j({"file_id": file_id, "entries": {}, "remaining": 0, "done": True,
                       "message": "這個檔案已經處理完，請換下一個檔案或呼叫 build_resource_pack"})
        out = {"file_id": file_id, "entries": {k: st.source[k] for k in batch},
               "remaining": len(pending), "done": False}
        refs = {k: st.reference[k] for k in batch if k in st.reference}
        if refs:
            out["reference"] = refs
        return _j(out)

    @tool
    def lookup_term(term: str) -> str:
        """用英文詞查原版 Minecraft 的官方譯名（術語庫）。遇到物品、方塊、生物、機器等專有名詞時先查，
        原版有的詞要沿用原版譯名以維持一致。"""
        counted("lookup_term")
        if not cfg.use_terms:
            return _j({"matches": [], "message": "術語檢索已停用"})
        if session.terms is None:
            return _j({"matches": [], "message": "術語庫不可用，請自行判斷"})
        rows = []
        for e in session.terms.search(term, 5):
            row = {"en": e.en, "target": e.target}
            if e.ref:
                row["reference"] = e.ref
            rows.append(row)
        return _j({"matches": rows})

    @tool
    def validate_translation(file_id: str, translations: Any) -> str:
        """提交一批譯文做驗證。translations 是 {key: 譯文} 物件，key 要用 read_lang_file 給的原 key。
        通過的條目會被存下；沒通過的會列出原因，請只針對那些 key 修正後再提交一次。
        檢查項目：key 完整、%s/%d/{0}/§a 等佔位符與格式碼數量要和原文一樣、沒有編號的 %s/%d 順序不可對調、不可空白。"""
        counted("validate_translation")
        session.stats["validations"] += 1
        st = session.files.get(file_id)
        if st is None:
            return _j({"error": f"沒有這個 file_id：{file_id}", "available": list(session.files)})
        data = _parse_translations(translations)
        if data is None:
            return _j({"error": "translations 必須是 {key: 譯文} 的 JSON 物件"})
        # 預期的 key：最近一次 read_lang_file 給的那批裡，還沒通過也沒放棄的
        pending = set(st.pending())
        expected = [k for k in st.last_batch if k in pending]
        if not expected:
            return _j({"error": "目前沒有待驗證的批次，請先呼叫 read_lang_file", "remaining": len(pending)})
        ok, bad = check_batch(st.source, expected, data)
        st.done.update(ok)
        gave_up = []
        for k, errs in list(bad.items()):
            if k not in st.source:
                continue
            st.attempts[k] = st.attempts.get(k, 0) + 1
            session.stats["rejected_entries"] += 1
            if st.attempts[k] > cfg.max_retries:
                st.failed[k] = errs
                gave_up.append(k)
                del bad[k]
        res: dict[str, Any] = {"accepted": len(ok), "rejected": bad, "remaining": len(st.pending())}
        if gave_up:
            res["gave_up"] = gave_up
            res["message"] = "這些 key 重試次數用完，會沿用英文原文並在報告中標示失敗，請繼續下一批"
        if not bad and not st.pending():
            res["done"] = True
        return _j(res)

    @tool
    def ask_user(question: str) -> str:
        """向使用者提問，等他回答。只在真的無法判斷時使用，例如同一個專有名詞有多種合理譯法、
        或原版術語庫與模組用法衝突。問題要具體，並附上你的建議答案。"""
        counted("ask_user")
        session.stats["ask_user"] += 1
        answer = ask_fn(question)
        return _j({"answer": answer})

    @tool
    def build_resource_pack(name: str = "translation_pack") -> str:
        """把所有已通過驗證的譯文打包成資源包 zip（含 pack.mcmeta 與 assets/<modid>/lang/<語言>.json）。
        還沒翻譯或翻譯失敗的條目會沿用英文原文。全部處理完後呼叫一次。"""
        counted("build_resource_pack")
        safe = "".join(c for c in name if c.isalnum() or c in "-_") or "translation_pack"
        return _j(finalize_pack(session, safe))

    return [inspect_path, list_lang_files, read_lang_file, lookup_term, validate_translation,
            ask_user, build_resource_pack]


def finalize_pack(session: Session, name: str = "translation_pack") -> dict:
    """組出每個模組的完整語言檔（key 集合與原檔一致）並寫成 zip。agent 呼叫，也供流程結束時補打包。"""
    if not session.files:
        return {"error": "沒有任何可翻譯的語言檔，所以不輸出資源包", "warnings": list(session.warnings)}
    mods: dict[str, dict[str, str]] = {}
    for fid, st in session.files.items():
        merged: dict[str, str] = {}
        for k, v in st.source.items():
            merged[k] = st.done.get(k, st.auto.get(k, v))
        # 同 modid 多個 jar 時，後面的併入同一份（key 以先出現者為準）
        base = mods.setdefault(st.mod.modid, {})
        for k, v in merged.items():
            base.setdefault(k, v)
    stem = name if name.endswith(session.target) else f"{name}_{session.target}"
    out = Path(session.config.output_dir) / f"{stem}.zip"
    build_pack(out, session.target, mods, session.config.pack_format)
    session.pack_path = str(out)
    return {"pack": str(out), "mods": len(mods), "files": session.summary()}
