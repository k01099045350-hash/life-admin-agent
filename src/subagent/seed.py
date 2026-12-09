"""시연·심사용 기본 데이터. 배포 환경에서 DB가 비어 있으면 자동으로 넣는다 (모두 가상 데이터)."""
from datetime import timedelta

from .catalog import normalize_service, to_krw
from .config import today
from .models import Subscription
from .store import Store


def demo_subscriptions() -> list[Subscription]:
    t = today()
    rows = [
        # (이름, 금액, 통화, 주기, 다음 결제일까지 일수, 무료체험, 체험 종료까지 일수)
        ("넷플릭스", 17000, "KRW", "monthly", 13, False, None),
        ("티빙", 13900, "KRW", "monthly", 4, False, None),
        ("유튜브 프리미엄", 14900, "KRW", "monthly", 20, False, None),
        ("ChatGPT Plus", 20, "USD", "monthly", 9, False, None),
        ("어도비", 26000, "KRW", "monthly", None, True, 2),  # 체험 후 월 요금
    ]
    subs = []
    for name, amount, cur, cycle, nd, trial, td in rows:
        canonical, cat = normalize_service(name)
        s = Subscription(
            service_name=canonical, category=cat or "기타", amount=amount, currency=cur, billing_cycle=cycle,
            next_billing_date=(t + timedelta(days=nd)).isoformat() if nd is not None else None,
            is_free_trial=trial, trial_end_date=(t + timedelta(days=td)).isoformat() if td is not None else None,
            source_type="manual", source_excerpt="시연용 기본 데이터",
        )
        s.amount_krw = to_krw(amount, cur)
        subs.append(s)
    return subs


def seed_if_empty(store: Store) -> bool:
    if not store.is_empty():
        return False
    for s in demo_subscriptions():
        store.apply_add(s)
    return True
