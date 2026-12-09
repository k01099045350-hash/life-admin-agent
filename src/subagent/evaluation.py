"""정량 평가: 정답 라벨과 에이전트 추출 결과를 필드별로 비교한다.

지표
- 필드별 정확도: 서비스명·금액·통화·주기·다음 결제일·무료체험·체험 종료일
- 건 단위 완전 일치율
- 지어내기(환각)율: 정답이 비어 있는데(null/unknown) 값을 채운 비율 — 낮을수록 좋음
- 누락 감지율: 정답이 비어 있을 때 비워 두고 되물은 비율 — 높을수록 좋음
"""
import json
from dataclasses import dataclass, field
from pathlib import Path

FIELDS = ["service_name", "amount", "currency", "billing_cycle", "next_billing_date", "is_free_trial", "trial_end_date"]
EMPTY = (None, "unknown")


@dataclass
class CaseResult:
    case_id: str
    split: str
    source_type: str
    field_hits: dict = field(default_factory=dict)  # field -> (맞은 수, 전체)
    exact: bool = False
    fabricated: int = 0
    empty_expected: int = 0
    note: str = ""


def load_cases(path: str | Path, split: str | None = None) -> list[dict]:
    cases = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    return [c for c in cases if split in (None, "all") or c["split"] == split]


def _same(field_name: str, exp, got) -> bool:
    if exp in EMPTY and got in EMPTY:
        return True
    if field_name == "amount" and exp is not None and got is not None:
        return abs(float(exp) - float(got)) < 0.01
    return exp == got


def score_case(case: dict, predicted: list[dict]) -> CaseResult:
    r = CaseResult(case["id"], case["split"], case["source_type"])
    unmatched = list(predicted)
    all_exact = len(predicted) == len(case["expected"])
    for exp in case["expected"]:
        got = next((p for p in unmatched if p.get("service_name") == exp["service_name"]), None)
        if got is not None:
            unmatched.remove(got)
        else:
            got = {}
            all_exact = False
            r.note += f"{exp['service_name']} 못 찾음. "
        for f in FIELDS:
            ok = _same(f, exp[f], got.get(f)) if got else False
            hit, total = r.field_hits.get(f, (0, 0))
            r.field_hits[f] = (hit + ok, total + 1)
            all_exact &= ok
            if exp[f] in EMPTY and f != "is_free_trial":
                r.empty_expected += 1
                if got and got.get(f) not in EMPTY:
                    r.fabricated += 1
    if unmatched:
        r.note += "정답에 없는 항목: " + ", ".join(p.get("service_name", "?") for p in unmatched)
    r.exact = all_exact
    return r


def summarize(results: list[CaseResult]) -> dict:
    fields = {}
    for f in FIELDS:
        hit = sum(r.field_hits.get(f, (0, 0))[0] for r in results)
        total = sum(r.field_hits.get(f, (0, 0))[1] for r in results)
        fields[f] = round(100 * hit / total, 1) if total else None
    empty = sum(r.empty_expected for r in results)
    fab = sum(r.fabricated for r in results)
    return {
        "cases": len(results),
        "field_accuracy": fields,
        "exact_match": round(100 * sum(r.exact for r in results) / len(results), 1) if results else None,
        "fabrication_rate": round(100 * fab / empty, 1) if empty else 0.0,
        "missing_detection": round(100 * (empty - fab) / empty, 1) if empty else None,
    }


FIELD_KO = {"service_name": "서비스명", "amount": "금액", "currency": "통화", "billing_cycle": "결제 주기",
            "next_billing_date": "다음 결제일", "is_free_trial": "무료체험 여부", "trial_end_date": "체험 종료일"}


def to_markdown(summary: dict, results: list[CaseResult], title: str) -> str:
    lines = [f"## {title}", "", f"- 평가 건수: {summary['cases']}건",
             f"- 건 단위 완전 일치: {summary['exact_match']}%",
             f"- 지어내기(환각)율: {summary['fabrication_rate']}% (낮을수록 좋음)",
             f"- 누락 감지율: {summary['missing_detection']}% (빈 정보를 비워 두고 되물은 비율)", "",
             "| 필드 | 정확도 |", "|---|---|"]
    lines += [f"| {FIELD_KO[f]} | {v}% |" for f, v in summary["field_accuracy"].items()]
    misses = [r for r in results if not r.exact]
    if misses:
        lines += ["", "틀린 건:"] + [f"- {r.case_id} ({r.source_type}): {r.note or '필드 불일치'}" for r in misses]
    return "\n".join(lines) + "\n"
