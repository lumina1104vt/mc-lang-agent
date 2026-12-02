"""不需要真的模型的假 chat model：由一個 responder 函式決定每一步回什麼。"""
from __future__ import annotations

import json
import uuid
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult


class FakeToolModel(BaseChatModel):
    responder: Any = None

    @property
    def _llm_type(self) -> str:
        return "fake-tool-model"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        return ChatResult(generations=[ChatGeneration(message=self.responder(messages))])


def call(tool_name: str, **args) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": tool_name, "args": args, "id": uuid.uuid4().hex[:8]}])


def good_policy(path: str, translate=lambda v: "譯:" + v):
    """照流程走：inspect → list → 逐檔 read/validate → build pack → 結束。"""
    state = {"files": None, "i": 0, "last_entries": None}

    def responder(messages):
        last = messages[-1]
        if not isinstance(last, ToolMessage):
            return call("inspect_path", path=path)
        data = json.loads(last.content) if last.content.startswith("{") else {}
        if last.name == "inspect_path":
            return call("list_lang_files", path=path)
        if last.name == "list_lang_files":
            state["files"] = [f["file_id"] for f in data["files"]]
            if not state["files"]:
                return AIMessage(content="找不到可翻譯的語言檔，沒有輸出資源包")
            return call("read_lang_file", file_id=state["files"][0])
        if last.name == "read_lang_file":
            if data.get("done") or not data.get("entries"):
                state["i"] += 1
                if state["i"] >= len(state["files"]):
                    return call("build_resource_pack", name="pack")
                return call("read_lang_file", file_id=state["files"][state["i"]])
            return call("validate_translation", file_id=data["file_id"],
                        translations={k: translate(v) for k, v in data["entries"].items()})
        if last.name == "validate_translation":
            return call("read_lang_file", file_id=state["files"][state["i"]])
        if last.name == "build_resource_pack":
            return AIMessage(content="完成")
        return AIMessage(content="？")
    return responder
