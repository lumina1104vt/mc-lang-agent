# 測試資料與結果

## 1. 自動化測試（不需要模型）

`PYTHONPATH=src python -m pytest -q tests` → 39 個測試全部通過。

| 範圍 | 測試檔 | 內容 |
| --- | --- | --- |
| 輸入判斷與掃描 | `test_lang_io.py` | 單檔／jar／模組包判斷、損壞 jar、BOM 與壞 JSON、同 modid 多 jar |
| 驗證規則 | `test_validate.py` | 佔位符、位置參數、色碼、換行、空白、非字串、批次檢查 |
| 術語庫與資源包 | `test_terms_pack.py` | launcher assets 讀取、檢索、缺少原版語言檔、zip 結構 |
| Tool | `test_tools.py` | 七個 Tool 的正常與錯誤路徑、重試上限、局部重送、空檔、壞檔 |
| Agent 迴圈 | `test_agent.py` | 腳本化假模型走完整流程、模組包、驗證失敗後修正、模型逾時補打包、步數上限 |
| TUI | `test_tui.py` | Textual pilot：依序輸入、`ask_user` 抵達輸入框 |
| 評估 | `test_eval.py` | 指標計算能抓到佔位符錯誤與缺漏 key、12 個案例用腳本化模型跑過 |

注意：腳本化假模型只證明「流程與保護機制正確」，**不代表真實模型的翻譯能力**。

## 2. 測試資料

`data/samples/`（`scripts/make_samples.py` 產生）與 `documents/test-cases.json` 的 12 個案例：

| 案例 | 內容 | 預期 |
| --- | --- | --- |
| T01 | 單一語言檔，簡單名詞 | 成功 |
| T02 | 單一語言檔，大量佔位符與格式碼 | 成功，佔位符錯誤 0 |
| T03 | 單一模組 jar | 成功 |
| T04 | jar + 參照語言簡體中文 | 成功 |
| T05 | 模組包資料夾（2 個有語言檔的 jar、1 個沒有） | 成功，兩個 modid 都有輸出 |
| T06 | 原版術語（Diamond、Iron、Gold…） | 成功，術語沿用原版 |
| T07 | JSON 損壞 | 不輸出資源包 |
| T08 | jar 內只有 zh_cn、沒有 en_us | 不輸出資源包 |
| T09 | 空的語言檔 | 不輸出資源包 |
| T10 | 90 筆，需分 6 批 | 成功，key 完整 |
| T11 | 路徑不存在 | 不輸出資源包 |
| T12 | 目標語言日文 | 成功 |

## 3. 真實模型批次測試

> 在 `dsv4p-qwen3.5:9b` 上跑 `python -m lang_agent.eval_cases --tag baseline` 後，把 `documents/results/baseline/summary.md` 的表格貼在這裡，並說明各案例結果。
