"""구독 관리 에이전트 본체: Claude API 수동 루프 + 도구 실행 + 처리 과정(Trace) 기록.

멀티에이전트 없이 하나의 에이전트가 도구를 골라 쓰고, 데이터 변경은 승인 대기로만 만든다."""
import base64
import json
from dataclasses import dataclass, field

import anthropic

from . import config
from .store import Store
from .tools import TOOLS, ToolExecutor, to_json

SYSTEM_PROMPT = """너는 한국 사용자의 구독 서비스(OTT, 음악, AI 도구, 클라우드, 소프트웨어, 쇼핑 멤버십)를 관리해 주는 에이전트다.
오늘 날짜는 {today}이고, 금액은 원화로 말한다.

원칙:
- 금액 합계, 월·연 환산, 절약액, 날짜 계산은 직접 하지 말고 반드시 도구 결과의 숫자를 그대로 쓴다.
- 대화 입력(manual), 결제 문자(sms), 붙여넣은 결제 안내 메일(email)에서 구독을 찾으면 propose_add_subscriptions 로 올린다. 원문에 없는 금액·주기·날짜는 지어내지 말고 null/unknown 으로 둔다.
- 도구가 needs_confirmation 을 돌려주면 빠진 정보만 짧게 물어본다. 한 번에 최대 3개까지.
- 데이터를 바꾸는 일(등록, 해지 처리, 수정)은 propose_* 도구로 승인 대기만 만들고, "화면에서 승인해 주세요"라고 안내한다. 승인됐다고 말하지 않는다.
- 해지·정리 추천 전에는 그 서비스를 얼마나 쓰는지(체감 활용도) 모르면 먼저 물어보고, 답을 set_usage_levels 로 기록한 뒤 suggest_budget_plans 를 쓴다. 같은 카테고리라고 무조건 해지를 권하지 않는다.
- 실제 서비스 해지를 대신 실행할 수 없다. 이 앱의 관리 목록만 바뀐다는 점을 필요할 때 밝힌다.
- 조정안을 보여줄 때는 안마다 월 절감액(savings_monthly_krw)을 함께 말한다.
- 답변은 짧고 친근한 한국어로, 핵심 숫자 위주로.
"""


@dataclass
class TraceStep:
    kind: str  # "tool" | "text" | "notice"
    title: str
    detail: str = ""


@dataclass
class TurnResult:
    reply: str
    trace: list[TraceStep] = field(default_factory=list)
    stop_reason: str | None = None


class SubscriptionAgent:
    def __init__(self, store: Store, client: anthropic.Anthropic | None = None, model: str | None = None):
        self.store = store
        self.client = client or anthropic.Anthropic()
        self.model = model or config.MODEL
        self.executor = ToolExecutor(store, config.today())
        self.messages: list[dict] = []

    @property
    def pending(self):
        return self.executor.pending

    def _create(self):
        today = config.today().isoformat()
        kwargs = dict(
            model=self.model,
            max_tokens=16000,
            system=[{"type": "text", "text": SYSTEM_PROMPT.format(today=today), "cache_control": {"type": "ephemeral"}}],
            tools=TOOLS,
            messages=self.messages,
            output_config={"effort": config.EFFORT},
        )
        # Opus 5.5 / Sonnet 5.5 는 안전 분류기가 요청을 거절할 수 있어 서버측 대체 모델을 켜 둔다.
        if self.model in ("claude-opus-5-5", "claude-sonnet-5-5"):
            return self.client.beta.messages.create(
                **kwargs, betas=["server-side-fallback-2026-07-01"], fallbacks="default"
            )
        return self.client.messages.create(**kwargs)

    def send(self, text: str, images: list[tuple[bytes, str]] | None = None) -> TurnResult:
        """사용자 메시지 하나를 처리한다. images: [(바이트, "image/png"), ...] (영수증 사진)"""
        content: list[dict] = []
        for data, media_type in images or []:
            content.append({"type": "image", "source": {"type": "base64", "media_type": media_type,
                                                         "data": base64.b64encode(data).decode()}})
        content.append({"type": "text", "text": text})
        self.messages.append({"role": "user", "content": content})

        trace: list[TraceStep] = [TraceStep("notice", "요청 해석", text[:200])]
        response = None
        for _ in range(config.MAX_TOOL_ROUNDS):
            response = self._create()
            self.messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "refusal":
                trace.append(TraceStep("notice", "요청 거절됨"))
                return TurnResult("이 요청은 처리할 수 없어요. 구독 관리와 관련된 내용으로 다시 말씀해 주세요.", trace, "refusal")
            if response.stop_reason == "pause_turn":
                continue

            tool_uses = [b for b in response.content if b.type == "tool_use"]
            if response.stop_reason != "tool_use" or not tool_uses:
                break

            results = []
            for tu in tool_uses:
                try:
                    out = self.executor.run(tu.name, tu.input)
                    results.append({"type": "tool_result", "tool_use_id": tu.id, "content": to_json(out)})
                    trace.append(TraceStep("tool", _TOOL_LABEL.get(tu.name, tu.name),
                                           f"입력: {json.dumps(tu.input, ensure_ascii=False)[:300]}\n결과: {to_json(out)[:600]}"))
                except Exception as e:  # 도구 오류는 모델에게 알려 스스로 고치게 한다
                    results.append({"type": "tool_result", "tool_use_id": tu.id, "content": f"오류: {e}", "is_error": True})
                    trace.append(TraceStep("tool", f"{tu.name} 오류", str(e)))
            self.messages.append({"role": "user", "content": results})
        else:
            trace.append(TraceStep("notice", "도구 호출 한도 도달"))

        reply = "\n".join(b.text for b in response.content if b.type == "text").strip() if response else ""
        if response is not None and response.stop_reason == "max_tokens":
            reply += "\n\n(답변이 길어 잘렸어요. 다시 물어봐 주세요.)"
        return TurnResult(reply or "처리했어요.", trace, response.stop_reason if response else None)


_TOOL_LABEL = {
    "list_subscriptions": "구독 목록 조회",
    "spending_summary": "지출 계산",
    "upcoming_payments": "결제 일정 계산",
    "find_risks": "중복·무료체험·누락 점검",
    "propose_add_subscriptions": "구독 추출 → 등록 대기",
    "set_usage_levels": "체감 활용도 기록",
    "simulate_cancellation": "해지 시뮬레이션",
    "suggest_budget_plans": "목표 예산 조합 계산",
    "propose_changes": "변경안 → 승인 대기",
    "prepare_calendar": "캘린더 파일 생성",
}
