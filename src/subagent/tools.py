"""에이전트가 고를 수 있는 도구와 실행기.
데이터를 바꾸는 도구(propose_*)는 바로 쓰지 않고 '승인 대기' 행동을 만든다.
사용자가 화면에서 승인해야 Store.apply_* 가 실행된다."""
import json
import uuid
from dataclasses import dataclass, field
from datetime import date

from . import calc, ics
from .catalog import normalize_service, to_krw, FX_BASE_DATE
from .models import Subscription, REQUIRED_FIELDS
from .store import Store

_NULLABLE_STR = {"type": ["string", "null"]}
_CYCLE = {"type": "string", "enum": ["monthly", "yearly", "weekly", "unknown"]}


def _tool(name: str, description: str, properties: dict) -> dict:
    return {
        "name": name,
        "description": description,
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": properties,
            "required": list(properties),
            "additionalProperties": False,
        },
    }


TOOLS = [
    _tool("list_subscriptions", "저장된 구독 목록 전체를 조회한다.", {}),
    _tool("spending_summary", "월·연 환산 지출, 서비스별·카테고리별 지출을 계산한다. 금액 질문에는 반드시 이 도구 결과를 쓴다.", {}),
    _tool("upcoming_payments", "앞으로 N일 안에 있는 결제일과 무료체험 종료일을 계산한다.",
          {"days": {"type": "integer", "description": "며칠 앞까지 볼지 (예: 30)"}}),
    _tool("find_risks", "중복 구독 후보(같은 카테고리 2개 이상), 곧 끝나는 무료체험, 빠진 정보를 찾는다.", {}),
    _tool(
        "propose_add_subscriptions",
        "사용자 입력(대화, 결제 문자, 메일)에서 추출한 구독을 등록 대기 목록에 올린다. "
        "원문에 없는 값은 절대 지어내지 말고 null 또는 unknown 으로 둔다. 바로 저장되지 않고 사용자 승인 후 저장된다.",
        {
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "service_name": {"type": "string"},
                        "amount": {"type": ["number", "null"], "description": "결제 금액 (통화 단위 그대로)"},
                        "currency": {"type": "string", "enum": ["KRW", "USD", "JPY", "EUR"]},
                        "billing_cycle": _CYCLE,
                        "next_billing_date": {**_NULLABLE_STR, "description": "YYYY-MM-DD. 원문에 날짜가 있을 때만"},
                        "is_free_trial": {"type": "boolean"},
                        "trial_end_date": {**_NULLABLE_STR, "description": "YYYY-MM-DD"},
                        "source_type": {"type": "string", "enum": ["manual", "sms", "email"],
                                        "description": "manual=대화로 직접 입력, sms=결제 문자, email=결제 안내 메일 붙여넣기"},
                        "source_excerpt": {"type": "string", "description": "판단 근거가 된 원문 일부"},
                    },
                    "required": ["service_name", "amount", "currency", "billing_cycle", "next_billing_date",
                                 "is_free_trial", "trial_end_date", "source_type", "source_excerpt"],
                    "additionalProperties": False,
                },
            }
        },
    ),
    _tool(
        "set_usage_levels",
        "사용자가 말한 서비스별 체감 활용도(high/mid/low)를 기록한다. 사용자가 직접 답한 것만 기록한다.",
        {
            "levels": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"id": {"type": "string"}, "usage_level": {"type": "string", "enum": ["high", "mid", "low"]}},
                    "required": ["id", "usage_level"],
                    "additionalProperties": False,
                },
            }
        },
    ),
    _tool("simulate_cancellation", "특정 구독들을 해지했을 때 월·연 지출 변화를 계산한다. 데이터는 바뀌지 않는다.",
          {"ids": {"type": "array", "items": {"type": "string"}}}),
    _tool("suggest_budget_plans",
          "목표 월 구독료 이하가 되는 해지 조합을 체감 활용도를 고려해 최대 3개 계산한다. 데이터는 바뀌지 않는다.",
          {"goal_monthly_krw": {"type": "integer"}}),
    _tool("prepare_calendar",
          "다가오는 결제일·무료체험 종료일을 알림 포함 캘린더(.ics) 파일로 준비한다. 사용자는 화면의 '캘린더 내려받기' 버튼으로 받는다.",
          {"remind_days": {"type": "integer", "description": "결제 며칠 전에 알릴지 (기본 3)"}}),
    _tool(
        "propose_changes",
        "구독 해지 처리나 정보 수정을 승인 대기 목록에 올린다. 사용자가 화면에서 승인해야 반영된다. "
        "실제 서비스 해지가 아니라 이 앱의 관리 목록만 바뀐다.",
        {
            "changes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "action": {"type": "string", "enum": ["cancel", "update"]},
                        "amount": {"type": ["number", "null"]},
                        "currency": {"type": ["string", "null"], "enum": ["KRW", "USD", "JPY", "EUR", None]},
                        "billing_cycle": {"type": ["string", "null"], "enum": ["monthly", "yearly", "weekly", None]},
                        "next_billing_date": _NULLABLE_STR,
                    },
                    "required": ["id", "action", "amount", "currency", "billing_cycle", "next_billing_date"],
                    "additionalProperties": False,
                },
            },
            "reason": {"type": "string", "description": "사용자에게 보여줄 변경 이유 한 줄"},
        },
    ),
]


