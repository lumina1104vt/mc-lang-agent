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

## 實測紀錄

> 以真實模型跑 T01～T03 後，把 `documents/results/baseline/T0x.log` 的軌跡整理到這裡，每個案例列出：需求、每一步的 Thought／Tool Call／Observation 摘要、步數、耗時、模型呼叫次數。
