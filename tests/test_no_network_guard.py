"""測試斷網守衛本身：非 loopback 與 proxy 埠必被擋（connect／connect_ex）；loopback 放行；allow_network 標記可放行。不連網。

涵蓋範圍（已知限制）：只攔 function-scope 內、本行程的 `socket.socket.connect`／`connect_ex`。
子行程、module／session 層 fixture、測試收集期的連線，都不受守衛。
"""
from __future__ import annotations

import errno
import socket

import pytest


def test_non_loopback_is_blocked():
    s = socket.socket()
    try:
        with pytest.raises(ConnectionError, match="斷網守衛"):
            s.connect(("93.184.216.34", 443))
    finally:
        s.close()


def test_non_loopback_connect_ex_is_blocked_and_returns_errno():
    s = socket.socket()
    try:
        assert s.connect_ex(("93.184.216.34", 443)) == errno.ECONNREFUSED
    finally:
        s.close()


def test_proxy_port_on_loopback_is_blocked(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:33707")
    s = socket.socket()
    try:
        with pytest.raises(ConnectionError, match="斷網守衛"):
            s.connect(("127.0.0.1", 33707))
        assert s.connect_ex(("127.0.0.1", 33707)) == errno.ECONNREFUSED
    finally:
        s.close()


def test_loopback_is_allowed():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    c = socket.socket()
    try:
        c.connect(srv.getsockname())     # 不丟斷網守衛的 ConnectionError
        c2 = socket.socket()
        try:
            assert c2.connect_ex(srv.getsockname()) == 0
        finally:
            c2.close()
    finally:
        c.close()
        srv.close()


def test_guard_is_installed_in_unmarked_tests(request):
    assert socket.socket.connect is not request.config._real_socket_connect
    assert socket.socket.connect_ex is not request.config._real_socket_connect_ex


@pytest.mark.allow_network
def test_allow_network_marker_leaves_real_connect_untouched(request):
    """守衛的真實參照在 pytest_configure（任何 fixture 之前）固定；刪掉 fixture 的標記分支，這條會轉紅。不實際連線。"""
    assert socket.socket.connect is request.config._real_socket_connect
    assert socket.socket.connect_ex is request.config._real_socket_connect_ex
