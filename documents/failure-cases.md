# 失敗情境（Failure Cases）

分兩部分：開發時被測試抓到的失敗，以及真實模型批次測試中遇到的失敗。兩部分都已修正，並有對應的測試。

## 開發中被測試抓到的失敗

### 失敗 1：局部重送時，被誤判為「漏掉 key」

- 失敗狀況：模型一批提交 3 筆，其中 1 筆被退回；它只重送被退回的那 1 筆時，驗證把「這一批裡其他兩筆沒再送」也當成漏掉，替它們累計失敗次數，很快就被判定放棄。
- 原因：原本的預期 key 是「前 N 個尚未通過的條目」，局部重送後這個範圍會往後滑，變成包含下一批的 key。
- 解決方法：`read_lang_file` 記錄最近一批的 key（`last_batch`），`validate_translation` 的預期範圍改成「那一批裡還沒通過也沒放棄的 key」。測試 `test_partial_resubmit_only_counts_rejected_keys` 保護。

### 失敗 2：空的 `en_us.json` 仍然輸出了資源包

- 失敗狀況：測試案例 T09（空語言檔）預期不輸出資源包，實際輸出了一個只含空 `zh_tw.json` 的 zip。
- 原因：空檔案仍被當成可翻譯的檔案載入。
- 解決方法：掃描時把空檔案加入警告並略過；`build_resource_pack` 在沒有任何可翻譯的檔案時回 `error`、不寫 zip。測試 `test_empty_source_is_skipped_and_no_pack_is_built` 保護。

### 失敗 3：評估腳本的「假模型」在沒有檔案時崩潰

- 失敗狀況：T07（JSON 損壞）、T08（沒有 en_us）、T11（路徑不存在）用腳本化模型跑時出現 `IndexError`。
- 原因：腳本寫死「列檔後讀第一個檔案」，沒處理列表為空；這是測試工具本身的缺陷，不是產品行為，但讓這三個案例沒有真正測到「找不到檔案時 Agent 怎麼收尾」。
- 解決方法：腳本在列表為空時直接結束並說明原因。真實模型在這三個案例的行為要看真實批次測試。

## 真實模型批次測試觀察到的失敗

### 失敗 4：連不上 LLM server，產生了沒有任何翻譯的資源包

- 失敗狀況：第一次在 Ubuntu 跑 T01～T03，每個案例 0.5 秒就失敗，錯誤是 `OpenAIConnectionError: Connection error.`。報告顯示「已翻譯 0、未處理 6」，卻仍輸出了一個資源包。
- 原因：`.env` 的 `LLM_API_BASE` 還是範例值 `http://your-llm-server:11434/v1`。連線失敗時，流程會「用目前已通過的譯文補打包」，而沒有任何譯文時，補打包出來的是一個全是英文原文的 zip，看起來像成品。
- 解決方法：改 `.env` 後三個案例都通過。程式修正：Agent 失敗時，只有至少一筆譯文通過驗證才補打包；沒有任何翻譯就不輸出資源包。測試 `test_agent_crash_still_builds_partial_pack`（沒進度，不輸出）與 `test_agent_crash_after_some_progress_builds_partial_pack`（有進度，補打包）保護。

### 失敗 5：同類型的 `%s` 被調換順序，規則驗證抓不到

- 失敗狀況（T02，`documents/results/baseline/T02.log`）：原文 `Cannot place %s at %s, %s, %s`（方塊名稱、x、y、z），模型譯成 `無法在 %s, %s, %s 放置 %s`。四個 `%s` 的數量沒錯，驗證通過，但遊戲會把方塊名稱顯示在座標的位置、把座標的第三個值顯示在方塊名稱的位置。
- 原因：（1）系統提示詞原本寫了「順序可依語法調整」，對沒有編號的 `%s` 是錯誤的指示；（2）沒有編號的 `%s` 依序代入參數，但四個都是同一種類型，規則只能比對「數量」與「類型順序」，無法得知它們各自代表什麼。
- 解決方法：
  1. 系統提示詞改成「沒有編號的 `%s`、`%d` 依出現順序代入參數，順序不可對調；語序需要調整時改用 `%1$s`、`%2$s`」。
  2. `validate.py` 新增：不同類型的未編號格式符（例如 `%s` 與 `%d`）順序必須與原文相同，測試 `test_mixed_types_order_is_checked` 保護。
  3. 仍無法偵測同類型 `%s` 的順序對調，這是純規則驗證的限制，測試 `test_known_limit_same_type_reorder_is_not_detectable` 明確記錄這個現況。要解決需要人工抽查或另一道語意檢查，列為已知限制與後續改進方向。

