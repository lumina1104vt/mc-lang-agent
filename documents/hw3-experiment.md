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

兩組各跑一次（tag：`without-terms-2`、`with-terms-2`），模型 `dsv4p-qwen3.5:9b`，術語庫為原版 1.20.1 的 `zh_tw`（共 6000 多筆）。

### 逐案例吻合數

| 案例 | 可比對條目 | 改進前 | 改進後 |
| --- | --- | --- | --- |
| H01 礦物與錠 | 12 | 10/12 | 12/12 |
| H02 地獄物品 | 12 | 2/12 | 11/12 |
| H03 終界物品 | 12 | 5/12 | 12/12 |
| H04 紅石元件 | 12 | 6/12 | 12/12 |
| H05 工具與裝備 | 12 | 7/12 | 12/12 |
| H06 食物 | 11 | 8/11 | 11/11 |
| H07 生物 | 12 | 4/12 | 11/12 |
| H08 方塊 | 11 | 2/11 | 11/11 |
| H09 功能方塊 | 12 | 5/12 | 12/12 |
| H10 附魔 | 12 | 8/12 | 12/12 |

### 總表

| 組別 | 原版譯名吻合率 | 總耗時 | 模型呼叫 | 佔位符錯誤＋缺 key |
| --- | --- | --- | --- | --- |
| 改進前 | 48.3%（57/118） | 1883.0 秒 | 72 | 0 |
| 改進後 | 98.3%（116/118） | 3178.7 秒 | 72 | 0 |

可比對條目為 118 而不是 120：H06、H08 各有一條我寫的英文原文與原版 1.20.1 語言檔不同，不計入。

### 改進前的錯誤型態

改進前不吻合的 61 條，大多是模型採用簡體中文圈的慣用譯法，而不是原版繁體中文的官方譯名，例如：

| 英文 | 原版繁體中文 | 改進前輸出 |
| --- | --- | --- |
| Nether Star | 地獄之星 | 下界之星 |
| Enderman | 終界使者 | 末影人 |
| Ender Dragon | 終界龍 | 末影龍 |
| Piglin | 豬布林 | 豬靈 |
| Soul Sand | 靈魂砂 | 靈魂沙 |
| Blaze Rod | 烈焰桿 | 烈焰棒 |

另有真正的誤譯：Ghast 被譯成「幻翼」（那是 Phantom 的原版譯名）。

### 改進後仍不吻合的 2 條

| 英文 | 原版 | 改進後輸出 | 說明 |
| --- | --- | --- | --- |
| Glowstone Dust | 螢石粉 | 螢光石粉 | 模型沒有採用查到的譯名，只是接近 |
| Wither | Wither | 凋零怪 | 原版繁體中文本身就沒有翻譯這個詞；這條是指標的限制，不算模型錯誤 |

### 代價

總耗時增加 68.8%（1883.0 → 3178.7 秒），單一案例約從 190 秒增加到 320 秒。兩組的模型呼叫次數相同（72）。耗時增加的原因目前只是推測（每批多了術語檢索與較長的上下文），尚未用 log 驗證。

### 限制

- 每組只跑一次，沒有重複，無法估計模型的隨機波動。
- 測試資料全是原版已有的名稱，是術語庫效果最大的情境；模組自創的名稱不會受益。
- 吻合指標是完全相同字串，近義但不同字（如 螢光石粉）一律算不吻合。
- 只測一個模型、一個目標語言（zh_tw）。

## 補充實驗：非原版名稱

上面的測試資料全是原版已有的名稱。這個補充實驗檢查術語庫對「自創詞加原版單字」的名稱（例如 `Quantum Furnace`）有沒有幫助，或會不會造成傷害。

- 假設：術語庫對非原版名稱沒有幫助，也沒有傷害（不會讓譯名變差）。
- 測試資料：`documents/nonvanilla-cases.json`，5 個案例（N01～N05），每個 12 筆，自創詞（Quantum、Aether、Rune、Void、Arcane）重複出現，名稱中含原版單字（Furnace、Diamond、Sword…）。
- 指標：
  - **原版部分吻合率**：條目含原版單字、且原版語言檔有同名單字條目時，譯文是否含該原版譯名。
  - **同詞同譯率**：同一個詞在所有條目中的譯法是否一致（只計算原文完全相同的條目，所以對這組資料多半沒有值）。
  - 自創詞譯得好不好沒有標準答案，不自動計算，另外人工抽看。
- 執行：

```bash
podman run -it --rm --network host --env-file .env \
  -v ./documents/results:/app/documents/results:Z -v ~/assets:/app/assets:ro,Z \
  mc-lang-agent python -m lang_agent.eval_cases --cases /app/documents/nonvanilla-cases.json --no-terms --tag nonvan-without
# 同上，拿掉 --no-terms，--tag nonvan-with
podman run -it --rm -v ./documents/results:/app/documents/results:Z \
  mc-lang-agent python -m lang_agent.eval_cases --compare nonvan-without,nonvan-with
```

### 結果

兩組各跑一次（tag：`nonvan-without`、`nonvan-with`）。

| 組別 | 原版部分吻合率 | 總耗時 | 模型呼叫 | 佔位符錯誤＋缺 key |
| --- | --- | --- | --- | --- |
| 改進前（沒有術語庫） | 73.9%（34/46） | 621.3 秒 | 34 | 0 |
| 改進後（有術語庫） | 82.6%（38/46） | 1323.8 秒 | 32 | 0 |

- 原版部分吻合多了 4 筆（34 → 38），耗時增加 113%。可比對的是 46 筆而不是 60 筆，因為只有原版語言檔有同名單字條目的才計入。
- 同詞同譯率沒有值：這組資料裡沒有原文完全相同的條目。

### 人工檢視（每組前 6 筆）

| 案例 | 英文 | 改進前 | 改進後 | 說明 |
| --- | --- | --- | --- | --- |
| N05 | Arcane Emerald | 秘法祖母綠 | 神秘綠寶石 | 改善：原版是「綠寶石」 |
| N02 | Aether Emerald | 以太綠寶石 | 以太翡翠 | 變差：改進前反而是原版譯名 |
| N04 | Void Enderman | 虛空末影人 | 虛空末影人 | 沒被採用：原版是「終界使者」，兩組都沒用 |
| N05 | Arcane Furnace | 秘法熔爐 | 神秘熔爐 | 自創詞的譯法改變（兩者都說得通） |
| N01、N04 其餘 | — | — | — | 兩組幾乎相同 |

### 結論與限制

- 假設「沒有幫助也沒有傷害」只有一半成立：沒有傷害在整體上成立（佔位符與完整性都沒有問題，吻合率沒有降低），但術語庫帶來小幅改善。
- 差距只有 4 筆，且每組只跑一次，不能說這個改善穩定；人工檢視也看到有退步與沒被採用的個案。
- 檢索由模型自己決定要不要查、要不要照用，這是沒有被採用的原因的推測，沒有查 log 驗證。
- 自創詞譯得好不好沒有自動指標，只做了前 6 筆的人工檢視。


