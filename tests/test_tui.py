import asyncio
import json
import zipfile

from fakes import FakeToolModel, good_policy
from lang_agent.tui import LangAgentApp


def test_tui_asks_then_runs_and_reports(config, jar, vanilla_assets):
    async def go():
        app = LangAgentApp(config, llm=FakeToolModel(responder=good_policy(str(jar))))
        async with app.run_test() as pilot:
            async def answer(text):
                for _ in range(100):
                    await pilot.pause(0.05)
                    box = app.query_one("#input")
                    if not box.disabled:
                        break
                box.value = text
                await pilot.press("enter")
            await answer(str(jar))
            await answer("繁體中文")
            await answer("簡體中文")
            for _ in range(200):
                await pilot.pause(0.05)
                if app.result is not None:
                    break
        return app
    app = asyncio.run(go())
    assert app.result and app.result["ok"]
    with zipfile.ZipFile(app.result["pack"]) as z:
        assert "assets/examplemod/lang/zh_tw.json" in z.namelist()


def test_tui_ask_user_tool_reaches_the_input_box(config, jar, vanilla_assets):
    from fakes import call
    from langchain_core.messages import AIMessage, ToolMessage
    seen = {}

    def responder(messages):
        last = messages[-1]
        if not isinstance(last, ToolMessage):
            return call("ask_user", question="Ruby 要譯成什麼？")
        seen["answer"] = last.content
        return AIMessage(content="好")

    async def go():
        app = LangAgentApp(config, path=str(jar), lang="zh_tw", ref="", llm=FakeToolModel(responder=responder))
        async with app.run_test() as pilot:
            async def answer(text):
                for _ in range(100):
                    await pilot.pause(0.05)
                    if not app.query_one("#input").disabled:
                        break
                app.query_one("#input").value = text
                await pilot.press("enter")
            await answer("")          # 參照語言略過
            await answer("紅寶石")     # 回答 ask_user
            for _ in range(200):
                await pilot.pause(0.05)
                if app.result is not None:
                    break
    asyncio.run(go())
    assert "紅寶石" in seen["answer"]
