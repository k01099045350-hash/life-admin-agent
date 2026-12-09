# 배포 가이드 (Streamlit Community Cloud · 목표 12/13)

## 현재 상태 (12/10)
- 배포 완료: **https://subscription-agent.streamlit.app** (main 브랜치, `src/app.py`, Python 3.12)
- Secrets에는 `SUBAGENT_MODEL`만 들어가 있음. API 키는 Kim 님이 앱 Settings → Secrets에 `ANTHROPIC_API_KEY = "..."` 한 줄을 추가하면 재시작 후 대화가 열림.
- main에 push하면 자동으로 다시 배포됨.

## 준비물
- GitHub 저장소: 이 저장소 (공개)
- Claude API 키 (Kim 님 발급). **저장소에 절대 넣지 않고 Streamlit 설정의 Secrets에만 넣는다.**

## 배포 순서 (Kim 님이 1회)
1. https://share.streamlit.io 에 GitHub 계정으로 로그인
2. **Create app** → GitHub 저장소에서 배포 선택
3. 입력값
   - Repository: `k01099045350-hash/life-admin-agent`
   - Branch: `main`
   - Main file path: `src/app.py`
   - App URL: 원하는 주소 (예: `subscription-agent`)
4. **Advanced settings**
   - Python version: `3.12`
   - Secrets 칸에 아래처럼 입력 (따옴표 포함)
     ```toml
     ANTHROPIC_API_KEY = "여기에-키"
     SUBAGENT_MODEL = "claude-opus-5-5"
     ```
5. **Deploy** → 1~3분 뒤 주소가 열리면 완료. 주소를 노션·README에 기록

## 배포 후 점검 (Claude가 대신 확인 가능)
- 첫 화면에 시연용 구독 5개, 월 구독료, 무료체험 D-day, 중복 경고가 보이는지
- 추천 질문 "내 월 구독료 얼마야?"에 숫자로 답하는지
- `data/sample_inputs.md`의 메일 1~4를 붙여넣었을 때 추출·되묻기가 되는지
- 승인 카드의 월 절감액이 맞는지

## 알아 둘 점
- 앱이 재시작되면 SQLite가 초기화되고 시연용 데이터가 자동으로 다시 들어간다 (의도된 동작).
- 무료 플랜 앱은 한동안 접속이 없으면 잠든다. 심사 기간 전 한 번 열어 깨워 두기.
- 비용이 걱정되면 Secrets의 `SUBAGENT_MODEL`을 `claude-haiku-5-5`로 바꾸면 재배포 없이 재시작만으로 적용된다.
- Console에서 API 키에 월 사용 한도를 걸어 두기 (예: 10달러).
