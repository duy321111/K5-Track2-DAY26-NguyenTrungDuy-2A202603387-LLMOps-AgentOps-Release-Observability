"""Tests tự viết cho Bonus B1 (StickyRouter)."""

from lab.canary import StickyRouter


def _find_session_in_range(router: StickyRouter, low: int, high: int, start: int = 0) -> str:
    """Tìm một session_id có bucket nằm trong [low, high)."""
    i = start
    while True:
        sid = f"ticket-{i}"
        b = router.bucket(sid)
        if low <= b < high:
            return sid
        i += 1


def test_sticky_session_does_not_flip_on_ramp_up():
    """Session đã gán 'stable' ở mức 5% không được đổi sang 'canary' khi tăng lên 25% -> 50% -> 100%.

    Test này sẽ FAIL nếu `assign()` bốc thăm lại theo `bucket(sid) < canary_percent` ở mỗi lượt.
    """
    router = StickyRouter(salt="logix-test")
    router.set_percent(5)

    # Tìm session có bucket trong [5, 25): ở 5% sẽ là stable, nhưng nếu bốc lại ở 25% sẽ thành canary
    sid = _find_session_in_range(router, 5, 25)
    assert router.assign(sid) == "stable"

    for pct in (25, 50, 100):
        router.set_percent(pct)
        assert router.assign(sid) == "stable"


def test_abort_drains_existing_canary_and_routes_new_sessions_to_stable():
    """Sau khi abort():
    - Trả về danh sách session đang ở canary (sắp xếp tăng dần) để drain có kiểm soát.
    - Session canary đang mở vẫn giữ 'canary' cho đến khi kết thúc.
    - Mọi session mới (kể cả có bucket < 5) đều đi vào 'stable'.
    """
    router = StickyRouter(salt="logix-test")
    router.set_percent(25)

    c1 = _find_session_in_range(router, 0, 25, start=100)
    c2 = _find_session_in_range(router, 0, 25, start=200)
    s1 = _find_session_in_range(router, 25, 100, start=300)

    assert router.assign(c2) == "canary"
    assert router.assign(c1) == "canary"
    assert router.assign(s1) == "stable"

    to_drain = router.abort()
    assert router.aborted is True
    assert router.canary_percent == 0
    assert to_drain == sorted([c1, c2])

    # Session đang mở không bị đổi bundle đột ngột
    assert router.assign(c1) == "canary"
    assert router.assign(c2) == "canary"
    assert router.assign(s1) == "stable"

    # Session mới kể cả bucket nhỏ vẫn phải đi stable
    new_low_bucket = _find_session_in_range(router, 0, 5, start=500)
    assert router.assign(new_low_bucket) == "stable"

    # Khi kết thúc session canary, nó không còn trong danh sách drain
    router.end_session(c1)
    assert router.abort() == [c2]
