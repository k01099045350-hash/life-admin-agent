from datetime import date

from subagent import ics
from subagent.models import Subscription

T = date(2026, 12, 7)


def test_calendar_has_events_alarms_and_rrule():
    subs = [
        Subscription(id="s1", service_name="Netflix", amount=17000, amount_krw=17000, billing_cycle="monthly", next_billing_date="2026-12-20"),
        Subscription(id="s2", service_name="Adobe", amount=26000, amount_krw=26000, billing_cycle="monthly", is_free_trial=True, trial_end_date="2026-12-09"),
        Subscription(id="s3", service_name="X", amount=1000, amount_krw=1000, billing_cycle="monthly", next_billing_date="2026-12-31"),
        Subscription(id="s4", service_name="Gone", amount=1000, amount_krw=1000, billing_cycle="monthly", next_billing_date="2026-12-10", status="cancelled"),
    ]
    text, events = ics.calendar_for(subs, T)
    assert [e["uid"] for e in events] == ["s2-trial@subagent", "s1-pay@subagent", "s3-pay@subagent"]
    assert text.startswith("BEGIN:VCALENDAR\r\n") and text.endswith("END:VCALENDAR\r\n")
    assert "DTSTART;VALUE=DATE:20261220" in text and "RRULE:FREQ=MONTHLY" in text
    assert text.count("BEGIN:VALARM") == 3 and "TRIGGER:-P1D" in text and "TRIGGER:-P3D" in text
    assert events[2]["rrule"] is None  # 31일은 반복 없이 한 번만
    assert "17\\,000원" in text  # 쉼표 이스케이프
    for line in text.split("\r\n"):
        assert len(line.encode()) <= 75


def test_prepare_calendar_tool():
    from subagent.store import Store
    from subagent.seed import seed_if_empty
    from subagent.tools import ToolExecutor
    ex = ToolExecutor(Store(), T)
    seed_if_empty(ex.store)
    out = ex.run("prepare_calendar", {"remind_days": 3})
    assert out["events"] and ex.calendar_ics.startswith("BEGIN:VCALENDAR")
