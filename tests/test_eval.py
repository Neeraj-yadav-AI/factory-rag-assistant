import json

from eval.run_eval import (
    QUESTIONS,
    first_rank,
    has_answer,
    hit_rate,
    hit_rate_by_type,
    is_match,
    mean_reciprocal_rank,
)


def test_match_accepts_one_page_or_a_list():
    chunk = {"source": "a.pdf", "page": 3}
    assert is_match(chunk, {"expected_source": "a.pdf", "expected_page": 3})
    assert is_match(chunk, {"expected_source": "a.pdf", "expected_page": [2, 3]})
    assert not is_match(chunk, {"expected_source": "a.pdf", "expected_page": [1, 2]})
    assert not is_match(chunk, {"expected_source": "b.pdf", "expected_page": 3})


def test_right_page_without_the_answer_is_not_a_passage_hit():
    item = {"expected_source": "uno.pdf", "expected_page": [2], "evidence": ["Flash 2 kB SRAM"]}
    other_chip = {"source": "uno.pdf", "page": 2, "text": "16 kB ISP Flash 512B SRAM"}
    main_chip = {"source": "uno.pdf", "page": 2, "text": "32 kB Flash\n2 kB SRAM"}
    other_file = {**main_chip, "source": "mega.pdf"}
    results = [other_file, other_chip, main_chip]
    assert first_rank(results, item, is_match) == 2
    assert first_rank(results, item, has_answer) == 3
    assert first_rank(results[:2], item, has_answer) is None


def test_evidence_ignores_dash_space_and_unit_variants():
    item = {"expected_source": "a.pdf", "expected_page": 1, "evidence": ["-20°C at 7 \u03bcA"]}
    assert has_answer({"source": "a.pdf", "page": 1, "text": "from \u221220 \u00baC at 7\u00b5A"}, item)


def test_metrics():
    assert hit_rate([1, None, 2, None]) == 0.5
    assert mean_reciprocal_rank([1, None, 2, None]) == 0.375


def test_hits_are_counted_per_type():
    items = [{"type": "natural"}, {"type": "natural"}, {"type": "part_number"}]
    assert hit_rate_by_type(items, [1, None, 4]) == {"natural": "1/2", "part_number": "1/1"}


def test_question_file_is_complete():
    items = [json.loads(line) for line in QUESTIONS.read_text(encoding="utf-8").splitlines()]
    assert len(items) == 25
    assert len({item["question"] for item in items}) == 25
    assert all(item["expected_page"] and item["answer"] and item["type"] and item["evidence"] for item in items)
