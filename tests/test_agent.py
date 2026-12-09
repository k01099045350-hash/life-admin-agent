"""실제 API 없이 가짜 클라이언트로 에이전트 루프(도구 호출 → 결과 → 최종 답)를 검증한다."""
from types import SimpleNamespace as NS

from subagent.agent import SubscriptionAgent
from subagent.seed import seed_if_empty
from subagent.store import Store


class FakeMessages:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.script.pop(0)


def fake_client(script):
    m = FakeMessages(script)
    return NS(messages=m, beta=NS(messages=m)), m


def test_tool_loop_and_trace():
    store = Store()
    seed_if_empty(store)
    script = [
        NS(stop_reason="tool_use", content=[NS(type="tool_use", id="t1", name="spending_summary", input={})]),
        NS(stop_reason="end_turn", content=[NS(type="text", text="월 구독료는 73,800원이에요.")]),
    ]
    client, m = fake_client(script)
    agent = SubscriptionAgent(store, client=client, model="claude-haiku-5-5")
    res = agent.send("내 월 구독료 얼마야?")
    assert res.reply.startswith("월 구독료")
    assert [s.title for s in res.trace] == ["요청 해석", "지출 계산"]
    tool_result = m.calls[1]["messages"][-2]["content"][0]
    assert tool_result["type"] == "tool_result" and "monthly_total_krw" in tool_result["content"]


def test_opus_uses_server_side_fallback():
    client, m = fake_client([NS(stop_reason="end_turn", content=[NS(type="text", text="안녕하세요")])])
    SubscriptionAgent(Store(), client=client, model="claude-opus-5-5").send("안녕")
    assert m.calls[0]["fallbacks"] == "default"


def test_refusal_is_handled():
    client, _ = fake_client([NS(stop_reason="refusal", content=[])])
    res = SubscriptionAgent(Store(), client=client, model="claude-haiku-5-5").send("...")
    assert res.stop_reason == "refusal"


def test_tool_error_returned_to_model():
    script = [
        NS(stop_reason="tool_use", content=[NS(type="tool_use", id="t1", name="no_such_tool", input={})]),
        NS(stop_reason="end_turn", content=[NS(type="text", text="다시 해볼게요")]),
    ]
    client, m = fake_client(script)
    SubscriptionAgent(Store(), client=client, model="claude-haiku-5-5").send("x")
    assert m.calls[1]["messages"][-2]["content"][0]["is_error"] is True


def test_extraction_log_feeds_evaluation():
    from pathlib import Path
    from subagent.evaluation import load_cases, score_case
    case = load_cases(Path(__file__).resolve().parents[1] / "data/eval/cases.jsonl", "all")[1]  # 티빙 문자
    item = dict(service_name="티빙", amount=13900, currency="KRW", billing_cycle="unknown", next_billing_date=None,
                is_free_trial=False, trial_end_date=None, source_type="sms", source_excerpt="13,900원 티빙")
    script = [
        NS(stop_reason="tool_use", content=[NS(type="tool_use", id="t1", name="propose_add_subscriptions", input={"items": [item]})]),
        NS(stop_reason="end_turn", content=[NS(type="text", text="결제 주기를 알려주세요")]),
    ]
    client, _ = fake_client(script)
    agent = SubscriptionAgent(Store(), client=client, model="claude-haiku-5-5")
    agent.send(case["input"])
    assert score_case(case, agent.executor.extraction_log).exact
