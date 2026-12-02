# Tool 定義

Agent 是 LangChain 1.x 的 tool-calling Agent（`langchain.agents.create_agent`，ReAct 迴圈）：模型每一步決定要呼叫哪個 Tool，Tool 的結果再回到模型。所有 Tool 都回傳 JSON 字串，錯誤也用 JSON 回報（`error` 欄位），不丟例外，讓模型能讀到原因後自己修正。程式在 `src/lang_agent/tools.py`。

## 1. `inspect_path`

| 項目 | 內容 |
| --- | --- |
| 目的 | 判斷使用者給的路徑是什麼，讓使用者不必先指定範圍 |
| 輸入 | `path`：檔案或資料夾路徑 |
| 輸出 | `{"kind": ..., "path": ...}`；`kind` 為 `lang_file`（單一 .json）、`mod_jar`（.jar / .zip）、`modpack_dir`（有 jar、`mods/` 或 `assets/` 的資料夾）、`not_found`、`unknown` |
| Error Handling | 路徑不存在回 `not_found`，不認得的檔案回 `unknown`，由模型決定是否告知使用者 |

## 2. `list_lang_files`

| 項目 | 內容 |
| --- | --- |
| 目的 | 掃描路徑，列出所有可翻譯（有 `en_us.json`）的模組語言檔 |
| 輸入 | `path` |
| 輸出 | `files`：每筆有 `file_id`、`modid`、`source`（來源 jar）、`total`、`to_translate`（扣掉不含字母、直接沿用的條目）、`has_reference`；`warnings`：被略過的原因 |
| Error Handling | 壞掉的 jar、JSON 格式錯誤、沒有 `en_us.json`、`en_us.json` 是空的，都只加入 `warnings` 並略過該檔，不中斷整批；同一個 modid 出現在多個 jar 時 `file_id` 會加 `#2` 區分 |

## 3. `read_lang_file`

| 項目 | 內容 |
| --- | --- |
| 目的 | 讀出某個檔案「尚未處理」的下一批條目（預設每批 15 筆，`BATCH_SIZE`） |
| 輸入 | `file_id` |
| 輸出 | `entries`（key → 英文原文）、`reference`（若有參照語言，key → 該模組自帶的既有譯文）、`remaining`、`done` |
| Error Handling | `file_id` 不存在時回 `error` 並列出可用的 `file_id`；全部處理完時回 `done: true` 並提示換下一個檔案或打包 |

## 4. `lookup_term`

| 項目 | 內容 |
| --- | --- |
| 目的 | 用英文詞檢索原版 Minecraft 語言檔（術語庫，RAG），回傳原版對該詞的目標語言譯名（與參照語言譯名） |
| 輸入 | `term`：英文詞或短語 |
| 輸出 | `matches`：最多 5 筆 `{en, target, reference?}` |
| Error Handling | 術語檢索停用（`USE_TERMS=false`）或找不到原版語言檔時回空的 `matches` 加說明訊息，不丟錯誤，模型自行判斷 |

術語庫來源：使用者提供的 launcher assets 資料夾（`indexes/` + `objects/`），或直接放 `en_us.json`、`<目標語言>.json` 的資料夾；不放進 repo。檢索後端預設為 Chroma（embedding），`TERM_BACKEND=lexical` 可改用不需 embedding 模型的字詞比對。

## 5. `validate_translation`

| 項目 | 內容 |
| --- | --- |
| 目的 | 提交一批譯文做規則驗證；通過的條目存入工作階段，沒通過的退回並說明原因 |
| 輸入 | `file_id`、`translations`（`{key: 譯文}`，也接受 JSON 字串） |
| 輸出 | `accepted`（通過數）、`rejected`（`{key: [錯誤原因]}`）、`remaining`、可能有 `gave_up`、`done` |
| 檢查項目 | 譯文是字串且不是空白；`%s`、`%d`、`%1$s`、`%.1f`、`%%`、`{0}`、`{name}`、`§a` 色碼、Patchouli 的 `$(…)`、換行的數量都要與原文相同；沒有編號的格式符若類型不同（如 `%s` 與 `%d`），順序也要與原文相同（同類型調換順序無法偵測，見失敗情境）；key 必須在最近一次 `read_lang_file` 給的那批裡，漏掉的 key 也算失敗 |
| Error Handling | 每個 key 失敗超過 `MAX_RETRIES` 次就放棄：該 key 沿用英文原文、報告中標示失敗，並告訴模型繼續下一批（避免無限重試）；`translations` 不是物件、沒先呼叫 `read_lang_file` 都回 `error` |

## 6. `ask_user`

| 項目 | 內容 |
| --- | --- |
| 目的 | 遇到無法判斷的專有名詞時向使用者提問 |
| 輸入 | `question`：具體的問題，附建議答案 |
| 輸出 | `{"answer": 使用者的回答}` |
| Error Handling | TUI 把問題顯示在輸入框上方並暫停 Agent，使用者回答後才繼續；純文字模式（評估用）由案例檔的 `user_answers` 提供答案 |

## 7. `build_resource_pack`

| 項目 | 內容 |
| --- | --- |
| 目的 | 把所有已通過的譯文打包成資源包 zip |
| 輸入 | `name`（只保留英數、`-`、`_`） |
| 輸出 | `pack`（zip 路徑）、`mods`、各檔案進度；zip 內有 `pack.mcmeta` 與 `assets/<modid>/lang/<語言>.json` |
| Error Handling | 每個語言檔的 key 集合與原檔一致：沒翻譯到、翻譯失敗的條目沿用英文原文，不含字母的條目沿用原值；沒有任何可翻譯的檔案時回 `error`、不輸出資源包；檔名若已以語言代碼結尾就不再重複加 |

## Agent 以外的保護

- 步數上限：`MAX_STEPS` 對應 LangGraph 的 `recursion_limit`。
- 模型輸出上限與請求逾時：`MAX_OUTPUT_TOKENS`、`LLM_TIMEOUT`（小模型偶爾會無限重複輸出）。
- Agent 中途失敗（逾時、連線失敗、步數用完）或忘了打包時，流程會用目前已通過的譯文補打包，並在報告中標示。
