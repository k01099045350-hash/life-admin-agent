# 구독 관리 에이전트 (구 life-admin-agent)

OTT·음악·AI 도구·클라우드 등 흩어진 구독을 **자연어나 결제 문자 붙여넣기만으로** 등록하고,
"이번 달 3만 원 이하로 줄이고 싶어" 같은 목표에 맞춰 **조정안을 시뮬레이션하고 승인받아 반영**하는 AI 에이전트입니다.
무료체험 종료·갱신일·중복 구독도 미리 알려 줍니다.

> 세종사이버대학교 AI응용소프트웨어공학과 「일상을 바꿀 생성형 AI·AI 에이전트 활용 공모전」 출품작 (2인 팀)
> 🔗 **배포 주소: https://subscription-agent.streamlit.app** (API 키 연결 전에는 대시보드만 보이고 대화는 잠겨 있음)
>
> 주제는 12/7 Claude·ChatGPT·Gemini 투표(3:0)로 확정. 로드맵: [docs/roadmap.md](docs/roadmap.md)

## 시연 시나리오

```
입력: "넷플릭스 월 17,000원, 유튜브 프리미엄 월 14,900원 써" + 카드 승인 문자 + 무료체험 종료 안내 메일
  → 에이전트가 서비스·금액·주기·결제일·무료체험 여부를 추출, 확인 후 저장
  → 모호한 항목은 지어내지 않고 되묻기 ("결제일이 언제인가요?")
  → 월·연 지출, 무료체험 D-day·중복 구독 경고
  → "이번 달 3만 원 이하로 줄이고 싶어" → 체감 활용도를 묻고 조정안·변경 전후 비교
  → 승인하면 목록 갱신, 갱신일 캘린더 알림(.ics)
```

## 공모전 핵심 정보

| 항목 | 내용 |
|---|---|
| 접수 마감 | **2026-12-31(목)** — 이메일 sjcusw@sjcu.ac.kr |
| 결과 발표 | 2027-01-20(수) |
| 심사 배점 | 창의성 20 · 실용성 20 · AI 기술 활용성 25 · 구현 완성도 25 · 제출자료 10 |
| 핵심 | 실제로 작동해야 함 (아이디어·홍보 영상만 내면 심사 제외) |
| 팀 노션 | [공모전 팀 페이지](https://app.notion.com/p/42bef122b1c9800a94d1eea884f5041a) (공유 초대 필요) |

### 제출물 체크리스트

- [ ] 참가신청서 / 작품소개서 (지정 양식)
- [ ] 개인정보·저작물·초상권 동의서 (팀원 각자)
- [ ] AI 서비스 소개자료 PPT/PDF 5~10쪽 (개발 목적, 서비스 소개, AI 기술 활용, 구현 화면, 기대효과, **사용한 AI 도구 명시**)
- [ ] 시연 영상 MP4 5분 이내, 1920×1080 이상 (실제 작동 화면)
- [ ] 구현 결과물: 이 저장소 링크 + README + 실행 방법/URL
- [ ] 전부 `AI공모전_작품명_참가자명.zip` 하나로 압축, 메일 제목 `[AI 공모전] 작품명_참가자명`

## 실행 방법

```bash
pip install -r requirements.txt
cp .env.example .env        # .env 에 ANTHROPIC_API_KEY 입력 (절대 커밋 금지)
streamlit run src/app.py    # 브라우저에서 http://localhost:8501
pytest                      # API 없이 계산·도구·에이전트 루프 테스트
python scripts/evaluate.py --split dev   # 정량 평가 (API 키 필요, --oracle 은 키 없이 채점기 점검)
```

- 처음 실행하면 시연용 가상 구독 5개가 자동으로 들어갑니다 (`data/subscriptions.db`, 지우면 다시 생성).
- 모델은 `.env`의 `SUBAGENT_MODEL`로 바꿀 수 있습니다 (기본 `claude-opus-5-5`, 비용을 줄이려면 `claude-haiku-5-5`).
- 배포 방법: [docs/deploy.md](docs/deploy.md) (Streamlit Community Cloud, 키는 Secrets에만)

## 구조

```
src/app.py                 Streamlit 화면 (대화, 현황, 승인 카드, 처리 과정 보기)
src/subagent/agent.py      에이전트 루프: Claude가 도구를 고르고, 결과를 받아 답함
src/subagent/tools.py      도구 10개. 데이터를 바꾸는 도구는 '승인 대기'만 만듦
src/subagent/calc.py       금액·날짜·목표 예산 조합 계산 (LLM이 아니라 코드)
src/subagent/catalog.py    서비스명 사전, 고정 환율표
src/subagent/store.py      SQLite 저장, 변경 이력
src/subagent/seed.py       시연용 가상 데이터
src/subagent/ics.py        캘린더(.ics) 내보내기 (결제 3일 전·체험 종료 1일 전 알림)
src/subagent/evaluation.py 정량 평가 채점 (필드별 정확도, 지어내기율, 누락 감지율)
scripts/evaluate.py        정량 평가 실행
data/eval/cases.jsonl      정답 라벨 (dev=개발용, test=발표용 평가, 동현 님이 30건으로 확장)
data/sample_inputs.md      시연·테스트용 입력 예시
docs/                      로드맵·JSON 규격·AI 사용 기록
tests/                     pytest
```

## 팀 작업 규칙

1. **API 키·비밀번호는 절대 커밋하지 않기.** `.env` 파일에만 두고, `.env`는 `.gitignore`로 제외되어 있음. 공개 저장소라서 한 번 올라가면 바로 노출됨.
2. 작업은 브랜치를 따서 하고(`feature/기능이름`), Pull Request로 `main`에 합치기.
3. 샘플 결제 자료는 모두 가상 데이터로 만들기. 실제 카드번호·이름·전화번호 금지.
4. 사용한 AI 도구와 프롬프트는 `docs/ai-usage.md`에 계속 기록하기 (소개자료 필수 항목).
