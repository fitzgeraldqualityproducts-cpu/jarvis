"""One Short a day: no posting day is left out because of the hour, and never two on one day."""
import datetime
import random

import pytest

CENTRAL = datetime.timezone(datetime.timedelta(hours=-6))


def _t(day, hour, month=12):
    return datetime.datetime(2026, month, day, hour, tzinfo=CENTRAL).timestamp()


def _when(t):
    return datetime.datetime.fromtimestamp(t, CENTRAL)


@pytest.fixture
def daily(monkeypatch):
    from studio import config, db, timing
    config.set_values(min_hours_between=20, posts_per_week=7)

    class Pace:
        n = 0

        def hour(self, h):
            monkeypatch.setattr(timing, "hour", lambda now=None: h)

        def book(self, t, status="scheduled"):
            Pace.n += 1
            db.insert("INSERT INTO publish_jobs(video_id, publish_at, status) VALUES(?,?,?)", 5000 + Pace.n, str(t), status)
    return Pace()


@pytest.mark.parametrize("last", [12, 17, 20])
@pytest.mark.parametrize("wanted", [12, 17, 20])
def test_the_next_day_is_used_whatever_the_two_hours_are(daily, last, wanted):
    from studio import publish
    daily.book(_t(28, last))
    daily.hour(wanted)
    slot = _when(publish.next_slot(_t(28, 9)))
    assert (slot.day, slot.hour) == (29, wanted)


def test_60_days_have_60_shorts_one_each(daily):
    from studio import publish
    rnd = random.Random(7)
    now, days = _t(1, 6), []
    for _ in range(60):
        daily.hour(rnd.choice((12, 17, 20)))
        slot = publish.next_slot(now)
        daily.book(slot)
        days.append(_when(slot).date())
        now = slot - 24 * 3600
    assert all((b - a).days == 1 for a, b in zip(days, days[1:]))


def test_a_short_ready_after_the_wanted_hour_takes_a_later_one_today(daily):
    from studio import publish
    daily.book(_t(27, 20))
    daily.hour(12)
    assert _when(publish.next_slot(_t(28, 11))).hour == 17
    assert _when(publish.next_slot(_t(28, 16))).hour == 20
    late = _when(publish.next_slot(_t(28, 19)))                      # under 3 hours to the last one: tomorrow
    assert (late.day, late.hour) == (29, 12)


def test_never_a_second_short_on_the_same_day(daily):
    from studio import publish
    daily.book(_t(28, 12))
    daily.hour(20)
    assert _when(publish.next_slot(_t(28, 13))).day == 29


def test_the_weekly_limit_still_holds(daily):
    from studio import config, publish
    config.set_values(posts_per_week=5)
    daily.hour(17)
    days = []
    for _ in range(12):
        slot = publish.next_slot(_t(1, 6))
        daily.book(slot)
        days.append(_when(slot).date())
    assert all(sum(1 for x in days if 0 <= (d - x).days < 7) <= 5 for d in days)


def test_a_short_youtube_refused_gives_its_day_back(daily):
    from studio import publish
    daily.book(_t(28, 17), "failed")
    daily.hour(17)
    assert _when(publish.next_slot(_t(28, 9))).day == 28
