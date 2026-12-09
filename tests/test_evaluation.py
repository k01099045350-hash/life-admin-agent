from pathlib import Path

from subagent.evaluation import load_cases, score_case, summarize

CASES = Path(__file__).resolve().parents[1] / "data/eval/cases.jsonl"


def test_cases_file_is_valid_and_split():
    cases = load_cases(CASES, "all")
    assert len({c["id"] for c in cases}) == len(cases)
    assert {c["split"] for c in cases} == {"dev", "test"}
    assert all(c["source_type"] in ("manual", "sms", "email") for c in cases)


def test_perfect_prediction_scores_100():
    cases = load_cases(CASES, "all")
    results = [score_case(c, [dict(e) for e in c["expected"]]) for c in cases]
    s = summarize(results)
    assert s["exact_match"] == 100.0 and s["fabrication_rate"] == 0.0
    assert all(v == 100.0 for v in s["field_accuracy"].values())


def test_fabrication_is_counted():
    case = load_cases(CASES, "all")[1]  # 티빙 문자: 주기·결제일 정보 없음
    guess = dict(case["expected"][0], billing_cycle="monthly", next_billing_date="2027-01-03")
    r = score_case(case, [guess])
    assert r.fabricated == 2 and not r.exact
    s = summarize([r])
    assert s["fabrication_rate"] == round(100 * 2 / r.empty_expected, 1)


def test_missing_and_extra_items():
    case = load_cases(CASES, "all")[0]
    r = score_case(case, [{"service_name": "Spotify"}])
    assert not r.exact and "못 찾음" in r.note and "정답에 없는 항목" in r.note
