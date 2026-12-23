from app.fusion import reciprocal_rank_fusion, tokenize


def test_tokenize_lowercases_and_splits():
    assert tokenize("Max. Temp: 85 °C (LM317-T)") == ["max", "temp", "85", "c", "lm317", "t"]


def test_item_ranked_high_in_both_lists_wins():
    vector = ["a", "b", "c"]
    keyword = ["b", "d", "a"]
    fused = reciprocal_rank_fusion([vector, keyword])
    assert fused[0] in ("a", "b")
    assert set(fused) == {"a", "b", "c", "d"}


def test_single_list_keeps_order():
    assert reciprocal_rank_fusion([["x", "y", "z"]]) == ["x", "y", "z"]


def test_empty_input():
    assert reciprocal_rank_fusion([]) == []
