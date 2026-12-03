from lang_agent.validate import check_batch, check_entry, tokens


def test_placeholders_must_match():
    assert check_entry("Stored: %s / %s FE", "儲存：%s / %s FE") == []
    assert check_entry("Stored: %s / %s FE", "儲存：%s FE")          # 少一個
    assert check_entry("Hello, {0}!", "你好！")                      # 缺 {0}
    assert check_entry("Hi", "你好 %s")                              # 多出


def test_color_codes_and_positional_args():
    assert check_entry("§aActive §7(%1$s of %2$s)", "§a啟用中 §7(%1$s / %2$s)") == []
    assert check_entry("§aActive", "啟用中")


def test_newline_count_must_match():
    assert check_entry("a\nb", "甲\n乙") == []
    assert check_entry("a\nb", "甲乙")


def test_empty_and_non_string_rejected():
    assert check_entry("Ruby", "  ")
    assert check_entry("Ruby", 3)


def test_percent_escape_counts_as_token():
    assert tokens("100%% done") == tokens("100%% 完成")


def test_check_batch_reports_missing_extra_and_bad():
    src = {"a": "Ruby", "b": "Hi %s", "c": "Gem"}
    ok, bad = check_batch(src, ["a", "b", "c"], {"a": "紅寶石", "b": "嗨", "z": "?"})
    assert ok == {"a": "紅寶石"}
    assert set(bad) == {"b", "c", "z"}


def test_known_limit_same_type_reorder_is_not_detectable():
    # 真實案例（T02）：模型把 "Cannot place %s at %s, %s, %s" 的方塊名稱移到最後。
    # 四個都是 %s，規則看不出順序被換掉；這是規則驗證的已知限制（見 documents/failure-cases.md）。
    assert check_entry("Cannot place %s at %s, %s, %s", "無法在 %s, %s, %s 放置 %s") == []


def test_numbered_placeholders_may_be_reordered():
    assert check_entry("%1$s FE/t for %2$s ticks", "%2$s 刻內每刻 %1$s FE") == []


def test_mixed_types_order_is_checked():
    assert check_entry("%s has %d items", "%d 個物品屬於 %s")


def test_numbered_and_plain_placeholders_are_equivalent():
    assert check_entry("Line 0: %s of %s", "第 0 行：%1$s / %2$s") == []
    assert check_entry("Value: %s", "數值：%1$s") == []
    assert check_entry("%s has %d items", "%2$d 個物品屬於 %1$s") == []


def test_numbered_form_still_checks_count_and_type():
    assert check_entry("%s of %s", "%1$s") != []
    assert check_entry("%s has %d", "%1$d %2$s") != []


def test_plain_order_change_is_still_rejected():
    errs = check_entry("%s has %d items", "%d 個物品屬於 %s")
    assert errs and "順序" in errs[0]
