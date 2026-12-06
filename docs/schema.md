# 입출력 JSON 규격 (초안 — 12/9까지 Kim·동현 합의)

추출 결과 1건 = 구독 1개. 화면은 이 형태만 믿고 그린다.

```json
{
  "id": "sub_001",
  "service_name": "Netflix",
  "category": "OTT",
  "amount": 13500,
  "currency": "KRW",
  "amount_krw": 13500,
  "billing_cycle": "monthly",
  "next_billing_date": "2026-12-20",
  "is_free_trial": false,
  "trial_end_date": null,
  "payment_method": "카드",
  "source_type": "sms",
  "source_excerpt": "[Web발신] 넷플릭스 13,500원 승인",
  "missing_fields": [],
  "needs_confirmation": false,
  "confirmation_question": null
}
```

| 필드 | 값 | 누가 채우나 |
|---|---|---|
| category | OTT / 음악 / AI도구 / 클라우드 / 소프트웨어 / 기타 | LLM + 서비스명 사전 |
| billing_cycle | monthly / yearly / weekly / unknown | LLM, 모르면 unknown + 확인 질문 |
| amount_krw | 원화 환산 금액 | **코드** (고정 환율표) |
| source_excerpt | 판단 근거가 된 원문 일부 | LLM (근거 없는 값 방지) |
| needs_confirmation | 필수 필드가 비거나 모호하면 true | **코드**가 검증해서 결정 |

분석 결과(대시보드용)는 별도로: 월 합계, 연 합계, 중복 후보 그룹, D-7 이내 갱신·무료체험 목록.
