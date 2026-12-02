# HW3：改進前後實驗設計

## 要驗證的假設

加入「原版術語庫 RAG」（`lookup_term`）後，Agent 對原版已有名稱的詞，譯名會更常與原版 Minecraft 的官方譯名一致。

動機：模組裡很多名稱直接沿用原版詞（Iron Ingot、Ender Pearl、Netherite…）。模型憑自己的知識翻譯，容易用到與原版不同的譯法（例如繁體中文原版的「終界」「獄髓」，與簡體或其他慣用譯法不同），同一個模組包就會出現和遊戲本體不一致的名稱。

## 組別

| 組別 | 設定 | 說明 |
| --- | --- | --- |
| 改進前 `without-terms` | `USE_TERMS=false`（`--no-terms`） | 沒有 `lookup_term`，模型只靠自己的知識翻譯 |
| 改進後 `with-terms` | `USE_TERMS=true` | `lookup_term` 檢索原版語言檔（Chroma） |

其餘條件相同：同一個模型 `dsv4p-qwen3.5:9b`、同一份系統提示詞、`BATCH_SIZE=15`、`MAX_RETRIES=3`、目標語言繁體中文（`zh_tw`）、同一份原版語言檔（原版 1.20.1 的 `zh_tw.json`）。

## 測試案例

`documents/hw3-cases.json`，10 個案例（H01～H10），每個案例是一個 12 筆的語言檔，內容全是原版已有的名稱，分類為：礦物與錠、地獄物品、終界物品、紅石元件、工具與裝備、食物、生物、方塊、功能方塊、附魔。測試資料由 `scripts/make_samples.py` 產生（`data/samples/hw3/`）。

## 指標

| 指標 | 算法 | 預期 |
| --- | --- | --- |
| **原版譯名吻合率**（主要） | 原文與原版英文完全相同的條目，譯文與原版繁體中文完全相同的比例 | with-terms 較高 |
| 佔位符錯誤、缺漏 key | 對輸出 zip 重新計算 | 兩組都應為 0（確認改進沒有破壞別的東西） |
| 總耗時、模型呼叫次數 | 評估腳本記錄 | with-terms 預期較多（多了查詢） |

指標由 `metrics.py` 對輸出資源包與原始輸入重新計算，不採用 Agent 自己的回報。

## 執行方式

```bash
# 改進前
podman run -it --rm --network host --env-file .env \
  -v ./documents/results:/app/documents/results:Z \
  -v /path/to/launcher/assets:/app/assets:ro,Z \
  mc-lang-agent python -m lang_agent.eval_cases --cases documents/hw3-cases.json --no-terms --tag without-terms

# 改進後
podman run -it --rm --network host --env-file .env \
  -v ./documents/results:/app/documents/results:Z \
  -v /path/to/launcher/assets:/app/assets:ro,Z \
  mc-lang-agent python -m lang_agent.eval_cases --cases documents/hw3-cases.json --tag with-terms

# 並排比較（輸出 documents/results/comparison.md）
podman run -it --rm -v ./documents/results:/app/documents/results:Z \
  mc-lang-agent python -m lang_agent.eval_cases --compare without-terms,with-terms
```

## 結果

> 實測後填入：`comparison.md` 的表格、整體吻合率的差異、耗時與模型呼叫的變化，以及沒有改善（或變差）的案例與原因。
