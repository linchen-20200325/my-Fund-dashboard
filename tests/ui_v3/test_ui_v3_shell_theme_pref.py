# -*- coding: utf-8 -*-
"""偏好記憶純邏輯 `ui_v3/shell/theme_pref.py` 的測試（客戶 D3；G c7477543523 八條必備）。

本檔證明的是「純邏輯映射正確、守衛鎖得住」；**不證明**任何 Streamlit 實際行為（換頁、刷新、新分頁、OAuth 清參數、rerun／首繪＝第 8 條，NOT VERIFIED）。
惡意值字串一律在本檔現編（負控不寫進被掃描的模組本體）。
"""
from __future__ import annotations

import ast
import inspect

import pytest

from ui_v3.shell import theme_pref as tp

OTHER = {"code": ["AUTH-CODE-1"], "state": ["STATE-1"], "scope": ["openid"], "utm": ["x"]}   # 其他網址鍵（含 OAuth 敏感參數）

EVIL = [
    "Dark", "DARK", "Light", "LIGHT", " dark", "dark ", "dark\n", "\tlight", "", "darkk", "lig", "darklight",
    "dark\x00", "dark;}body{background:red}", "<script>alert(1)</script>", "javascript:alert(1)", "../../etc/passwd",
    "ｄａｒｋ", "dark%00", "d" * 10_000, "light" * 500, "1", "true", "None", "null", "dark,light", "dark&theme=light",
]


class FakeParams:
    """模擬 `st.query_params`：只允許碰 `theme`；對其他鍵的讀寫、迭代、計數、清空一律拋 AssertionError（鎖第 3、4 條）。"""

    def __init__(self, theme=None, other=None):
        self._d = {}
        if theme is not None:
            self._d["theme"] = list(theme) if isinstance(theme, (list, tuple)) else [theme]
        self._other = {k: list(v) for k, v in (other or {}).items()}
        self.reads = []
        self.writes = []
        self.deletes = []

    def _check(self, key):
        assert key == "theme", f"碰到了 theme 以外的網址鍵：{key!r}"

    def get_all(self, key):
        self._check(key)
        self.reads.append(key)
        return list(self._d.get(key, []))

    def get(self, key, default=None):
        self._check(key)
        self.reads.append(key)
        v = self._d.get(key)
        return default if not v else v[-1]

    def __setitem__(self, key, value):
        self._check(key)
        self.writes.append((key, value))
        self._d[key] = [value]

    def __delitem__(self, key):
        self._check(key)
        self.deletes.append(key)
        del self._d[key]

    def __contains__(self, key):
        self._check(key)
        return key in self._d

    def __iter__(self):
        raise AssertionError("不得迭代網址參數")

    def __len__(self):
        raise AssertionError("不得計數網址參數")

    def keys(self):
        raise AssertionError("不得列舉網址參數")

    items = values = clear = update = to_dict = from_dict = copy = keys

    @property
    def theme(self):
        return list(self._d.get("theme", []))

    def other_snapshot(self):
        return {k: list(v) for k, v in self._other.items()}


class FakeSession(dict):
    """模擬 `st.session_state`：只允許讀寫 `ui_v3_theme_mode`。"""

    def get(self, key, default=None):
        assert key == tp.THEME_SESSION_KEY, f"碰到了偏好鍵以外的 session 鍵：{key!r}"
        return super().get(key, default)

    def __setitem__(self, key, value):
        assert key == tp.THEME_SESSION_KEY, f"寫了偏好鍵以外的 session 鍵：{key!r}"
        super().__setitem__(key, value)


# ── 第 1 條：枚舉、fail closed、不報錯 ──────────────────────────────────────────────────────────────
def test_parse_mode_accepts_only_the_two_literals():
    assert tp.parse_mode("light") == "light" and tp.parse_mode("dark") == "dark"


@pytest.mark.parametrize("raw", EVIL)
def test_parse_mode_rejects_every_evil_string_without_raising(raw):
    assert tp.parse_mode(raw) is None


@pytest.mark.parametrize("raw", [None, 0, 1, True, False, 1.5, b"dark", bytearray(b"dark"), ["dark"], ("dark",), {"dark"}, object()])
def test_parse_mode_rejects_non_strings(raw):
    assert tp.parse_mode(raw) is None


def test_parse_mode_rejects_str_subclass():
    class S(str):
        pass

    assert tp.parse_mode(S("dark")) is None


