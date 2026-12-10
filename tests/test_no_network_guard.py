"""測試斷網守衛本身：非 loopback 與 proxy 埠必被擋；loopback 放行；allow_network 標記可放行。不連網。"""
from __future__ import annotations

import socket

import pytest


def test_non_loopback_is_blocked():
    s = socket.socket()
    try:
        with pytest.raises(ConnectionError, match="斷網守衛"):
            s.connect(("93.184.216.34", 443))
    finally:
        s.close()


def test_proxy_port_on_loopback_is_blocked(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:33707")
    s = socket.socket()
    try:
        with pytest.raises(ConnectionError, match="斷網守衛"):
            s.connect(("127.0.0.1", 33707))
    finally:
        s.close()


def test_loopback_is_allowed():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    c = socket.socket()
    try:
        c.connect(srv.getsockname())     # 不丟斷網守衛的 ConnectionError
    finally:
        c.close()
        srv.close()


@pytest.mark.allow_network
def test_allow_network_marker_disables_guard_without_connecting():
    # 只驗證守衛已拆（connect 是原版）；不實際連線
    from tests import conftest as C  # noqa: F401
    assert socket.socket.connect is C._REAL_CONNECT
