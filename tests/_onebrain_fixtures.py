"""tests/ 共用（不是測試檔）：以**明確檔案路徑**載入 `tests/fixtures/onebrain/` 的測試夾具（假 Provider、合成准入輔助）。

不依賴頂層名稱 `fixtures`：若環境另有 regular 的 `fixtures` 套件（有 `__init__.py`）遮蔽了 `tests/fixtures`（namespace），
`from fixtures.onebrain… import` 會失敗；本載入器直接以檔案路徑載入，不受影響（P #7369863035 §6-2）。
同一路徑只載入一次（同名 `sys.modules` 登記），讓不同測試檔共用同一個 `FakeScenario` Enum。
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys
from types import ModuleType

FAKE_PROVIDER_FIXTURE_PATH = pathlib.Path(__file__).resolve().parent / "fixtures" / "onebrain" / "fake_provider.py"
_MODULE_NAME = "_onebrain_fake_provider_fixture"


def load_fake_provider(path: pathlib.Path = FAKE_PROVIDER_FIXTURE_PATH, name: str = _MODULE_NAME) -> ModuleType:
    cached = sys.modules.get(name)
    if cached is not None and getattr(cached, "__file__", None) == str(path):
        return cached
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"無法載入測試夾具：{path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # Enum／dataclass 需要模組已登記
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return mod


SYNTHETIC_ADMIT_FIXTURE_PATH = pathlib.Path(__file__).resolve().parent / "fixtures" / "onebrain" / "synthetic_admit.py"


def load_synthetic_admit() -> ModuleType:
    """合成權利宣告的測試用准入輔助（`tests/fixtures/onebrain/synthetic_admit.py`）。產品 API 沒有此能力。"""
    return load_fake_provider(path=SYNTHETIC_ADMIT_FIXTURE_PATH, name="_onebrain_synthetic_admit_fixture")


def admit_synthetic(cards):
    return load_synthetic_admit().admit_synthetic(cards)


def effective_right_synthetic(grant, axis):
    return load_synthetic_admit().effective_right_synthetic(grant, axis)
