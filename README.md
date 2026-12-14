# Minecraft 模組語言檔翻譯 Agent

給一個路徑和目標語言，Agent 自行判斷這是單一語言檔、模組 jar 或整個模組包資料夾，把 `en_us.json` 翻成目標語言，術語沿用原版 Minecraft 譯名，並用程式規則驗證佔位符與格式碼，最後輸出可直接放進遊戲的資源包 zip（`assets/<modid>/lang/<語言>.json`）。

作業 2：LangChain tool-calling Agent（ReAct：模型決定 Tool Call → Observation → 下一步）+ 7 個 Tool + 自訂系統提示詞 + Textual TUI + Podman。

交件文件在 `documents/`：[HW3 實驗報告](documents/hw3-report.md)、[HW3 實驗設計與完整數據](documents/hw3-experiment.md)、[Tool 定義](documents/tools.md)、[設計說明（架構、技術選用、錯誤處理）](documents/design-notes.md)、[提示詞設計](documents/prompt-design.md)、[失敗情境](documents/failure-cases.md)、[執行追蹤](documents/execution-trace.md)、[測試資料與結果](documents/test-results.md)。測試案例在 `documents/test-cases.json`，測試資料在 `data/samples/`。

## 系統需求

- Podman
- 一台 OpenAI 相容的 LLM server（例如 Ollama 的 `/v1` 端點，預設模型 `dsv4p-qwen3.5:9b`，需支援 tool calling）
- 要用原版術語庫：launcher 的 `assets` 資料夾（含 `indexes/` 與 `objects/`，例如 Prism Launcher 的 `assets`），或直接放有 `en_us.json` 與目標語言 `.json` 的資料夾。新版的 `en_us.json` 在遊戲本體 client jar 裡，要把 `minecraft-<版本>-client.jar` 一起放進 assets 資料夾（Prism：`libraries/com/mojang/minecraft/<版本>/`），程式會自動從 jar 讀取。原版語言檔不放進 repo。

## 安裝與設定

```bash
cp .env.example .env
# 編輯 .env，填入 LLM_API_BASE 與 LLM_MODEL
podman build -t mc-lang-agent -f Containerfile .
```

## 執行（TUI）

```bash
mkdir -p output
podman run -it --rm --env-file .env \
  -v /path/to/modpack-or-jar:/app/input:ro,Z \
  -v /path/to/launcher/assets:/app/assets:ro,Z \
  -v ./output:/app/output:Z \
  mc-lang-agent
```

啟動後依序輸入：

1. 路徑，容器內是 `/app/input`（或其中的子路徑，例如 `/app/input/mods`）
2. 目標語言：`繁體中文`、`zh_tw`、`日文`…
3. 參照語言（可選，直接按 Enter 略過）：用該語言既有的譯文輔助理解含義，來源是模組自帶的該語言檔與原版語言檔；輸出仍是單一目標語言

Agent 的每一步（模型呼叫、Tool 與結果）會即時顯示；遇到不確定的術語會在輸入框上方提問；結束後顯示每個模組的翻譯／失敗／未處理數量、模型與工具呼叫次數，以及輸出的 zip 路徑。把 zip 放進遊戲的 `resourcepacks/` 並在遊戲內啟用。

純文字模式（不開 TUI，評估與除錯用）：

```bash
podman run -it --rm --env-file .env -v ... mc-lang-agent \
  python -m lang_agent --plain --path /app/input --lang zh_tw --ref zh_cn
```

## 環境變數

| 變數 | 說明 | 預設 |
| --- | --- | --- |
| `LLM_API_BASE` | LLM server 位址，結尾 `/v1` | `http://localhost:11434/v1` |
| `LLM_MODEL` | 模型名稱 | `dsv4p-qwen3.5:9b` |
| `LLM_API_KEY` | API key | `not-needed` |
| `MAX_OUTPUT_TOKENS` | 模型單次輸出上限（擋住無限重複輸出） | `4096` |
| `LLM_TIMEOUT` | 單次模型請求逾時（秒） | `300` |
| `MAX_RETRIES` | 每個 key 驗證失敗後最多重譯幾次，`0` = 只驗證不重試 | `3` |
| `BATCH_SIZE` | 每批交給模型的條目數 | `15` |
| `MAX_STEPS` | Agent 最多步數 | `300` |
| `USE_TERMS` | 是否使用原版術語庫 | `true` |
| `TERM_BACKEND` | `chroma`（embedding）或 `lexical`（字詞比對，不需 embedding 模型） | `chroma` |
| `PACK_FORMAT` | `pack.mcmeta` 的 `pack_format`（1.20.1 為 15） | `15` |
| `ASSETS_DIR` / `OUTPUT_DIR` / `INDEX_DIR` | 容器內路徑 | `/app/assets` `/app/output` `/app/index` |

## 運作流程

1. `inspect_path` 判斷輸入類型 → `list_lang_files` 列出所有有 `en_us.json` 的模組。
2. 對每個語言檔：`read_lang_file` 讀一批（預設 15 筆）→ `lookup_term` 查原版譯名 → 模型翻譯 → `validate_translation` 驗證。
3. 驗證不過的 key 附原因退回，模型只重譯那些 key；超過 `MAX_RETRIES` 的 key 沿用原文並標示失敗。
4. `build_resource_pack` 輸出 zip：key 集合與原檔一致，沒翻到的沿用原文。
5. Agent 中途失敗時，只要有譯文通過驗證，流程仍會補打包；一筆都沒有就不輸出。

驗證規則（`src/lang_agent/validate.py`）：`%s`、`%d`、`%1$s`、`%.1f`、`%%`、`{0}`、`{name}`、`§a` 色碼、`$(…)`、換行的數量都要與原文相同；譯文不可為空。

## 測試

```bash
pip install -r requirements-dev.txt
PYTHONPATH=src python -m pytest -q tests
```

不需要真的模型：Tool、驗證、輸入判斷、術語庫、資源包、Agent 迴圈（用腳本化的假模型）、TUI（Textual pilot）、評估指標都有測試。

真實模型的批次測試（12 個案例，指標寫入 `documents/results/<tag>/`）：

```bash
podman run -it --rm --env-file .env -v /path/to/assets:/app/assets:ro,Z -v ./documents/results:/app/documents/results:Z \
  mc-lang-agent python -m lang_agent.eval_cases --tag baseline
# 只跑部分案例：--only T01,T02；關閉術語庫：--no-terms；不重試：--retries 0
```

重新產生測試資料：`python scripts/make_samples.py`。

## 目錄

```
src/lang_agent/   程式碼（見 documents/design-notes.md）
tests/            自動化測試
data/samples/     測試用語言檔與 jar
documents/        交件文件、test-cases.json、results/
scripts/          產生測試資料
Containerfile  requirements.txt  .env.example
```

## 已知限制

- 只處理 JSON 語言檔（1.13 以後的格式），不處理舊版 `.lang`、書本、材質或寫在程式碼／KubeJS 腳本裡的文字。
- 小模型的翻譯品質無法由規則判斷，驗證只保證格式與完整性；術語是否合適靠術語庫與參照語言輔助。
- 同類型的未編號格式符（例如四個 `%s`）被調換順序，規則驗證抓不到（見 `documents/failure-cases.md` 失敗 5）。
- 整個模組包的處理時間與模型速度成正比。
