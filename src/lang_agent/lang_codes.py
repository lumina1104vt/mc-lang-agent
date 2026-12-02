"""語言名稱 / 代碼對照。使用者可以輸入「繁體中文」或 zh_tw。"""
from __future__ import annotations

LANGS = {
    "zh_tw": "繁體中文（台灣）",
    "zh_cn": "簡體中文",
    "zh_hk": "繁體中文（香港）",
    "ja_jp": "日文",
    "ko_kr": "韓文",
    "en_us": "英文",
    "de_de": "德文",
    "fr_fr": "法文",
    "es_es": "西班牙文",
    "ru_ru": "俄文",
}

_ALIASES = {
    "繁體中文": "zh_tw", "繁体中文": "zh_tw", "正體中文": "zh_tw", "繁中": "zh_tw", "台灣": "zh_tw",
    "簡體中文": "zh_cn", "简体中文": "zh_cn", "簡中": "zh_cn", "简中": "zh_cn",
    "日文": "ja_jp", "日語": "ja_jp", "日本語": "ja_jp",
    "韓文": "ko_kr", "韓語": "ko_kr",
    "英文": "en_us", "英語": "en_us",
    "德文": "de_de", "法文": "fr_fr", "西班牙文": "es_es", "俄文": "ru_ru",
}


def normalize(text: str) -> str | None:
    """把使用者輸入轉成語言代碼（zh_tw 這種）。看不懂就回傳 None。"""
    t = (text or "").strip()
    if not t:
        return None
    low = t.lower().replace("-", "_")
    if low in LANGS:
        return low
    if t in _ALIASES:
        return _ALIASES[t]
    # 其他合法的 xx_yy 代碼也放行（例如 pt_br）
    parts = low.split("_")
    if len(parts) == 2 and all(p.isalpha() for p in parts) and len(parts[0]) in (2, 3):
        return low
    return None


def display(code: str) -> str:
    return f"{LANGS.get(code, code)}（{code}）"
