from datetime import date

import pytest

from subagent.store import Store
from subagent.seed import seed_if_empty
from subagent.tools import ToolExecutor, TOOLS


def item(**kw):
    base = dict(service_name="넷플릭스", amount=17000, currency="KRW", billing_cycle="monthly",
                next_billing_date="2026-12-20", is_free_trial=False, trial_end_date=None,
                source_type="manual", source_excerpt="넷플릭스 월 17,000원")
    base.update(kw)
    return base


@pytest.fixture
def ex():
    return ToolExecutor(Store(), date(2026, 12, 7))


def test_tool_schemas_are_strict():
    for t in TOOLS:
        schema = t["input_schema"]
        assert t["strict"] is True and schema["additionalProperties"] is False
        assert set(schema["required"]) == set(schema["properties"])


def test_add_is_staged_not_saved_until_approved(ex):
    res = ex.run("propose_add_subscriptions", {"items": [item(), item(service_name="ChatGPT", amount=20, currency="USD")]})
    staged = res["staged_for_approval"]
    assert {i["service_name"] for i in staged["items"]} == {"Netflix", "ChatGPT Plus"}
    assert ex.store.is_empty()
    assert ex.pending[0].after_monthly_krw == 17000 + 28000
    done = ex.approve(staged["pending_id"])
    assert len(done) == 2 and len(ex.store.list()) == 2 and not ex.pending


def test_missing_info_is_not_guessed(ex):
    res = ex.run("propose_add_subscriptions", {"items": [item(service_name="어도비", amount=264000, billing_cycle="unknown", next_billing_date=None)]})
    assert "staged_for_approval" not in res
    assert set(res["needs_confirmation"][0]["missing_fields"]) == {"billing_cycle", "next_billing_date"}
    assert ex.store.is_empty()


def test_change_requires_approval_and_reject(ex):
    seed_if_empty(ex.store)
    tving = next(s for s in ex.store.list() if s.service_name == "TVING")
    res = ex.run("propose_changes", {"changes": [dict(id=tving.id, action="cancel", amount=None, currency=None, billing_cycle=None, next_billing_date=None)], "reason": "활용도 낮음"})
    assert res["staged_for_approval"]["simulation"]["savings_monthly_krw"] == 13900
    assert ex.store.get(tving.id).status == "active"
    ex.reject(res["staged_for_approval"]["pending_id"])
    assert not ex.pending and ex.store.get(tving.id).status == "active"
    res = ex.run("propose_changes", {"changes": [dict(id=tving.id, action="cancel", amount=None, currency=None, billing_cycle=None, next_billing_date=None)], "reason": "x"})
    ex.approve(res["staged_for_approval"]["pending_id"])
    assert ex.store.get(tving.id).status == "cancelled"
    assert any(h["action"] == "update" for h in ex.store.history())


def test_usage_then_budget_plan(ex):
    seed_if_empty(ex.store)
    ids = {s.service_name: s.id for s in ex.store.list()}
    ex.run("set_usage_levels", {"levels": [{"id": ids["TVING"], "usage_level": "low"}, {"id": ids["Netflix"], "usage_level": "high"}, {"id": ids["ChatGPT Plus"], "usage_level": "high"}]})
    plans = ex.run("suggest_budget_plans", {"goal_monthly_krw": 50000})
    assert plans["options"] and plans["options"][0]["after_monthly_krw"] <= 50000
    assert "TVING" in [c["service"] for c in plans["options"][0]["cancel"]]


def test_source_type_enum_and_pending_savings(ex):
    schema = next(t for t in TOOLS if t["name"] == "propose_add_subscriptions")["input_schema"]
    assert schema["properties"]["items"]["items"]["properties"]["source_type"]["enum"] == ["manual", "sms", "email"]
    seed_if_empty(ex.store)
    tving = next(s for s in ex.store.list() if s.service_name == "TVING")
    ex.run("propose_changes", {"changes": [dict(id=tving.id, action="cancel", amount=None, currency=None, billing_cycle=None, next_billing_date=None)], "reason": "x"})
    assert ex.pending[-1].savings_monthly_krw == 13900
    ex.run("propose_add_subscriptions", {"items": [item(service_name="멜론", amount=10900, source_type="email")]})
    assert ex.pending[-1].savings_monthly_krw == -10900
