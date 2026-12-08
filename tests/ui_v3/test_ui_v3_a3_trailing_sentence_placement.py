# -*- coding: utf-8 -*-
"""A3 尾綴「未載入真資料前，不會執行任何篩選或排序。」的位置守衛（GPT c7500130763 ② 候選 A）。

- `browse_scope_note` 只剩 D-F3 原句（逐字，不帶尾綴）；
- 尾綴只出現在「未載入」狀態區（`data-note="not-loaded-no-filter"`），載入／失敗等狀態不得出現；
- 尾綴維持暫行字樣（虛線），走 Copy Gate，本檔不宣稱它已核准。
"""
from __future__ import annotations

from ui_v3.pages import exp_lookup as exp
from ui_v3.viewmodels import exp_browse as B

D_F3 = "本次瀏覽中，換頁返回會保留篩選條件；重新整理會回到預設。不存檔、不跨裝置。"
TAIL = "未載入真資料前，不會執行任何篩選或排序。"


def _controls():
    return B.default_controls()


def test_scope_note_is_exactly_the_d_f3_sentence_without_the_tail():
    assert exp.W.text("browse_scope_note") == D_F3                # 逐字相等：沒有任何尾綴
    note = exp.browse_title_html()
    assert D_F3 in note
    assert TAIL not in note


def test_tail_only_in_not_loaded_state_and_stays_pending():
    html = exp.browse_state_html(B.build_browse_view(None, _controls()))
    assert 'data-note="not-loaded-no-filter"' in html and TAIL in html
    assert "data-pending-wording" in html.split('data-note="not-loaded-no-filter"')[1].split("</div>")[0]   # 仍是暫行（虛線）字樣


def test_tail_absent_when_dataset_is_loaded_even_if_empty():
    snap = B.BrowseSnapshot(status=B.SNAPSHOT_LOADED)
    html = exp.browse_state_html(B.build_browse_view(snap, _controls()))
    assert TAIL not in html                                  # 已載入（資料集為空）時不得宣稱「未載入」


def test_negative_control_old_combined_sentence_is_detected():
    old = D_F3 + TAIL                                        # 舊版把尾綴黏在 D-F3 原句後
    assert old != D_F3 and old.startswith(D_F3)
    assert TAIL in old and TAIL not in D_F3
