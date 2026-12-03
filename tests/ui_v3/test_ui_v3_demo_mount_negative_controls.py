# -*- coding: utf-8 -*-
"""離線示範掛載的**未授權模式拒絕**負控（只增不減；總管 #7337413742 要求保留的負控中，原件沒有各自獨立測試的兩條）。

1. `data_mode="offline_demo"` 已移除（No-Fake A3/A4）：任何頁、任何註冊狀態請求它一律 `ValueError`；未知 `data_mode` 也拒。
2. 🤖 在 Phase 7 前只能以 `unwired` 掛載：預設 real、明給 real、舊 `offline_demo` 掛載一律 `ValueError`。
3. OneBrain 證據輸入器只准 composition root `ui_v3/adapters/onebrain_bundle.py` 這**單一精確路徑**匯入（已移除的 `onebrain_demo.py` 路徑不再有例外）。
純記憶體內建構／字串掃描；不改任何 repo 檔、不連網。
"""
from __future__ import annotations

import pathlib
import sys

import pytest

_HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

import ui_v3_guard_lib as lib  # noqa: E402

from ui_v3.shell import registry  # noqa: E402
from ui_v3.shell.registry import PageSlot  # noqa: E402


def test_offline_demo_mode_is_gone_and_every_old_or_unknown_mode_request_is_refused():
    assert not hasattr(registry, "DATA_MODE_OFFLINE_DEMO")
    for bad in ("offline_demo", "OFFLINE_DEMO", "demo", "live", "", None):
        with pytest.raises(ValueError):
            PageSlot("ast", "💼 我的資產", True, data_mode=bad)
        with pytest.raises(ValueError):
            PageSlot("ast", "💼 我的資產", False, registry.REASON_WIREFRAME_PENDING, data_mode=bad)
    assert PageSlot("ast", "💼 我的資產", True, data_mode=registry.DATA_MODE_UNWIRED).registered is True      # 正向對照：unwired 可用


def test_non_unwired_ai_mount_is_refused():
    for kwargs in ({}, {"data_mode": registry.DATA_MODE_REAL}, {"data_mode": "offline_demo"}):
        with pytest.raises(ValueError):
            PageSlot(registry.AI_SLUG, "🤖 AI 投資總結", True, **kwargs)
    assert PageSlot(registry.AI_SLUG, "🤖 AI 投資總結", True, data_mode=registry.DATA_MODE_UNWIRED).registered is True


@pytest.mark.parametrize("rel", ["ui_v3/adapters/assets_page.py", "ui_v3/adapters/onebrain_demo.py", "ui_v3/adapters/onebrain_demo2.py", "ui_v3/adapters/sub/onebrain_demo.py",
                                 "ui_v3/onebrain_demo.py", "ui_v3/pages/ai.py", "ui_v3/viewmodels/ai_demo.py"])
def test_the_removed_demo_adapter_path_is_no_longer_exempt_and_only_the_root_may_import_the_onebrain_evidence_input(rel):
    src = "from services.onebrain import evidence_input\n"
    assert lib.import_violations(rel, src), rel                                                          # 含已移除的 onebrain_demo.py 精確路徑：一律違規（No-Fake A4）
    assert lib.import_violations(lib.ONEBRAIN_ROOT_ADAPTER, src) == []                                   # 正向對照：唯一精確單檔（root）可


def test_the_demo_adapter_exemption_constants_are_gone_and_the_root_allowlist_is_exactly_two_modules():
    assert not hasattr(lib, "ONEBRAIN_DEMO_ADAPTER") and not hasattr(lib, "ONEBRAIN_DEMO_MODULES")
    assert tuple(lib.ONEBRAIN_ROOT_MODULES) == ("services.onebrain", "services.onebrain.evidence_input")   # page_slice 白名單隨示範槽移除而收緊
    assert lib.ONEBRAIN_ROOT_ADAPTER == "ui_v3/adapters/onebrain_bundle.py"


_OTHER_ONEBRAIN_SUBMODULES = ("page_slice", "fake_provider", "provider_interface", "provider_types")


@pytest.mark.parametrize("sub", _OTHER_ONEBRAIN_SUBMODULES)
@pytest.mark.parametrize("src_tpl", ["from services.onebrain import {sub}\n", "from services.onebrain.{sub} import something\n", "import services.onebrain.{sub}\n"])
def test_neither_the_root_nor_the_removed_demo_path_may_import_page_slice_or_any_other_onebrain_submodule(sub, src_tpl):
    src = src_tpl.format(sub=sub)
    assert lib.import_violations(lib.ONEBRAIN_ROOT_ADAPTER, src), (sub, src_tpl)                         # root 現在也不准 page_slice（收緊）
    assert lib.import_violations("ui_v3/adapters/onebrain_demo.py", src), (sub, src_tpl)


def test_the_root_still_cannot_import_provider_modules_dynamic_imports_or_other_layers():
    for rel in ("ui_v3/adapters/assets_page.py", "ui_v3/pages/ai.py", "ui_v3/adapters/onebrain_bundle2.py"):
        assert lib.import_violations(rel, "from services.onebrain.page_slice import project_pages\n"), rel
    for sub in ("fake_provider", "provider_interface", "provider_types"):
        for src in (f"from services.onebrain.{sub} import x\n", f"import services.onebrain.{sub}\n", f"from services.onebrain import {sub}\n"):
            assert lib.import_violations(lib.ONEBRAIN_ROOT_ADAPTER, src), (sub, src)
    for bad in ("import importlib\n", "__import__('services.onebrain.fake_provider')\n", "from services.fund_service import x\n", "import requests\n"):
        assert lib.import_violations(lib.ONEBRAIN_ROOT_ADAPTER, bad), bad
