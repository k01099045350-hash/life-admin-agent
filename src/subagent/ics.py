"""캘린더(.ics) 내보내기. 결제일·무료체험 종료일을 알림과 함께 캘린더 파일로 만든다 (RFC 5545)."""
from datetime import date, datetime, timedelta, timezone

from . import calc
from .models import Subscription


def _esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> list[str]:
    """75바이트마다 줄을 접는다 (한글은 UTF-8 3바이트)."""
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode()) > 75:
            out.append(cur)
            cur = " " + ch
        else:
            cur += ch
    out.append(cur)
    return out


def build_events(subs: list[Subscription], today: date, remind_days: int = 3) -> list[dict]:
    events = []
    for s in subs:
        if s.status != "active":
            continue
        d = calc.next_payment(s, today)
        if d is None:
            continue
        if s.is_free_trial:
            events.append({
                "uid": f"{s.id}-trial@subagent", "date": d, "rrule": None, "remind_days": 1,
                "summary": f"⏰ {s.service_name} 무료체험 종료",
                "description": f"오늘 체험이 끝나면 {s.amount_krw:,}원이 결제될 수 있어요. 계속 쓸지 정하세요.",
            })
            continue
        rrule = None
        if d.day <= 28:  # 29~31일은 달마다 없을 수 있어 반복 대신 한 번만 넣는다
            rrule = {"monthly": "FREQ=MONTHLY", "yearly": "FREQ=YEARLY", "weekly": "FREQ=WEEKLY"}.get(s.billing_cycle)
        events.append({
            "uid": f"{s.id}-pay@subagent", "date": d, "rrule": rrule, "remind_days": remind_days,
            "summary": f"💳 {s.service_name} 결제 {s.amount_krw:,}원",
            "description": f"{s.service_name} 구독료 {s.amount_krw:,}원이 결제돼요. 계속 쓸지 확인해 보세요.",
        })
    return sorted(events, key=lambda e: e["date"])


def to_ics(events: list[dict]) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//subagent//구독 정리 에이전트//KO",
             "CALSCALE:GREGORIAN", "X-WR-CALNAME:구독 결제 알림"]
    for e in events:
        d: date = e["date"]
        lines += [
            "BEGIN:VEVENT",
            f"UID:{e['uid']}",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{d:%Y%m%d}",
            f"DTEND;VALUE=DATE:{d + timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{_esc(e['summary'])}",
            f"DESCRIPTION:{_esc(e['description'])}",
        ]
        if e["rrule"]:
            lines.append(f"RRULE:{e['rrule']}")
        lines += [
            "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_esc(e['summary'])}",
            f"TRIGGER:-P{e['remind_days']}D", "END:VALARM",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    folded = [part for line in lines for part in _fold(line)]
    return "\r\n".join(folded) + "\r\n"


def calendar_for(subs: list[Subscription], today: date, remind_days: int = 3) -> tuple[str, list[dict]]:
    events = build_events(subs, today, remind_days)
    return to_ics(events), events
