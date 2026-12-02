# 設計說明

## 架構

```
使用者（TUI，podman run -it）
  │  路徑、目標語言、參照語言
  │  ask_user 提問
LangChain Agent（ReAct，Ollama dsv4p-qwen3.5:9b）
  ├─ inspect_path / list_lang_files / read_lang_file
  ├─ lookup_term（原版語言檔 RAG）
  ├─ validate_translation（key／佔位符／格式碼）
  │    └─ 未通過 → 錯誤訊息回到 Agent 重新翻譯（有重試上限）
  └─ build_resource_pack → 資源包 zip
```

| 檔案 | 責任 |
| --- | --- |
| `lang_io.py` | 判斷輸入類型、掃描 jar／資料夾、讀語言檔 |
| `session.py` | 一次工作的狀態：進度、通過的譯文、失敗的 key、統計 |
| `validate.py` | 佔位符與格式碼規則（純程式） |
| `terms.py` | 原版語言檔術語庫（Chroma 或字詞比對） |
| `pack.py` | 輸出資源包 zip |
| `tools.py` | 七個 LangChain Tool |
| `agent.py` | 系統提示詞、LLM、`create_agent`、事件串流、失敗時補打包 |
| `tui.py` / `cli.py` | Textual 介面／純文字模式 |
| `metrics.py` / `eval_cases.py` | 獨立於 Agent 的成果檢查與批次測試 |

## 技術選用與理由

- **LangChain tool calling**：使用者選定；模型原生輸出 tool call，不需要寫程式碼讓模型執行，也比較不會出現小模型寫壞程式的問題。
- **Textual TUI**：這個 Agent 不需要圖片；Python 生態、能在容器內以 `podman run -it` 互動。
- **Chroma + 原版語言檔**：術語庫就是原版語言檔，英文詞 → 原版譯名；不放進 repo，由使用者提供 assets 路徑。
- **Podman**：課程要求；`Containerfile` 預先下載 embedding 模型，執行時不需連網。
- **規則驗證用純程式**：佔位符、key 完整性、格式碼不靠模型判斷，才能量化比較。

## 主要設計決定

1. **分批翻譯**：每批 15 筆（`BATCH_SIZE`），避免 9B 模型單次輸出過長或超出上下文。
2. **只退回有問題的 key**：通過的條目立即存下，模型只需重譯被退回的 key。
3. **重試上限**：每個 key 超過 `MAX_RETRIES` 次就放棄並沿用原文，防止卡在無法通過的條目；`MAX_RETRIES=0` 等於「只驗證不重試」，供 HW3 對照。
4. **不含字母的值直接沿用**（例如 `"1.0"`、`"%s"`）：不交給模型，省下呼叫也避免被改壞。
5. **不信任 Agent 自己的回報**：`metrics.py` 直接拿輸出 zip 與原始輸入重算佔位符錯誤、缺漏／多餘的 key、同詞同譯率、原版譯名吻合率。
6. **失敗不丟掉已完成的工作**：Agent 出錯時，用目前已通過的譯文補打包。

## 錯誤處理一覽

| 情況 | 處理 |
| --- | --- |
| 路徑不存在／格式不認得 | `inspect_path` 回報，Agent 告知使用者，不輸出資源包 |
| jar 損壞、JSON 格式錯誤、沒有 `en_us.json`、空檔 | 加入警告並略過，其他檔案照常處理 |
| 佔位符或格式碼被改動、漏譯、多出 key | `validate_translation` 退回並說明原因，模型重譯 |
| 同一個 key 反覆失敗 | 超過重試上限後沿用原文並標示失敗 |
| 模型逾時／無限輸出／連線失敗 | `LLM_TIMEOUT`、`MAX_OUTPUT_TOKENS` 擋住；已有通過的譯文就補打包並報告，一筆都沒有就不輸出資源包 |
| Agent 迴圈不收斂 | `MAX_STEPS` 結束，補打包 |
| 找不到原版語言檔 | 術語檢索停用，Agent 自行判斷並在啟動訊息中說明 |
