import json

from eval.run_eval import QUESTIONS, hit_rate_by_type, is_match


def test_match_accepts_one_page_or_a_list():
    chunk = {"source": "a.pdf", "page": 3}
    assert is_match(chunk, {"expected_source": "a.pdf", "expected_page": 3})
    assert is_match(chunk, {"expected_source": "a.pdf", "expected_page": [2, 3]})
    assert not is_match(chunk, {"expected_source": "a.pdf", "expected_page": [1, 2]})
    assert not is_match(chunk, {"expected_source": "b.pdf", "expected_page": 3})


def test_hits_are_counted_per_type():
    items = [{"type": "natural"}, {"type": "natural"}, {"type": "part_number"}]
    assert hit_rate_by_type(items, [1, None, 4]) == {"natural": "1/2", "part_number": "1/1"}


def test_question_file_is_complete():
    items = [json.loads(line) for line in QUESTIONS.read_text(encoding="utf-8").splitlines()]
    assert len(items) == 25
    assert len({item["question"] for item in items}) == 25
    assert all(item["expected_page"] and item["answer"] and item["type"] for item in items)
