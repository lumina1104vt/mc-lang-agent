"""LangChain tool-calling ReAct Agent：模型決定呼叫哪個工具，工具結果再回到模型。"""
from __future__ import annotations

import json
from typing import Any, Callable

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, ToolMessage
from langchain_openai import ChatOpenAI

from .lang_codes import display
from .session import Session
from .tools import build_tools, finalize_pack

SYSTEM_PROMPT = """你是 Minecraft 模組語言檔翻譯助手。你的工作是把英文語言檔（en_us.json）翻譯成指定語言，
並確保術語一致、格式不被破壞。你只能透過工具做事，不要憑空編造檔案內容。

目標語言：{target}
參照語言：{ref}

工作流程（照順序做）：
1. 呼叫 inspect_path 判斷使用者給的路徑是語言檔、模組 jar 還是模組包資料夾。
2. 呼叫 list_lang_files 列出所有要翻譯的語言檔，記下每個 file_id。
3. 對每個 file_id 重複：
   a. read_lang_file(file_id) 讀一批待翻譯條目。
   b. 遇到物品、方塊、生物、機器等專有名詞，先用 lookup_term 查原版譯名，原版有的詞一律沿用，同一個詞全檔只用一種譯法。
      如果這批有 reference（參照語言的既有譯文），把它當作理解原意的參考，但輸出仍然是目標語言。
   c. 把整批翻成目標語言，用 validate_translation(file_id, translations) 提交，translations 是 {{原 key: 譯文}}。
   d. 如果有 rejected，只針對被退回的 key 依錯誤原因修正後再提交；通過後再 read_lang_file 讀下一批，直到 remaining 為 0。
4. 所有檔案處理完，呼叫一次 build_resource_pack 輸出資源包，然後用一兩句話回報結果。

翻譯規則：
- %s、%d、%1$s、{{0}}、§a 色碼、$(…)、換行都要原樣保留，數量不能增減。
  沒有編號的 %s、%d 依出現順序代入參數，順序不可對調；語序需要調整時，改用有編號的 %1$s、%2$s。
- key 要原封不動，不要翻譯 key，不要新增或漏掉 key。
- 品牌、模組名、單位縮寫（例如 FE、RF、mB）保持原文。
- 真的無法判斷（同一個詞有多種合理譯法、與原版用法衝突）才呼叫 ask_user，問題要具體並附上你的建議。
- 不要重複呼叫已經完成的檔案。
- 如果 list_lang_files 回報沒有可翻譯的檔案，不要再呼叫其他工具，直接告訴使用者原因並結束。"""


def build_llm(cfg) -> ChatOpenAI:
    return ChatOpenAI(model=cfg.llm_model, base_url=cfg.llm_api_base, api_key=cfg.llm_api_key,
                      max_tokens=cfg.max_output_tokens, timeout=cfg.llm_timeout, temperature=0.2, max_retries=1)


def build_agent(session: Session, ask_fn: Callable[[str], str], llm=None):
    llm = llm or build_llm(session.config)
    prompt = SYSTEM_PROMPT.format(target=display(session.target),
                                  ref=display(session.ref) if session.ref else "無")
    return create_agent(llm, build_tools(session, ask_fn), system_prompt=prompt)


def _short(text: str, n: int = 400) -> str:
    return text if len(text) <= n else text[:n] + f"…（共 {len(text)} 字）"


def run(session: Session, ask_fn: Callable[[str], str], on_event: Callable[[dict], None] | None = None,
        llm=None) -> dict:
    """跑完整個翻譯。回傳 {ok, error, pack, summary, stats}。
    就算 Agent 中途失敗或忘了打包，也會用目前已通過的譯文補打包，不讓已完成的工作白費。"""
    emit = on_event or (lambda e: None)
    emit({"type": "info", "text": session.load_terms()})
    agent = build_agent(session, ask_fn, llm)
    request = f"請把這個路徑的語言檔翻譯成{display(session.target)}：{session.path}"
    error = None
    try:
        for chunk in agent.stream({"messages": [("user", request)]},
                                  config={"recursion_limit": session.config.max_steps},
                                  stream_mode="updates"):
            for _node, upd in chunk.items():
                for m in (upd or {}).get("messages", []):
                    if isinstance(m, AIMessage):
                        session.stats["llm_calls"] += 1
                        emit({"type": "llm", "text": _short(m.content if isinstance(m.content, str) else str(m.content)),
                              "tool_calls": [{"name": c["name"], "args": _short(json.dumps(c["args"], ensure_ascii=False), 300)}
                                             for c in m.tool_calls]})
                    elif isinstance(m, ToolMessage):
                        emit({"type": "tool", "name": m.name, "text": _short(str(m.content))})
    except Exception as e:  # 逾時、連線失敗、步數用完…都走這裡
        error = f"{type(e).__name__}: {e}"
        emit({"type": "error", "text": error})
    fallback = False
    if session.pack_path is None and any(st.done for st in session.files.values()):
        finalize_pack(session)
        fallback = True
        emit({"type": "info", "text": "Agent 沒有自己打包，已用目前通過驗證的譯文補打包"})
    return {"ok": error is None and session.pack_path is not None, "error": error, "pack": session.pack_path,
            "fallback_pack": fallback, "summary": session.summary(), "stats": dict(session.stats),
            "warnings": list(session.warnings)}
