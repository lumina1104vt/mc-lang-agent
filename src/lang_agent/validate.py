"""翻譯結果的規則檢查。全部是純程式，不靠模型判斷。"""
from __future__ import annotations

import re
from collections import Counter

# 格式碼與佔位符：%s %d %1$s %.2f %%、{0} {name}、§a 色碼、Patchouli 的 $(…)
_TOKEN_RE = re.compile(
    r"%(?:\d+\$)?[-#+ 0,(]*\d*(?:\.\d+)?[a-zA-Z%]"
    r"|\{[A-Za-z0-9_.]*\}"
    r"|§[0-9a-fk-orA-FK-OR]"
    r"|\$\([^)]*\)"
)


def tokens(text: str) -> Counter:
    c = Counter(_TOKEN_RE.findall(text))
    nl = text.count("\n")
    if nl:
        c["\\n"] = nl
    return c


# 沒有編號的格式符（%s %d %.1f…），參數依出現順序代入，所以順序不能換
_PLAIN_RE = re.compile(r"%(?![0-9]+\$)[-#+ 0,(]*\d*(?:\.\d+)?[a-zA-Z]")


def plain_sequence(text: str) -> list[str]:
    return [m[-1] for m in _PLAIN_RE.findall(text)]


def canonical(text: str) -> str:
    """把沒有編號的格式符依出現順序補上編號（%s %d → %1$s %2$d），
    讓 `%s of %s` 與 `%1$s / %2$s` 視為相同。"""
    n = 0

    def number(m: re.Match) -> str:
        nonlocal n
        n += 1
        return f"%{n}$" + m.group(0)[1:]

    return _PLAIN_RE.sub(number, text)


def has_letters(text: str) -> bool:
    return any(ch.isalpha() for ch in text)


def check_entry(source: str, translated) -> list[str]:
    """回傳錯誤訊息列表，空列表代表通過。"""
    if not isinstance(translated, str):
        return ["譯文必須是字串"]
    errs: list[str] = []
    if source.strip() and not translated.strip():
        errs.append("譯文是空的")
    src_t, dst_t = tokens(source), tokens(translated)
    # 有編號與沒編號的寫法等價：全部換成有編號的形式後相同，就視為相同
    same_form = src_t == dst_t
    if not same_form and tokens(canonical(source)) == tokens(canonical(translated)):
        src_t = dst_t
    for tok, n in (src_t - dst_t).items():
        errs.append(f"缺少佔位符或格式碼 {tok!r}（原文 {n} 個）")
    for tok, n in (dst_t - src_t).items():
        errs.append(f"多出佔位符或格式碼 {tok!r}")
    if not errs and same_form:
        a, b = plain_sequence(source), plain_sequence(translated)
        if a != b:
            errs.append("沒有編號的 %s/%d 等格式符順序與原文不同，參數會代入錯誤的位置；"
                        "要調整語序請改用 %1$s、%2$s 這種有編號的寫法")
    return errs


def check_batch(source: dict[str, str], expected_keys: list[str], translated: dict) -> tuple[dict[str, str], dict[str, list[str]]]:
    """檢查一批譯文。回傳 (通過的 key->譯文, 失敗的 key->錯誤列表)。
    只接受 expected_keys 內的 key；多出的 key 會被列為錯誤。"""
    ok: dict[str, str] = {}
    bad: dict[str, list[str]] = {}
    expected = set(expected_keys)
    for k, v in translated.items():
        if k not in expected:
            bad[k] = ["這個 key 不在這一批要翻譯的範圍內"]
            continue
        errs = check_entry(source[k], v)
        if errs:
            bad[k] = errs
        else:
            ok[k] = v
    for k in expected_keys:
        if k not in translated:
            bad[k] = ["漏掉這個 key"]
    return ok, bad
