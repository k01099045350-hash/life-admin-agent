# 시연·테스트용 입력 예시 (전부 가상 데이터)

> 정답 라벨은 `data/eval/cases.jsonl`에 한 줄에 한 건씩 넣는다 (현재 6건 → 30건 목표, 개발용 dev 20 / 평가용 test 10).
> 형식: `{"id", "split": "dev|test", "source_type": "manual|sms|email", "input": 원문, "expected": [정답 구독...]}`. 원문에 없는 값은 null 또는 "unknown".

## 대화 입력 (source_type: manual)
- 넷플릭스 월 17,000원, 유튜브 프리미엄 월 14,900원, 어도비 연간 264,000원 이용 중이야
- 멜론도 쓰는데 얼마였더라… 매달 나가는 것 같아   ← 금액 누락: 되묻기 확인용

## 결제 문자 (source_type: sms)
```
[Web발신]
KB국민카드 1*2*승인
홍*동
13,900원 일시불
12/03 09:12 티빙
누적 1,234,500원
```
```
[Web발신] 신한카드(1234)승인 홍*동 USD 20.00 OPENAI *CHATGPT SUBSCR 12/16 02:31
```

## 결제 안내 메일 붙여넣기 (source_type: email)

메일 계정 연결 없이 본문을 복사해 붙여넣는 방식 (P0). 메일 계정 연결은 P1.

### 메일 1: 무료체험 종료 예고 (정답: Adobe Creative Cloud, 26,000원/월, 무료체험, 체험 종료 2026-12-09)
```
제목: Adobe Creative Cloud 무료 체험이 곧 종료됩니다
무료 체험이 2026년 12월 9일에 종료됩니다. 이후 매월 26,000원(VAT 포함)이 청구됩니다.
```

### 메일 2: 해외 연간 결제 영수증 (정답: Notion Plus, USD 96, 연간, 다음 결제일 2027-12-02)
```
From: Notion <team@makenotion.com>
Subject: Your receipt from Notion Labs, Inc.

Receipt #1234-5678
Notion Plus plan — Annual
Amount paid: $96.00
Date paid: December 2, 2026
Next billing date: December 2, 2027
```

### 메일 3: 국내 정기결제 완료 안내 (정답: Melon, 10,900원, 월, 다음 결제일 2027-01-05)
```
제목: [멜론] 이용권 정기결제가 완료되었습니다
고객님, 멜론 스트리밍클럽 이용권이 정상적으로 결제되었습니다.
- 결제금액: 10,900원
- 결제일: 2026.12.05
- 다음 결제 예정일: 2027.01.05
- 결제수단: 신용카드
```

### 메일 4: 정보가 부족한 메일 (정답: Google One, 금액 누락 → 되묻기)
```
제목: Google One 멤버십이 갱신되었습니다
Google One 2TB 요금제가 자동으로 갱신되었습니다. 결제 내역은 Google Play 주문 내역에서 확인하세요.
```

## 목표 질문
- 이번 달 구독료를 3만 원 이하로 줄이고 싶어
- 티빙이랑 어도비 정리하면 1년에 얼마 아껴?

> 조정안마다 월 절감액(savings_monthly_krw = 현재 월 지출 - 변경 후 월 지출)이 함께 나와야 정답.