@pytest.mark.parametrize("raw", EVIL)
def test_evil_url_value_fails_closed_to_light_and_is_removed(raw):
    params, session = FakeParams(raw, OTHER), FakeSession()
    r = tp.resolve_theme(session, params)
    assert (r.mode, r.source) == ("light", tp.SOURCE_FAIL_CLOSED)
    assert params.theme == []                                  # 非法值被清掉，不留在網址
    assert params.other_snapshot() == OTHER


@pytest.mark.parametrize("values", [["dark", "dark"], ["dark", "light"], ["light", "dark"], ["dark", "Dark"], ["", "dark"]])
def test_duplicate_theme_keys_fail_closed(values):
    params, session = FakeParams(values), FakeSession()
    r = tp.resolve_theme(session, params)
    assert (r.mode, r.source) == ("light", tp.SOURCE_FAIL_CLOSED) and params.theme == []


def test_read_url_mode_helper():
    assert tp.read_url_mode(FakeParams("dark")) == "dark"
    assert tp.read_url_mode(FakeParams("light")) == "light"
    assert tp.read_url_mode(FakeParams()) is None
    assert tp.read_url_mode(FakeParams(["dark", "dark"])) is None
    assert tp.read_url_mode(FakeParams("DARK")) is None


def test_params_without_get_all_fall_back_to_get_and_still_fail_closed():
    assert tp.resolve_theme(FakeSession(), {"theme": "dark"}).mode == "dark"          # 純 dict 只有 .get
    assert tp.resolve_theme(FakeSession(), {"theme": ["dark", "light"]}).mode == "light"
    assert tp.resolve_theme(FakeSession(), {"theme": "<x>"}).mode == "light"


def test_get_all_returning_a_non_list_fails_closed():
    class Odd(FakeParams):
        def get_all(self, key):
            return "dark"

    r = tp.resolve_theme(FakeSession(), Odd("dark"))
    assert r.mode == "light" and r.source == tp.SOURCE_FAIL_CLOSED


# ── 解析順序與鏡像 ────────────────────────────────────────────────────────────────────────────────
def test_fresh_session_no_param_is_default_light_and_writes_nothing():
    params, session = FakeParams(None, OTHER), FakeSession()
    r = tp.resolve_theme(session, params)
    assert (r.mode, r.source) == ("light", tp.SOURCE_DEFAULT)
    assert params.writes == [] and params.deletes == []
    assert session[tp.THEME_SESSION_KEY] == "light"


def test_fresh_session_dark_param_is_adopted_without_rewriting_url():
    params, session = FakeParams("dark", OTHER), FakeSession()
    r = tp.resolve_theme(session, params)
    assert (r.mode, r.source) == ("dark", tp.SOURCE_URL)
    assert params.writes == [] and params.deletes == [] and params.theme == ["dark"]


def test_fresh_session_light_param_is_adopted_and_canonicalised_away():
    params, session = FakeParams("light"), FakeSession()
    r = tp.resolve_theme(session, params)
    assert (r.mode, r.source) == ("light", tp.SOURCE_URL) and params.theme == []


def test_page_navigation_cleared_url_is_rewritten_from_session():
    """換頁後網址參數被 Streamlit 清空、但 session 仍記得 dark → 下一次渲染把網址寫回（第 6 條的「重新寫回」）。"""
    session = FakeSession({tp.THEME_SESSION_KEY: "dark"})
    params = FakeParams(None, OTHER)
    r = tp.resolve_theme(session, params)
    assert (r.mode, r.source) == ("dark", tp.SOURCE_SESSION)
    assert params.writes == [("theme", "dark")] and params.theme == ["dark"]
    assert params.other_snapshot() == OTHER


def test_session_wins_over_a_conflicting_url_and_url_is_realigned():
    session = FakeSession({tp.THEME_SESSION_KEY: "dark"})
    params = FakeParams("light")
    assert tp.resolve_theme(session, params).mode == "dark" and params.theme == ["dark"]
    session2 = FakeSession({tp.THEME_SESSION_KEY: "light"})
    params2 = FakeParams("dark")
    assert tp.resolve_theme(session2, params2).mode == "light" and params2.theme == []


def test_second_resolve_is_idempotent_and_writes_nothing_more():
    session, params = FakeSession({tp.THEME_SESSION_KEY: "dark"}), FakeParams(None)
    tp.resolve_theme(session, params)
    n_w, n_d = len(params.writes), len(params.deletes)
    r = tp.resolve_theme(session, params)
    assert r.mode == "dark" and (len(params.writes), len(params.deletes)) == (n_w, n_d)


