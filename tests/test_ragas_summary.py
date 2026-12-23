from app.rag import NOT_FOUND
from eval.run_ragas import summarise


def test_refusals_and_judge_failures_are_counted_not_averaged():
    rows = [
        {"answer": "85 °C [1]", "faithfulness": 1.0, "answer_relevancy": 0.8},
        {"answer": "5 V [2]", "faithfulness": 0.5, "answer_relevancy": None},
        {"answer": "3 V [1]", "faithfulness": float("nan"), "answer_relevancy": 0.6},
        {"answer": NOT_FOUND, "faithfulness": 0.0, "answer_relevancy": 0.0},
    ]
    assert summarise(rows) == {
        "questions": 4,
        "refused": 1,
        "faithfulness": 0.75,
        "faithfulness_scored": 2,
        "answer_relevancy": 0.7,
        "answer_relevancy_scored": 2,
    }