### 失敗 6：沒有可翻譯的檔案時，模型反覆呼叫工具，浪費 8 次工具呼叫與 197 秒

- 失敗狀況（T07，JSON 損壞，`documents/results/baseline/T07.log`）：`list_lang_files` 回傳 `files: []` 與讀取失敗的警告後，模型仍把「路徑」當成 `file_id` 呼叫 `read_lang_file` 四次（每次都得到「沒有這個 file_id」），中間又重複呼叫 `inspect_path` 兩次，最後才向使用者說明 JSON 格式錯誤。總共 9 次模型呼叫、8 次工具呼叫、197.6 秒；同樣沒有東西可翻譯的 T08、T09、T11 只花 27～44 秒、2～3 次模型呼叫。最終結果是對的（沒有輸出資源包、說明了原因），但過程浪費。
- 原因：（1）`list_lang_files` 只回傳空列表，沒有告訴模型「到此為止」；（2）`read_lang_file` 的錯誤訊息沒有說明 `file_id` 應該用什麼值；（3）同一個路徑被掃描兩次（啟動時一次、`list_lang_files` 又一次），警告重複出現兩筆，容易讓模型誤判狀況。
- 解決方法：`list_lang_files` 在列表為空時回傳明確指示「不要再呼叫其他工具，直接告訴使用者原因並結束」；`read_lang_file` 的錯誤附上提示（`file_id` 要用 `list_lang_files` 回傳的值，不是路徑；`available` 為空代表沒有可翻譯的檔案）；系統提示詞加一條同樣的規則；同一路徑只掃描一次。測試 `test_repeated_list_does_not_duplicate_warnings_and_guides_model_to_stop` 保護。改善後的實測數字見 [測試資料與結果](test-results.md)。

### 失敗 7：把 `%s` 改寫成 `%1$s` 被驗證器退回，與系統提示詞的建議互相矛盾

- 失敗狀況（T10，修正後重跑，`documents/results/final/T10.log`）：原文 `Line 0: %s of %s`，模型譯成 `第 0 行：%1$s / %2$s`，驗證器退回 15 筆（「缺少 `%s`（原文 2 個）、多出 `%1$s`、多出 `%2$s`」），模型下一次改回 `%s / %s` 才通過。這是「驗證失敗後重譯」第一次在真實模型上被觸發，最終結果正確，但多花了一次模型呼叫。
- 原因：系統提示詞（失敗 5 的修正）要求語序需要調整時改用 `%1$s`、`%2$s`，但驗證器是用「字串完全相同」比對佔位符，`%s` 與 `%1$s` 被當成不同的東西。照提示詞做的模型，即使語序沒變，也會被退回。
- 解決方法：`validate.py` 新增 `canonical()`，把沒有編號的格式符依出現順序補上編號（`%s of %s` → `%1$s of %2$s`）；佔位符的數量與類型比對時，有編號與沒編號的寫法視為相同。數量、類型不符仍會被擋，沒有編號的 `%s`、`%d` 調換順序仍會被擋（失敗 5 的規則不變）。測試 `test_numbered_and_plain_placeholders_are_equivalent`、`test_numbered_form_still_checks_count_and_type`、`test_plain_order_change_is_still_rejected` 保護。修正後重跑 T10（`documents/results/final3/T10.log`）：被退回條目 30 → 0、驗證 8 → 6 次、模型呼叫 18 → 16 次，90 筆全數一次通過。（修正前的 30 筆是兩批 tooltip 都用了 `%1$s` 寫法，各退回 15 筆。）

