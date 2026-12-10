"""BL-0412：SET-4 輸入欄依規格鍵順序，起日在迄日之前；SET-3 唯讀表維持字母序；鍵集合不變。"""
from __future__ import annotations

import pathlib
import sys

_ROOT = pathlib.Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "tests" / "fixtures"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from ui_v2.set import logic, spec  # noqa: E402
from ui_v2_fixtures import set as fixtures  # noqa: E402


def _dataset(extra_keys=()):
    rows = fixtures.user_settings({})
    for key in extra_keys:
        rows.append({"setting_key": key, "setting_value": "x", "value_kind": None, "updated_at": None})
    return {"user_setting": rows, "errors": {}}


_KNOWN = dict(spec.SPEC_SETTING_KEYS)


def _keys(rows):
    return [r["setting_key"] for r in rows]


def test_起日在迄日之前():
    keys = _keys(logic.setting_rows(_dataset(), _KNOWN, input_order=True))
    assert keys.index("hld_window_start") < keys.index("hld_window_end")


def test_只調整該鍵對_其餘維持字母序且鍵集合不變():
    ds = _dataset(["zz_b", "zz_a"])
    plain, ordered = _keys(logic.setting_rows(ds, _KNOWN)), _keys(logic.setting_rows(ds, _KNOWN, input_order=True))
    assert sorted(plain) == sorted(ordered) and len(plain) == len(set(plain))
    swap = {"hld_window_start", "hld_window_end"}
    assert [k for k in plain if k not in swap] == [k for k in ordered if k not in swap]
    assert ordered.index("hld_window_end") == ordered.index("hld_window_start") + 1


def test_預設仍字母序_SET3不變():
    keys = _keys(logic.setting_rows(_dataset(), _KNOWN))
    assert keys == sorted(keys)


def test_任一鍵缺席時不丟例外_也不增減鍵():
    ds = {"user_setting": [r for r in fixtures.user_settings({}) if r["setting_key"] != "hld_window_end"], "errors": {}}
    known = {k: v for k, v in _KNOWN.items() if k != "hld_window_end"}
    assert _keys(logic.setting_rows(ds, known, input_order=True)) == _keys(logic.setting_rows(ds, known))


def test_SET4頁面輸入欄起日在迄日前():
    block = logic.find_block(logic.build_page_model(fixtures.scenario_with("ok")), "SET-4")
    names = [f["name"] for f in block["inputs"]]
    assert names.index("hld_window_start") < names.index("hld_window_end")
    assert sorted(names) == sorted(k for k, _ in spec.SPEC_SETTING_KEYS)
