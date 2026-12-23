import pytest

from eval.sus import sus_score


def test_sus_score():
    assert sus_score([5, 1] * 5) == 100
    assert sus_score([3] * 10) == 50
    assert sus_score([4, 2] * 5) == 75
    with pytest.raises(ValueError):
        sus_score([6] * 10)