@pytest.mark.parametrize("junk", ["DARK", "x", "", 5, None, ["dark"], object()])
def test_junk_session_value_is_ignored_then_url_or_default_applies(junk):
    session = FakeSession({tp.THEME_SESSION_KEY: junk})
    assert tp.resolve_theme(session, FakeParams("dark")).mode == "dark"
    session = FakeSession({tp.THEME_SESSION_KEY: junk})
    assert tp.resolve_theme(session, FakeParams()).mode == "light"
    assert session[tp.THEME_SESSION_KEY] == "light"            # 壞值被覆寫成合法值


# ── set_theme（使用者切換）────────────────────────────────────────────────────────────────────────
def test_set_theme_dark_then_light_mirrors_to_url():
    session, params = FakeSession(), FakeParams(None, OTHER)
    r = tp.set_theme(session, params, "dark")
    assert (r.mode, r.source) == ("dark", tp.SOURCE_SESSION) and params.theme == ["dark"]
    r = tp.set_theme(session, params, "light")
    assert r.mode == "light" and params.theme == [] and params.other_snapshot() == OTHER
    assert session[tp.THEME_SESSION_KEY] == "light"


@pytest.mark.parametrize("raw", EVIL + [None, 1, ["dark"]])
def test_set_theme_with_bad_value_fails_closed_to_light_without_raising(raw):
    session, params = FakeSession({tp.THEME_SESSION_KEY: "dark"}), FakeParams("dark", OTHER)
    r = tp.set_theme(session, params, raw)
    assert (r.mode, r.source) == ("light", tp.SOURCE_FAIL_CLOSED)
    assert session[tp.THEME_SESSION_KEY] == "light" and params.theme == [] and params.other_snapshot() == OTHER


# ── 第 2 條：永不回顯 ─────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("raw", ["<script>alert(1)</script>", "dark;}body{background:red}", "SECRET-ABC-123"])
def test_raw_value_never_appears_in_any_return_value_or_exception(raw):
    params, session = FakeParams(raw, OTHER), FakeSession()
    r = tp.resolve_theme(session, params)
    assert raw not in repr(r) and raw not in str(r)
    r2 = tp.set_theme(FakeSession(), FakeParams(), raw)
    assert raw not in repr(r2)
    with pytest.raises(ValueError) as ei:
        tp.ThemeResolution(mode=raw, source=tp.SOURCE_DEFAULT)
    assert raw not in str(ei.value)
    with pytest.raises(ValueError) as ei:
        tp.ThemeResolution(mode="light", source=raw)
    assert raw not in str(ei.value)
    assert set(vars(tp)) >= {"MODES"} and raw not in str(tp.MODES)


def test_resolution_mode_is_always_one_of_the_two_constants():
    for raw in EVIL:
        assert tp.resolve_theme(FakeSession(), FakeParams(raw)).mode in ("light", "dark")


# ── 第 3、4 條：只碰 theme 一個鍵；其他網址鍵與 OAuth 參數原封不動 ──────────────────────────────────────
@pytest.mark.parametrize("theme", [None, "dark", "light", "DARK", ["dark", "light"], "<x>"])
@pytest.mark.parametrize("held", [None, "dark", "light", "junk"])
def test_only_the_theme_key_is_ever_touched_and_other_keys_survive(theme, held):
    params = FakeParams(theme, OTHER)             # FakeParams 對其他鍵、迭代、計數、清空一律 AssertionError
    session = FakeSession({} if held is None else {tp.THEME_SESSION_KEY: held})
    tp.resolve_theme(session, params)
    tp.set_theme(session, params, "dark")
    tp.set_theme(session, params, "light")
    assert set(params.reads) <= {"theme"} and set(k for k, _ in params.writes) <= {"theme"} and set(params.deletes) <= {"theme"}
    assert params.other_snapshot() == OTHER
    assert set(session) == {tp.THEME_SESSION_KEY}


