# -*- coding: utf-8 -*-
"""正式畫面紅線掃描的共用收字工具（No-Fake 重寫：取代已退役的示範入口 `app_<p>.py` 那條路徑）。

⚠️ **寧可多抓，不可漏抓**：展開區標題、輸入欄與下拉的標籤與選項、提示字都是畫面文字。
漏收一類，字表掃描就跟著瞎掉一類（同各頁原 `_rendered` 的教訓）。
"""

from __future__ import annotations

import html


def rendered_strings(at) -> list:
    out: list = []
    for element in at.markdown:
        out.append(html.unescape(element.value))
    for element in at.caption:
        out.append(element.value)
    for element in at.button:
        out.append(element.label)
        if getattr(element, "help", None):
            out.append(element.help)
    for element in at.expander:
        out.append(element.label)
    for kind in ("text_input", "text_area", "number_input"):
        for element in at.get(kind):
            out.append(element.label)
            placeholder = getattr(element.proto, "placeholder", "")
            if placeholder:
                out.append(placeholder)
            if element.value not in (None, ""):
                out.append(str(element.value))
    for kind in ("radio", "selectbox", "multiselect"):
        for element in at.get(kind):
            out.append(element.label)
            out.extend(str(option) for option in element.options)
    for element in at.checkbox:
        out.append(element.label)
    for group in (at.title, at.text, at.error, at.warning, at.info, at.success):
        for element in group:
            out.append(element.value)
    for element in at.get("download_button"):
        out.append(element.proto.label)
    return [s for s in out if isinstance(s, str)]


def button_labels(at) -> list:
    return [b.label for b in at.button]
