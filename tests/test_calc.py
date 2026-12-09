from datetime import date

from subagent import calc
from subagent.models import Subscription

T = date(2026, 12, 7)


def sub(id, name, krw, cycle="monthly", cat="OTT", nd="2026-12-20", usage=None, trial=False, trial_end=None):
    return Subscription(id=id, service_name=name, amount=krw, amount_krw=krw, billing_cycle=cycle, category=cat,
                        next_billing_date=nd, usage_level=usage, is_free_trial=trial, trial_end_date=trial_end)


def test_monthly_conversion():
    assert calc.monthly_krw(sub("a", "x", 12000)) == 12000
    assert calc.monthly_krw(sub("a", "x", 264000, "yearly")) == 22000
    assert calc.monthly_krw(sub("a", "x", 1000, "weekly")) == 4333
    assert calc.monthly_krw(sub("a", "x", 9000, "unknown")) == 0
    assert calc.monthly_krw(sub("a", "x", 26000, trial=True)) == 0


def test_next_payment_rolls_forward_and_clamps_month_end():
    s = sub("a", "x", 1, nd="2026-10-31")
    assert calc.next_payment(s, T) == date(2026, 12, 31)
    s2 = sub("a", "x", 1, nd="2026-01-31")
    assert calc.next_payment(s2, date(2026, 2, 1)) == date(2026, 2, 28)
    assert calc.next_payment(sub("a", "x", 1, "yearly", nd="2025-03-01"), T) == date(2027, 3, 1)


def test_spending_summary_and_upcoming():
    subs = [sub("1", "넷플릭스", 17000, nd="2026-12-20"), sub("2", "어도비", 264000, "yearly", cat="소프트웨어", nd="2027-05-01")]
    s = calc.spending_summary(subs)
    assert s["monthly_total_krw"] == 39000
    assert s["yearly_total_krw"] == 468000
    up = calc.upcoming(subs, T, 30)
    assert [u["service"] for u in up] == ["넷플릭스"] and up[0]["d_day"] == 13


def test_risks_duplicates_and_trials():
    subs = [sub("1", "Netflix", 17000), sub("2", "TVING", 13900),
            sub("3", "Adobe", 26000, cat="소프트웨어", nd=None, trial=True, trial_end="2026-12-09")]
    r = calc.risks(subs, T)
    assert r["duplicate_candidates"][0]["category"] == "OTT"
    assert r["trials_ending"][0]["d_day"] == 2


def test_simulate():
    subs = [sub("1", "a", 17000), sub("2", "b", 13900)]
    sim = calc.simulate(subs, ["2", "zzz"])
    assert sim["after_monthly_krw"] == 17000
    assert sim["savings_yearly_krw"] == 13900 * 12
    assert sim["unknown_ids"] == ["zzz"]


def test_budget_plans_respects_usage():
    subs = [sub("1", "Netflix", 17000, usage="high"), sub("2", "TVING", 13900, usage="low"),
            sub("3", "YouTube", 14900, usage="mid"), sub("4", "GPT", 28000, cat="AI도구", usage="high")]
    plans = calc.budget_plans(subs, 50000)
    assert plans["current_monthly_krw"] == 73800
    best = plans["options"][0]
    # 23,800원 이상 줄여야 함: 활용도 낮은 티빙+유튜브(28,800원)가 가장 손실이 적다
    assert {c["service"] for c in best["cancel"]} == {"TVING", "YouTube"}
    assert best["after_monthly_krw"] <= 50000
    assert calc.budget_plans(subs, 100000)["already_met"] is True


def test_budget_option_savings_is_current_minus_after():
    subs = [sub("1", "a", 17000, usage="high"), sub("2", "b", 13900, usage="low"), sub("3", "c", 24000, usage="low")]
    plans = calc.budget_plans(subs, 30000)
    for opt in plans["options"]:
        assert opt["savings_monthly_krw"] == plans["current_monthly_krw"] - opt["after_monthly_krw"]
        assert opt["savings_yearly_krw"] == opt["savings_monthly_krw"] * 12
    assert plans["options"][0]["label"] == "안 1"