@dataclass
class PendingAction:
    """승인 대기 중인 데이터 변경. 금액은 모두 코드가 계산한 값."""
    kind: str  # "add" | "change"
    summary: str
    payload: list[dict]
    before_monthly_krw: int = 0
    after_monthly_krw: int = 0
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    @property
    def savings_monthly_krw(self) -> int:
        """변경 전 - 변경 후 (등록처럼 지출이 늘면 음수)."""
        return self.before_monthly_krw - self.after_monthly_krw


class ToolExecutor:
    def __init__(self, store: Store, today: date):
        self.store = store
        self.today = today
        self.pending: list[PendingAction] = []
        self.calendar_ics: str | None = None  # prepare_calendar 결과
        self.extraction_log: list[dict] = []  # 정량 평가용: 추출된 항목(정규화 후) 기록

    def run(self, name: str, args: dict) -> dict:
        handler = getattr(self, f"_t_{name}", None)
        if handler is None:
            raise ValueError(f"알 수 없는 도구: {name}")
        return handler(**args)

    # ---- 조회·계산 ----
    def _t_list_subscriptions(self) -> dict:
        return {"today": self.today.isoformat(), "subscriptions": [s.to_dict() for s in self.store.list()]}

    def _t_spending_summary(self) -> dict:
        return calc.spending_summary(self.store.list())

    def _t_upcoming_payments(self, days: int) -> dict:
        return {"today": self.today.isoformat(), "items": calc.upcoming(self.store.list(), self.today, days)}

    def _t_find_risks(self) -> dict:
        return calc.risks(self.store.list(), self.today)

    def _t_simulate_cancellation(self, ids: list[str]) -> dict:
        return calc.simulate(self.store.list(), ids)

    def _t_suggest_budget_plans(self, goal_monthly_krw: int) -> dict:
        return calc.budget_plans(self.store.list(), goal_monthly_krw)

    def _t_prepare_calendar(self, remind_days: int) -> dict:
        remind_days = min(max(remind_days, 0), 30)
        text, events = ics.calendar_for(self.store.list(), self.today, remind_days)
        self.calendar_ics = text
        return {"events": [{"date": e["date"].isoformat(), "summary": e["summary"], "repeat": e["rrule"] or "한 번"} for e in events],
                "instruction": "화면에 '캘린더 내려받기' 버튼이 생겼다고 안내하라. 휴대폰·구글 캘린더에서 파일을 열면 추가된다."}

    def _t_set_usage_levels(self, levels: list[dict]) -> dict:
        done = []
        for lv in levels:
            if self.store.get(lv["id"]):
                self.store.apply_update(lv["id"], {"usage_level": lv["usage_level"]})
                done.append(lv)
        return {"recorded": done}

    # ---- 승인 대기 ----
    def _t_propose_add_subscriptions(self, items: list[dict]) -> dict:
        ready, need_confirm = [], []
        existing = {s.service_name for s in self.store.list()}
        for it in items:
            name, category = normalize_service(it["service_name"])
            sub = Subscription(
                service_name=name,
                category=category or "기타",
                amount=it["amount"] if it["amount"] is not None else 0,
                currency=it["currency"],
                billing_cycle=it["billing_cycle"],
                next_billing_date=_valid_date(it["next_billing_date"]),
                is_free_trial=it["is_free_trial"],
                trial_end_date=_valid_date(it["trial_end_date"]),
                source_type=it["source_type"],
                source_excerpt=it["source_excerpt"],
            )
            missing = []
            if it["amount"] is None:
                missing.append("amount")
            if sub.billing_cycle == "unknown":
                missing.append("billing_cycle")
            if not sub.next_billing_date and not sub.is_free_trial:
                missing.append("next_billing_date")
            if sub.is_free_trial and not sub.trial_end_date:
                missing.append("trial_end_date")
            if it["amount"] is not None:
                sub.amount_krw = to_krw(sub.amount, sub.currency)
            sub.missing_fields = missing
            entry = sub.to_dict()
            self.extraction_log.append({**entry, "amount": it["amount"]})
            if name in existing:
                entry["warning"] = "이미 등록된 서비스와 이름이 같음 (중복 등록 가능성)"
            (need_confirm if missing else ready).append(entry)

        result = {"fx_base_date": FX_BASE_DATE, "needs_confirmation": need_confirm}
        if ready:
            before = calc.spending_summary(self.store.list())["monthly_total_krw"]
            after = before + sum(calc.monthly_krw(Subscription(**{k: v for k, v in e.items() if k in Subscription.__dataclass_fields__})) for e in ready)
            action = PendingAction(
                kind="add",
                summary=", ".join(f"{e['service_name']} {e['amount_krw']:,}원/{_cycle_ko(e['billing_cycle'])}" for e in ready),
                payload=ready, before_monthly_krw=before, after_monthly_krw=after,
            )
            self.pending.append(action)
            result["staged_for_approval"] = {"pending_id": action.id, "items": ready}
        result["instruction"] = (
            "needs_confirmation 항목은 저장하지 않았다. 빠진 값(missing_fields)을 사용자에게 짧게 물어보고, "
            "답을 받으면 다시 propose_add_subscriptions 를 호출하라. 승인 대기 항목은 사용자에게 화면에서 승인하라고 안내하라."
        )
        return result

    def _t_propose_changes(self, changes: list[dict], reason: str) -> dict:
        subs = self.store.list()
        valid, errors = [], []
        for ch in changes:
            cur = self.store.get(ch["id"])
            if cur is None:
                errors.append(f"{ch['id']} 없음")
                continue
            entry = {"id": ch["id"], "service": cur.service_name, "action": ch["action"]}
            if ch["action"] == "update":
                upd = {k: ch[k] for k in ("amount", "currency", "billing_cycle", "next_billing_date") if ch[k] is not None}
                if "next_billing_date" in upd and not _valid_date(upd["next_billing_date"]):
                    errors.append(f"{ch['id']} 날짜 형식 오류")
                    continue
                if "amount" in upd or "currency" in upd:
                    upd["amount_krw"] = to_krw(upd.get("amount", cur.amount), upd.get("currency", cur.currency))
                entry["updates"] = upd
            valid.append(entry)
        if not valid:
            return {"error": "반영할 변경이 없음", "details": errors}
        cancel_ids = [v["id"] for v in valid if v["action"] == "cancel"]
        sim = calc.simulate(subs, cancel_ids)
        action = PendingAction(
            kind="change",
            summary=reason,
            payload=valid,
            before_monthly_krw=sim["before_monthly_krw"],
            after_monthly_krw=sim["after_monthly_krw"],
        )
        self.pending.append(action)
        return {"staged_for_approval": {"pending_id": action.id, "changes": valid, "simulation": sim},
                "errors": errors,
                "instruction": "사용자에게 변경 전후 금액을 보여주고 화면의 승인 버튼으로 확정하라고 안내하라."}

    # ---- 승인 처리 (화면에서 호출) ----
    def approve(self, pending_id: str) -> list[str]:
        action = self._pop(pending_id)
        done = []
        if action.kind == "add":
            for e in action.payload:
                fields = {k: v for k, v in e.items() if k in Subscription.__dataclass_fields__}
                fields.pop("id", None)
                fields["missing_fields"] = []
                sub = self.store.apply_add(Subscription(**fields))
                done.append(f"{sub.service_name} 등록")
        else:
            for e in action.payload:
                if e["action"] == "cancel":
                    self.store.apply_cancel(e["id"])
                    done.append(f"{e['service']} 해지 처리")
                else:
                    self.store.apply_update(e["id"], e["updates"])
                    done.append(f"{e['service']} 정보 수정")
        return done

    def reject(self, pending_id: str) -> None:
        self._pop(pending_id)

    def _pop(self, pending_id: str) -> PendingAction:
        for i, a in enumerate(self.pending):
            if a.id == pending_id:
                return self.pending.pop(i)
        raise KeyError(pending_id)


def _valid_date(s: str | None) -> str | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s).isoformat()
    except ValueError:
        return None


def _cycle_ko(c: str) -> str:
    return {"monthly": "월", "yearly": "년", "weekly": "주"}.get(c, "?")


def to_json(result: dict) -> str:
    return json.dumps(result, ensure_ascii=False, default=str)
