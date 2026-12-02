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
