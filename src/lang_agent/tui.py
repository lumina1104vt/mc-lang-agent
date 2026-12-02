"""Textual TUI：先問路徑、目標語言、參照語言，然後即時顯示 Agent 每一步，最後印出結果報告。"""
from __future__ import annotations

import queue

from rich.text import Text
from textual import work
from textual.app import App, ComposeResult
from textual.widgets import Footer, Header, Input, RichLog, Static

from . import lang_codes
from .agent import run
from .cli import format_event, report_lines
from .config import Config
from .session import Session

COLORS = {"llm": "cyan", "tool": "green", "error": "bold red", "info": "yellow"}


class LangAgentApp(App):
    TITLE = "Minecraft 模組語言檔翻譯 Agent"
    CSS = """
    #log { height: 1fr; border: round $primary; }
    #prompt { height: auto; padding: 0 1; color: $warning; }
    """
    BINDINGS = [("ctrl+c", "quit", "離開")]

    def __init__(self, cfg: Config | None = None, path: str | None = None, lang: str | None = None,
                 ref: str | None = None, llm=None):
        super().__init__()
        self.cfg = cfg or Config()
        self.init = {"path": path, "lang": lang, "ref": ref}
        self.llm = llm
        self._answers: queue.Queue[str] = queue.Queue()
        self.result: dict | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield RichLog(id="log", wrap=True, markup=False)
        yield Static("", id="prompt")
        yield Input(id="input", placeholder="在這裡輸入後按 Enter", disabled=True)
        yield Footer()

    def on_mount(self) -> None:
        self.pipeline()

    # --- 與 worker thread 溝通 ---
    def ask(self, question: str) -> str:
        """在 worker thread 裡呼叫：顯示問題、等使用者在輸入框回答。"""
        self.call_from_thread(self._open_prompt, question)
        answer = self._answers.get()
        self.call_from_thread(self._close_prompt, answer)
        return answer

    def _open_prompt(self, question: str) -> None:
        self.query_one("#prompt", Static).update(question)
        box = self.query_one("#input", Input)
        box.disabled = False
        box.value = ""
        box.focus()

    def _close_prompt(self, answer: str) -> None:
        self.query_one("#prompt", Static).update("")
        self.query_one("#input", Input).disabled = True
        self.query_one("#log", RichLog).write(Text(f"你：{answer}", style="bold"))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self._answers.put(event.value.strip())

    def _log(self, text: str, style: str = "") -> None:
        self.query_one("#log", RichLog).write(Text(text, style=style))

    # --- 主流程 ---
    @work(thread=True)
    def pipeline(self) -> None:
        log = lambda t, s="": self.call_from_thread(self._log, t, s)  # noqa: E731
        path = self.init["path"] or self.ask("要翻譯的路徑（語言檔、模組 jar 或模組包資料夾）：")
        target = lang_codes.normalize(self.init["lang"] or "")
        while target is None:
            target = lang_codes.normalize(self.ask("目標語言（例如 繁體中文 或 zh_tw）："))
            if target is None:
                log("看不懂這個語言，請再輸入一次", "red")
        ref = lang_codes.normalize(self.init["ref"]) if self.init["ref"] else None
        if not self.init["ref"]:
            a = self.ask("參照語言（用該語言既有譯文輔助理解含義，可直接按 Enter 略過）：")
            ref = lang_codes.normalize(a) if a else None
        log(f"路徑：{path}｜目標：{lang_codes.display(target)}｜參照：{lang_codes.display(ref) if ref else '無'}", "bold")

        session = Session(config=self.cfg, target=target, ref=ref, path=path)
        session.scan(path)
        log(f"掃描到 {len(session.files)} 個可翻譯的語言檔" + (f"，{len(session.warnings)} 則警告" if session.warnings else ""))

        def on_event(e: dict) -> None:
            self.call_from_thread(self._log, format_event(e), COLORS.get(e["type"], ""))

        self.result = run(session, self.ask, on_event, llm=self.llm)
        log("─" * 40)
        for line in report_lines(self.result):
            log(line, "bold green" if line.startswith("輸出") else "")
        log("完成。按 Ctrl+C 離開。", "bold")
