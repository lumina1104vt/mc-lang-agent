# Agent 執行追蹤（Execution Trace）

## 流程（ReAct：模型選 Tool → 執行 → Observation → 下一步）

```
使用者輸入：路徑 /app/input/mods、目標語言 繁體中文、參照語言 簡體中文
   ↓
Step 1  Tool Call：inspect_path(path)            → {"kind": "modpack_dir"}
Step 2  Tool Call：list_lang_files(path)         → files: [{file_id: "craftcore", to_translate: 14}, …]
Step 3  Tool Call：read_lang_file("craftcore")   → entries（15 筆以內）＋ reference
Step 4  Tool Call：lookup_term("Iron Plate")     → 原版譯名
Step 5  Tool Call：validate_translation(file_id, translations)
            → accepted: 12, rejected: {"tooltip.craftcore.energy": ["缺少佔位符或格式碼 '%s'（原文 2 個）"]}
Step 6  Tool Call：validate_translation(file_id, {只重送被退回的 key})  → accepted: 1, remaining: 0
Step 7  Tool Call：build_resource_pack("pack")   → {"pack": "/app/output/pack_zh_tw.zip"}
Step 8  最終回覆：回報結果
```

上面是流程示意（Tool 名稱、回傳欄位與實作一致），**不是實測紀錄**。

## 實測紀錄（T02：大量佔位符與格式碼）

環境：Podman 容器內執行，LLM 為 Ollama 的 `dsv4p-qwen3.5:9b`；未掛載原版 assets，所以術語檢索不可用，模型沒有呼叫 `lookup_term`。需求：把 `data/samples/s02_placeholders/en_us.json`（8 筆）翻成繁體中文。結果：6 次模型呼叫、5 次工具呼叫、1 次驗證，耗時 149.5 秒，8 筆全數通過。

```
Step 1  模型 → inspect_path({"path": ".../s02_placeholders/en_us.json"})
        Observation：{"kind": "lang_file", ...}
Step 2  模型 → list_lang_files({"path": ...})
        Observation：files: [{"file_id": "custom", "total": 8, "to_translate": 8, "has_reference": false}]
Step 3  模型 → read_lang_file({"file_id": "custom"})
        Observation：8 筆 entries（含 %s、%1$s、%d%%、{0}、%.1f%%、$(l)…$(/l)、§a）
Step 4  模型 → validate_translation({"file_id": "custom", "translations": {8 筆譯文}})
        Observation：{"accepted": 8, "rejected": {}, "remaining": 0, "done": true}
Step 5  模型 → build_resource_pack({"name": "zh_tw"})
        Observation：{"pack": ".../zh_tw_zh_tw.zip", "mods": 1, "files": [{"translated": 8, "failed": 0, "pending": 0}]}
Step 6  模型 → 最終回覆：「翻譯已完成！所有 8 個條目已成功翻譯並通過驗證……」
```

觀察：

- 模型照系統提示詞的流程走，沒有多餘的步驟，也沒有重複呼叫。
- 整批 8 筆一次提交，一次通過。
- 完整原始紀錄在 `documents/results/baseline/T02.log`。

其他案例的指標見 [測試資料與結果](test-results.md)。
