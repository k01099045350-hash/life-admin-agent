"""Streamlit 화면 뼈대. 실행: streamlit run src/app.py
화면 디자인은 동현 님 담당 — 여기는 에이전트와 연결된 최소 동작 버전."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import os

import streamlit as st

# Streamlit Cloud에서는 secrets에, 로컬에서는 .env 또는 환경변수에 키를 둔다.
try:
    if "ANTHROPIC_API_KEY" in st.secrets and not os.getenv("ANTHROPIC_API_KEY"):
        os.environ["ANTHROPIC_API_KEY"] = st.secrets["ANTHROPIC_API_KEY"]
except Exception:
    pass

from subagent import calc, config, ics  # noqa: E402
from subagent.agent import SubscriptionAgent  # noqa: E402
from subagent.seed import seed_if_empty  # noqa: E402
from subagent.store import Store  # noqa: E402

st.set_page_config(page_title="구독 정리 에이전트", page_icon="💳", layout="wide")


@st.cache_resource
def get_store() -> Store:
    store = Store(config.DB_PATH)
    seed_if_empty(store)  # 배포 환경 재시작 시 빈 화면 방지
    return store


store = get_store()
if "agent" not in st.session_state:
    st.session_state.agent = SubscriptionAgent(store)
    st.session_state.chat = []  # [(role, text, trace)]
agent: SubscriptionAgent = st.session_state.agent
today = config.today()

# ---------------- 사이드바: 현황 ----------------
with st.sidebar:
    st.header("📊 내 구독 현황")
    subs = store.list()
    summary = calc.spending_summary(subs)
    c1, c2 = st.columns(2)
    c1.metric("월 구독료", f"{summary['monthly_total_krw']:,}원")
    c2.metric("연 환산", f"{summary['yearly_total_krw']:,}원")

    r = calc.risks(subs, today)
    for t in r["trials_ending"]:
        st.error(f"⏰ {t['service']} 무료체험 D-{t['d_day']} (이후 {t['price_after_krw']:,}원)")
    for d in r["duplicate_candidates"]:
        st.warning(f"🔁 {d['category']} 중복 후보: " + ", ".join(s["service"] for s in d["services"]))

    st.subheader("다가오는 결제 (30일)")
    for u in calc.upcoming(subs, today, 30):
        st.write(f"D-{u['d_day']} · {u['service']} · {u['amount_krw']:,}원 ({u['kind']})")

    cal_text, cal_events = ics.calendar_for(subs, today)
    st.download_button("📅 캘린더 내려받기 (.ics)", cal_text.encode("utf-8"), file_name="구독_결제_알림.ics",
                       mime="text/calendar", disabled=not cal_events, help="결제 3일 전, 무료체험 종료 1일 전에 알려줘요")

    st.subheader("전체 목록")
    st.dataframe(
        [{"서비스": s.service_name, "분류": s.category, "월 환산": calc.monthly_krw(s),
          "주기": s.billing_cycle, "활용도": s.usage_level or "-"} for s in subs],
        hide_index=True, width="stretch",
    )

# ---------------- 본문: 대화 ----------------
st.title("💳 구독 정리 에이전트")
st.caption("말로 등록하고, 결제 문자를 붙여넣고, 목표 금액에 맞춰 정리해 보세요. 모든 변경은 승인 후 반영돼요.")
AI_READY = bool(os.getenv("ANTHROPIC_API_KEY"))
if not AI_READY:
    st.info("AI 연결을 준비하고 있어요. 지금은 왼쪽 현황과 캘린더 내려받기만 쓸 수 있어요.")

for role, text, trace in st.session_state.chat:
    with st.chat_message(role):
        st.markdown(text)
        if trace:
            with st.expander("🔍 에이전트 처리 과정"):
                for i, step in enumerate(trace, 1):
                    st.markdown(f"**{i}. {step.title}**")
                    if step.detail:
                        st.code(step.detail, language="json")

# 승인 대기 카드
for action in list(agent.pending):
    with st.container(border=True):
        st.markdown(f"**✋ 승인 대기:** {action.summary}")
        m1, m2, m3 = st.columns(3)
        m1.metric("지금 월 구독료", f"{action.before_monthly_krw:,}원")
        m2.metric("변경 후", f"{action.after_monthly_krw:,}원")
        if action.savings_monthly_krw >= 0:
            m3.metric("월 절감액", f"{action.savings_monthly_krw:,}원", f"연 {action.savings_monthly_krw * 12:,}원")
        else:
            m3.metric("월 추가 지출", f"{-action.savings_monthly_krw:,}원")
        a, b = st.columns(2)
        if a.button("승인", key=f"ok_{action.id}", type="primary"):
            done = agent.executor.approve(action.id)
            st.session_state.chat.append(("assistant", "✅ 반영했어요: " + ", ".join(done), None))
            st.rerun()
        if b.button("취소", key=f"no_{action.id}"):
            agent.executor.reject(action.id)
            st.session_state.chat.append(("assistant", "변경을 취소했어요.", None))
            st.rerun()

# 추천 질문
chips = ["내 월 구독료 얼마야?", "이번 달 구독료를 3만 원 이하로 줄이고 싶어", "곧 결제되는 거 알려줘", "중복되는 구독 있어?"]
cols = st.columns(len(chips))
clicked = None
for col, chip in zip(cols, chips):
    if col.button(chip):
        clicked = chip

with st.expander("📩 결제 문자·메일 붙여넣기 / 영수증 사진 올리기"):
    pasted = st.text_area("결제 문자나 메일 내용을 그대로 붙여넣으세요", height=120)
    images = st.file_uploader("영수증·결제 화면 사진", type=["png", "jpg", "jpeg"], accept_multiple_files=True)
    send_paste = st.button("이 자료에서 구독 찾기")

prompt = st.chat_input("예: 넷플릭스 월 17,000원, 어도비 연 264,000원 써")
user_text, image_payload = None, []
if send_paste and (pasted or images):
    user_text = "다음 결제 자료에서 구독을 찾아 등록해 줘.\n\n" + (pasted or "(사진 참고)")
    image_payload = [(f.getvalue(), f.type) for f in images or []]
elif clicked:
    user_text = clicked
elif prompt:
    user_text = prompt

if user_text and not AI_READY:
    st.warning("아직 AI가 연결되지 않았어요. 잠시 후 다시 시도해 주세요.")
    user_text = None

if user_text:
    st.session_state.chat.append(("user", user_text, None))
    with st.spinner("에이전트가 생각하는 중..."):
        try:
            result = agent.send(user_text, image_payload)
            st.session_state.chat.append(("assistant", result.reply, result.trace))
        except Exception as e:
            st.session_state.chat.append(("assistant", f"오류가 났어요: {e}", None))
    st.rerun()
