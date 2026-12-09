"""BL-0597 (5)：直接釘住 `_render_and_publish` 遇 `AssetPublishError` 的降級契約（P #1507 c7551265298）。

既有 `test_publish_failure_falls_back_to_flex` 只經 `main()` 間接驗證；本檔補單元層：
1. `_render_and_publish` 在發佈拋 `AssetPublishError` 時**回 None**（絕不回猜的網址／絕不外拋）；
2. 呼叫端拿到 None → 不推圖、退送 Flex（§1：提醒一定送達）；
3. 突變：拿掉降級分支（except 改為不攔）→ 本檔必紅。
只加測試、不改行為；零網路。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

from infra.asset_publish import AssetPublishError  # noqa: E402
from scripts import dividend_calendar_notify as M  # noqa: E402
from tests.test_dividend_notify_image_v19526 import _PNG, _ok_render, wired  # noqa: E402,F401

_CAL: dict = {}


def _publish_raises(monkeypatch, exc: Exception):
    import infra.asset_publish as AP
    calls = []

    def _boom(data, path, **k):
        calls.append(path)
        raise exc
    monkeypatch.setattr(AP, "publish_asset", _boom)
    return calls


@pytest.mark.parametrize("msg", ["403 forbidden", "缺 GITHUB_TOKEN", "GitHub API 網路錯誤:ConnectionError"])
def test_render_and_publish_returns_none_on_asset_publish_error(monkeypatch, msg):
    _ok_render(monkeypatch)
    calls = _publish_raises(monkeypatch, AssetPublishError(msg))
    out = M._render_and_publish(_CAL, 2026, 12)
    assert out is None                                    # 不回猜的網址、不外拋
    assert calls == ["dividend-calendar/2026-12.png"]     # 確實走到發佈那一步才降級（非前段誤擋）


def test_render_and_publish_logs_fallback_reason(monkeypatch, capsys):
    _ok_render(monkeypatch)
    _publish_raises(monkeypatch, AssetPublishError("403 forbidden"))
    assert M._render_and_publish(_CAL, 2026, 12) is None
    err = capsys.readouterr()
    assert "AssetPublishError" in (err.out + err.err) and "退 Flex" in (err.out + err.err)


def test_caller_falls_back_to_flex_when_render_and_publish_returns_none(monkeypatch, wired):  # noqa: F811
    monkeypatch.setattr(M, "_render_and_publish", lambda cal, y, m: None)
    assert M.main([]) == 0
    assert not wired["image"] and len(wired["flex"]) == 1


def test_caller_via_real_function_publish_error_still_flex(monkeypatch, wired):  # noqa: F811
    """端到端：真 `_render_and_publish`＋發佈拋 AssetPublishError → 不推圖、Flex 送達、不 raise。"""
    _ok_render(monkeypatch)
    _publish_raises(monkeypatch, AssetPublishError("403 forbidden"))
    assert M.main([]) == 0
    assert not wired["image"] and len(wired["flex"]) == 1


def test_mutant_without_degrade_branch_is_caught(monkeypatch):
    """突變驗證：拿掉降級分支（發佈段不攔例外）→ 例外外拋；以此證明上列斷言真能抓到該回歸。"""
    _ok_render(monkeypatch)
    _publish_raises(monkeypatch, AssetPublishError("403 forbidden"))
    src = Path(M.__file__).read_text(encoding="utf-8")
    needle = "    except Exception as _e:  # noqa: BLE001 — 發佈失敗(缺 token/權限/網路)→ 退 Flex"
    assert needle in src                                   # 降級分支存在（改文案時此處須同步）
    mutated = src.replace(needle, "    except KeyError as _e:  # MUTANT")
    ns: dict = {"__name__": "mutant_notify", "__file__": M.__file__}
    exec(compile(mutated, M.__file__, "exec"), ns)         # noqa: S102 — 測試內受控突變
    with pytest.raises(AssetPublishError):
        ns["_render_and_publish"](_CAL, 2026, 12)
