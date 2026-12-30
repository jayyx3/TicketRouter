import pytest

from evaluation.accuracy import build_report, macro_f1, score, sign_test, wilson


def test_statistics_match_known_values():
    assert wilson(8, 10) == pytest.approx((0.490, 0.943), abs=0.001)
    assert sign_test(1, 9) == pytest.approx(0.0215, abs=0.0001)
    assert sign_test(5, 5) == 1.0
    assert macro_f1(["a", "a", "b"], ["a", "b", "b"]) == pytest.approx(2 / 3)


def test_urgency_within_one_level():
    labels = {"1": {"urgency": "P1"}, "2": {"urgency": "P2"}, "3": {"urgency": "P4"}}
    answers = {"1": {"urgency": "P1"}, "2": {"urgency": "P3"}, "3": {"urgency": "P1"}}
    result = score(labels, answers, "urgency")
    assert result["correct"] == 1
    assert result["within_one_level"] == pytest.approx(2 / 3)


def test_report_compares_with_and_without_search():
    right = {"category": "Bug", "urgency": "P3", "team": "Billing"}
    wrong = {"category": "How-To", "urgency": "P4", "team": "Integrations"}
    labels = {str(i): right for i in range(4)}
    answers = {"with_search": labels, "without_search": {str(i): wrong if i < 3 else right for i in range(4)}}
    data, text = build_report(labels, answers, labels, "test-model")
    assert data["search_effect"]["category"]["only_a_correct"] == 3
    assert data["scores"]["Same model, no search"]["team"]["accuracy"] == 0.25
    assert "Only 4 tickets are labelled" in text
