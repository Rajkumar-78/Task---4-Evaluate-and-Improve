import pytest
from eka.fusion import reciprocal_rank_fusion as rrf


def test_basic_scores_match_formula():
    out = dict(rrf([["a", "b", "c"], ["b", "a", "d"]], k=60))
    assert out["a"] == pytest.approx(1 / 61 + 1 / 62)
    assert out["b"] == pytest.approx(1 / 62 + 1 / 61)
    assert out["c"] == pytest.approx(1 / 63) and out["d"] == pytest.approx(1 / 63)


def test_doc_in_both_lists_beats_doc_in_one():
    fused = [d for d, _ in rrf([["a", "x"], ["b", "x"]])]
    assert fused[0] == "x"            # rank 2 in both beats rank 1 in only one list


def test_weights_change_order():
    base = [d for d, _ in rrf([["a"], ["b"]], weights=[1, 1])]
    heavy = [d for d, _ in rrf([["a"], ["b"]], weights=[1, 3])]
    assert base == ["a", "b"] and heavy == ["b", "a"]


def test_ties_are_deterministic_first_seen_wins():
    assert [d for d, _ in rrf([["a"], ["b"]])] == ["a", "b"]


def test_duplicates_in_one_list_counted_once():
    out = dict(rrf([["a", "a", "b"]], k=10))
    assert out["a"] == pytest.approx(1 / 11) and out["b"] == pytest.approx(1 / 13)


def test_empty_and_single_list():
    assert rrf([]) == [] and rrf([[], []]) == []
    assert [d for d, _ in rrf([["x", "y"]])] == ["x", "y"]


@pytest.mark.parametrize("bad", [dict(k=0)])
def test_invalid_k(bad):
    with pytest.raises(ValueError):
        rrf([["a"]], **bad)


def test_weights_length_mismatch():
    with pytest.raises(ValueError):
        rrf([["a"], ["b"]], weights=[1])
