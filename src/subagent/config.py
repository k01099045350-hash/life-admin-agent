"""설정값. 비밀값(API 키)은 절대 여기 쓰지 말고 .env 또는 Streamlit secrets에 둔다."""
import os
from datetime import date, datetime
from zoneinfo import ZoneInfo


def _load_dotenv(path: str = ".env") -> None:
    """의존성 없이 .env 읽기 (이미 설정된 환경변수는 덮어쓰지 않음)."""
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            if v.strip():
                os.environ.setdefault(k.strip(), v.strip())


_load_dotenv()

# 사용할 Claude 모델. 비용을 줄이려면 .env에 SUBAGENT_MODEL=claude-haiku-5-5 로 바꾸면 된다.
MODEL = os.getenv("SUBAGENT_MODEL", "claude-opus-5-5")
# 생각 깊이: low / medium / high. 대화형 데모는 low면 충분하고 빠르다.
EFFORT = os.getenv("SUBAGENT_EFFORT", "low")
# SQLite 파일 위치
DB_PATH = os.getenv("SUBAGENT_DB", "data/subscriptions.db")
# 에이전트가 한 번의 요청에서 도구를 부를 수 있는 최대 횟수 (무한 반복 방지)
MAX_TOOL_ROUNDS = int(os.getenv("SUBAGENT_MAX_TOOL_ROUNDS", "8"))

TZ = ZoneInfo("Asia/Seoul")


def today() -> date:
    """한국 시간 기준 오늘 날짜. 테스트에서는 SUBAGENT_TODAY=2026-12-07 처럼 고정할 수 있다."""
    fixed = os.getenv("SUBAGENT_TODAY")
    if fixed:
        return date.fromisoformat(fixed)
    return datetime.now(TZ).date()
