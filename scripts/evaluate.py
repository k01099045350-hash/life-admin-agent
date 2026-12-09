"""정량 평가 실행.

  python scripts/evaluate.py --split dev            # 개발용 (프롬프트 고칠 때)
  python scripts/evaluate.py --split test --save    # 평가용 (발표 숫자, 프롬프트 개선에 쓰지 않기)
  python scripts/evaluate.py --oracle               # API 없이 채점기 자체 점검 (정답을 그대로 넣어 100%가 나와야 함)

실제 실행은 ANTHROPIC_API_KEY가 필요하고, 건당 API 호출 1~3회가 든다.
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from subagent import config  # noqa: E402
from subagent.catalog import normalize_service  # noqa: E402
from subagent.evaluation import load_cases, score_case, summarize, to_markdown  # noqa: E402
from subagent.store import Store  # noqa: E402


def predict_with_agent(case: dict) -> list[dict]:
    from subagent.agent import SubscriptionAgent
    agent = SubscriptionAgent(Store())  # 빈 저장소에서 한 건씩
    agent.send("다음 결제 자료에서 구독을 찾아 등록해 줘. 되묻지 말고 자료에 있는 정보만으로 등록 대기에 올려.\n\n" + case["input"])
    return agent.executor.extraction_log


def predict_oracle(case: dict) -> list[dict]:
    return [{**e, "service_name": normalize_service(e["service_name"])[0]} for e in case["expected"]]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", choices=["dev", "test", "all"])
    ap.add_argument("--cases", default=str(ROOT / "data/eval/cases.jsonl"))
    ap.add_argument("--oracle", action="store_true", help="API 없이 채점기 점검")
    ap.add_argument("--save", action="store_true", help="docs/eval-results.md 에 결과 추가")
    args = ap.parse_args()

    cases = load_cases(args.cases, args.split)
    predict = predict_oracle if args.oracle else predict_with_agent
    results = []
    for c in cases:
        try:
            pred = predict(c)
        except Exception as e:  # 한 건 실패가 전체를 멈추지 않게
            print(f"[{c['id']}] 실행 오류: {e}")
            pred = []
        r = score_case(c, pred)
        results.append(r)
        print(f"[{c['id']}] {'완전 일치' if r.exact else '불일치'} {r.note}")

    summary = summarize(results)
    title = f"{datetime.now():%Y-%m-%d %H:%M} · split={args.split} · model={'oracle' if args.oracle else config.MODEL}"
    md = to_markdown(summary, results, title)
    print("\n" + md)
    if args.save and not args.oracle:
        out = ROOT / "docs/eval-results.md"
        head = "" if out.exists() else "# 정량 평가 결과\n\n발표 자료에는 split=test 결과만 쓴다.\n\n"
        out.write_text((out.read_text(encoding="utf-8") if out.exists() else head) + md + "\n", encoding="utf-8")
        print(f"저장: {out}")


if __name__ == "__main__":
    main()
