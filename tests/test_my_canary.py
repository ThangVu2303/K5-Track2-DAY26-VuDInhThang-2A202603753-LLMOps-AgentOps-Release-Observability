"""Test tự viết cho B1: cohort được gán một lần và giữ nguyên trong cả session."""

from lab.canary import StickyRouter

SESSIONS = [f"ticket-{i}" for i in range(500)]


def test_open_sessions_keep_bundle_when_percent_changes():
    r = StickyRouter()
    r.set_percent(5)
    before = {s: r.assign(s) for s in SESSIONS}
    assert set(before.values()) == {"canary", "stable"}
    for percent in (25, 50, 0):  # tăng dần rồi hạ về 0: bốc thăm lại ở mỗi lượt sẽ làm đổi cohort
        r.set_percent(percent)
        assert {s: r.assign(s) for s in SESSIONS} == before


def test_new_sessions_follow_current_percent():
    r = StickyRouter()
    r.set_percent(25)
    share = sum(r.assign(s) == "canary" for s in SESSIONS) / len(SESSIONS)
    assert 0.18 < share < 0.32


def test_abort_drains_open_canary_and_sends_new_sessions_to_stable():
    r = StickyRouter()
    r.set_percent(50)
    before = {s: r.assign(s) for s in SESSIONS}
    assert r.abort() == sorted(s for s, c in before.items() if c == "canary")
    assert {s: r.assign(s) for s in SESSIONS} == before  # session đang mở không bị đổi giữa chừng
    r.set_percent(100)  # lỡ tăng lại tỉ lệ sau abort vẫn không có canary mới
    assert all(r.assign(f"new-{i}") == "stable" for i in range(100))


def test_ended_session_is_reassigned_at_current_percent():
    r = StickyRouter()
    r.set_percent(100)
    assert r.assign("ticket-1") == "canary"
    r.end_session("ticket-1")
    assert r.abort() == []
    assert r.assign("ticket-1") == "stable"
