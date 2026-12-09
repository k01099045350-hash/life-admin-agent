"""결정론적 계산. 금액·날짜는 전부 여기서 계산하고 LLM에 맡기지 않는다."""
import calendar
from collections import defaultdict
from datetime import date, timedelta
from itertools import combinations

from .models import Subscription

# 해지했을 때 잃는 가치. 많이 쓰는 서비스를 지키도록 차이를 크게 둔다. 모르면 중간값.
USAGE_VALUE = {"high": 10, "mid": 4, "low": 1, None: 4}


def monthly_krw(sub: Subscription) -> int:
    """월 환산 금액 (원). 주기를 모르면 계산하지 않는다(0)."""
    if sub.is_free_trial:
        return 0
    if sub.billing_cycle == "monthly":
        return sub.amount_krw
    if sub.billing_cycle == "yearly":
        return round(sub.amount_krw / 12)
    if sub.billing_cycle == "weekly":
        return round(sub.amount_krw * 52 / 12)
    return 0


def add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def next_payment(sub: Subscription, today: date) -> date | None:
    """저장된 결제일을 주기에 맞게 오늘 이후로 굴려서 다음 결제일을 구한다."""
    if sub.is_free_trial and sub.trial_end_date:
        return date.fromisoformat(sub.trial_end_date)
    if not sub.next_billing_date or sub.billing_cycle == "unknown":
        return None
    anchor = date.fromisoformat(sub.next_billing_date)
    if sub.billing_cycle == "weekly":
        if anchor >= today:
            return anchor
        weeks = -(-(today - anchor).days // 7)
        return anchor + timedelta(weeks=weeks)
    step = {"monthly": 1, "yearly": 12}[sub.billing_cycle]
    k = 0
    d = anchor
    while d < today and k < 600:  # 원래 결제일(anchor) 기준으로 굴려 월말 날짜가 밀리지 않게
        k += 1
        d = add_months(anchor, step * k)
    return d


def spending_summary(subs: list[Subscription]) -> dict:
    active = [s for s in subs if s.status == "active"]
    by_service = sorted(
        ({"id": s.id, "service": s.service_name, "category": s.category, "monthly_krw": monthly_krw(s)} for s in active),
        key=lambda x: -x["monthly_krw"],
    )
    by_category = defaultdict(int)
    for row in by_service:
        by_category[row["category"]] += row["monthly_krw"]
    total = sum(r["monthly_krw"] for r in by_service)
    return {
        "monthly_total_krw": total,
        "yearly_total_krw": total * 12,
        "by_service": by_service,
        "by_category": dict(sorted(by_category.items(), key=lambda kv: -kv[1])),
        "uncounted": [s.service_name for s in active if s.billing_cycle == "unknown" and not s.is_free_trial],
    }


def upcoming(subs: list[Subscription], today: date, days: int = 30) -> list[dict]:
    out = []
    for s in subs:
        if s.status != "active":
            continue
        d = next_payment(s, today)
        if d is None:
            continue
        dday = (d - today).days
        if 0 <= dday <= days:
            out.append({
                "id": s.id, "service": s.service_name, "date": d.isoformat(), "d_day": dday,
                "amount_krw": s.amount_krw, "kind": "무료체험 종료" if s.is_free_trial else "결제",
            })
    return sorted(out, key=lambda x: x["d_day"])


def risks(subs: list[Subscription], today: date, trial_warn_days: int = 7) -> dict:
    active = [s for s in subs if s.status == "active"]
    groups = defaultdict(list)
    for s in active:
        if s.category not in ("기타",):
            groups[s.category].append(s)
    duplicates = [
        {"category": cat, "services": [{"id": s.id, "service": s.service_name, "monthly_krw": monthly_krw(s)} for s in items]}
        for cat, items in groups.items() if len(items) >= 2
    ]
    trials = []
    for s in active:
        if s.is_free_trial and s.trial_end_date:
            dday = (date.fromisoformat(s.trial_end_date) - today).days
            if dday <= trial_warn_days:
                trials.append({"id": s.id, "service": s.service_name, "trial_end_date": s.trial_end_date,
                               "d_day": dday, "price_after_krw": s.amount_krw})
    missing = [{"id": s.id, "service": s.service_name, "missing": f}
               for s in active for f in _missing(s)]
    return {"duplicate_candidates": duplicates, "trials_ending": trials, "missing_info": missing}


def _missing(s: Subscription) -> list[str]:
    m = []
    if s.billing_cycle == "unknown":
        m.append("billing_cycle")
    if not s.next_billing_date and not s.is_free_trial:
        m.append("next_billing_date")
    return m


def simulate(subs: list[Subscription], cancel_ids: list[str]) -> dict:
    active = [s for s in subs if s.status == "active"]
    known = {s.id for s in active}
    unknown = [i for i in cancel_ids if i not in known]
    before = sum(monthly_krw(s) for s in active)
    removed = [s for s in active if s.id in cancel_ids]
    after = before - sum(monthly_krw(s) for s in removed)
    return {
        "before_monthly_krw": before,
        "after_monthly_krw": after,
        "savings_monthly_krw": before - after,
        "savings_yearly_krw": (before - after) * 12,
        "cancelled": [s.service_name for s in removed],
        "unknown_ids": unknown,
    }


def budget_plans(subs: list[Subscription], goal_monthly_krw: int, max_options: int = 3) -> dict:
    """목표 월 지출 이하가 되도록 해지 조합을 찾는다.
    잃는 '체감 활용도'가 가장 적은 조합 우선, 같으면 해지 개수가 적고 절약액이 목표에 가까운 순."""
    active = [s for s in subs if s.status == "active" and monthly_krw(s) > 0]
    current = sum(monthly_krw(s) for s in active)
    need = current - goal_monthly_krw
    if need <= 0:
        return {"current_monthly_krw": current, "goal_monthly_krw": goal_monthly_krw, "already_met": True, "options": []}
    if len(active) > 16:
        active = sorted(active, key=lambda s: -monthly_krw(s))[:16]
    candidates = []
    for r in range(1, len(active) + 1):
        for combo in combinations(active, r):
            saving = sum(monthly_krw(s) for s in combo)
            if saving >= need:
                lost = sum(USAGE_VALUE[s.usage_level] for s in combo)
                candidates.append((lost, r, saving - need, combo))
    candidates.sort(key=lambda c: (c[0], c[1], c[2]))
    options = []
    for n, (lost, r, over, combo) in enumerate(candidates[:max_options], 1):
        after = current - sum(monthly_krw(s) for s in combo)
        options.append({
            "label": f"안 {n}",
            "cancel": [{"id": s.id, "service": s.service_name, "monthly_krw": monthly_krw(s),
                        "usage_level": s.usage_level or "unknown"} for s in combo],
            "after_monthly_krw": after,
            "savings_monthly_krw": current - after,  # 현재 월 지출 - 변경 후 월 지출 (코드 계산)
            "savings_yearly_krw": (current - after) * 12,
            "lost_usage_score": lost,
        })
    unknown_usage = [s.service_name for s in active if s.usage_level is None]
    return {
        "current_monthly_krw": current,
        "goal_monthly_krw": goal_monthly_krw,
        "already_met": False,
        "options": options,
        "usage_unknown_for": unknown_usage,
        "feasible": bool(options),
    }