def test_no_oauth_parameter_name_is_known_to_the_module():
    src = inspect.getsource(tp)
    code_strings = [n.value for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    for name in ("code", "state", "scope", "authuser", "prompt", "hd", "error", "iss", "token", "access", "id_token"):
        assert name not in code_strings, name


# ── 第 5 條與全模組 AST 鎖 ───────────────────────────────────────────────────────────────────────────
def _tree():
    return ast.parse(inspect.getsource(tp))


def test_imports_are_stdlib_only_and_minimal():
    roots = set()
    for n in ast.walk(_tree()):
        if isinstance(n, ast.Import):
            roots |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            roots.add((n.module or "").split(".")[0])
    assert roots <= {"__future__", "dataclasses", "typing"}, roots


def test_no_string_building_logging_or_printing_anywhere():
    t = _tree()
    assert not [n for n in ast.walk(t) if isinstance(n, ast.JoinedStr)], "不得有 f-string（防回顯／拼 HTML／CSS／訊息）"
    assert not [n for n in ast.walk(t) if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod)], "不得用 % 格式化"
    called = {n.func.id for n in ast.walk(t) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert not (called & {"print", "repr", "str", "format", "eval", "exec", "open", "setattr", "__import__"}), called
    for n in ast.walk(t):   # getattr 只准用一次、第二引數是字面 "get_all"（探測 QueryParams 的多值讀取；不是動態取名）
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "getattr":
            assert isinstance(n.args[1], ast.Constant) and n.args[1].value == "get_all"
    attrs = {n.attr for n in ast.walk(t) if isinstance(n, ast.Attribute)}
    assert not (attrs & {"format", "format_map", "join", "keys", "items", "values", "clear", "update", "from_dict", "to_dict", "copy", "pop", "popitem",
                         "setdefault", "info", "warning", "error", "debug", "exception", "write", "markdown", "html", "cookies", "components"}), attrs
    assert attrs <= {"get", "get_all", "mode", "source"}, attrs   # 只用兩個讀取方法＋自己 dataclass 的兩欄


def test_every_raise_carries_only_a_constant_message():
    for n in ast.walk(_tree()):
        if isinstance(n, ast.Raise):
            call = n.exc
            assert isinstance(call, ast.Call) and all(isinstance(a, ast.Constant) for a in call.args) and not call.keywords


def test_string_constants_are_a_closed_set():
    t = _tree()
    doc_ids = set()
    for n in ast.walk(t):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef)) and n.body:
            f = n.body[0]
            if isinstance(f, ast.Expr) and isinstance(f.value, ast.Constant) and isinstance(f.value.value, str):
                doc_ids.add(id(f.value))
    for n in ast.walk(t):   # `__all__` 的名字清單不算執行期字串
        if isinstance(n, ast.Assign) and any(isinstance(x, ast.Name) and x.id == "__all__" for x in n.targets):
            doc_ids |= {id(c) for c in ast.walk(n.value) if isinstance(c, ast.Constant)}
    consts = {n.value for n in ast.walk(t) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc_ids}
    allowed = {"light", "dark", "theme", "ui_v3_theme_mode", "session", "url", "default", "fail_closed", "absent", "valid", "invalid",
               "mode 不在允許的兩個值內", "source 不在允許的集合內", "get_all"}
    assert consts <= allowed, consts - allowed


def test_no_forbidden_storage_names_in_code():
    names = {n.id for n in ast.walk(_tree()) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(_tree()) if isinstance(n, ast.Attribute)}
    lowered = {x.lower() for x in names}
    for bad in ("cookie", "cookies", "localstorage", "sessionstorage", "streamlit", "st", "components", "javascript", "script", "experimental_set_query_params",
                "query_params", "secrets", "environ", "requests", "gspread"):
        assert bad not in lowered, bad


def test_module_never_enumerates_params_even_with_the_strict_fake():
    """FakeParams 對 keys／items／迭代／len／clear 一律 AssertionError；全部公開函式跑過一輪不得觸發。"""
    for fn in (lambda p, s: tp.resolve_theme(s, p), lambda p, s: tp.set_theme(s, p, "dark"), lambda p, s: tp.read_url_mode(p)):
        fn(FakeParams("dark", OTHER), FakeSession())
        fn(FakeParams(["dark", "light"], OTHER), FakeSession({tp.THEME_SESSION_KEY: "dark"}))


def test_public_surface_is_exactly_the_declared_all():
    assert set(tp.__all__) <= set(dir(tp))
    assert tp.MODES == ("light", "dark") and tp.DEFAULT_MODE == "light" and tp.THEME_QUERY_KEY == "theme"
    assert tp.THEME_SESSION_KEY != tp.THEME_QUERY_KEY
