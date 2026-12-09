"""구독 데이터 구조. docs/schema.md와 같은 필드를 쓴다."""
from dataclasses import dataclass, field, asdict
from typing import Literal

Cycle = Literal["monthly", "yearly", "weekly", "unknown"]
Usage = Literal["high", "mid", "low"]
Status = Literal["active", "planned_cancel", "cancelled"]

REQUIRED_FIELDS = ("service_name", "amount", "currency", "billing_cycle", "next_billing_date")


@dataclass
class Subscription:
    service_name: str
    amount: float
    currency: str = "KRW"
    billing_cycle: Cycle = "unknown"
    next_billing_date: str | None = None  # YYYY-MM-DD
    category: str = "기타"
    amount_krw: int = 0
    is_free_trial: bool = False
    trial_end_date: str | None = None
    payment_method: str | None = None
    source_type: Literal["manual", "sms", "email"] = "manual"  # 직접 입력 / 결제 문자 / 결제 안내 메일(붙여넣기)
    source_excerpt: str | None = None
    usage_level: Usage | None = None
    status: Status = "active"
    id: str | None = None
    missing_fields: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)
