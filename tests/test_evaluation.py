"""Metrikler, tıklama modelleri, ağırlık öğrenme ve istatistik testleri."""
import math

import numpy as np
import pytest

from zone_search.clicks import DependentClickModel, PositionBasedModel, expected_reciprocal_rank
from zone_search.evaluation import average_precision, ndcg_at_k, precision_at_k, recall_at_k, reciprocal_rank
from zone_search.learning import fit_least_squares, grid_search, simplex_grid, two_zone_optimum
from zone_search.significance import bootstrap_ci, compare, holm


class TestMetrics:
    ranked = list(range(1, 11))
    qrels = {1: 2, 3: 2, 6: 2, 8: 2, 2: 1}     # 2. ürün kısmen uygun: ikili metriklerde sayılmaz

    def test_precision_and_recall(self):
        assert precision_at_k(self.ranked, self.qrels, 5) == pytest.approx(2 / 5)
        assert recall_at_k(self.ranked, self.qrels, 6) == pytest.approx(3 / 4)

    def test_average_precision(self):
        assert average_precision(self.ranked, self.qrels, 10) == pytest.approx((1 + 2 / 3 + 3 / 6 + 4 / 8) / 4)

    def test_reciprocal_rank(self):
        assert reciprocal_rank([2, 9, 3], self.qrels) == pytest.approx(1 / 3)
        assert reciprocal_rank([9], self.qrels) == 0

    def test_ndcg_by_hand(self):
        dcg = 1 / math.log2(2) + 3 / math.log2(3)
        ideal = 3 / math.log2(2) + 1 / math.log2(3)
        assert ndcg_at_k(["b", "a"], {"a": 2, "b": 1}, 10) == pytest.approx(dcg / ideal)
        assert ndcg_at_k(["a", "b"], {"a": 2, "b": 1}, 10) == pytest.approx(1)


class TestClickModels:
    def test_position_based_model(self):
        model = PositionBasedModel(eta=1, attractiveness=(0, 0.5, 1))
        assert model.click_probabilities([2, 1, 2]) == pytest.approx([1, 0.25, 1 / 3])
        assert model.ctr([1, 1], k=10) == pytest.approx(0.75 / 10)
        assert model.session_click_rate([1, 1]) == pytest.approx(1 - 0.5 * 0.75)

    def test_dependent_click_model(self):
        model = DependentClickModel(click=(0, 0.5, 1), stop=(0, 0.5, 0.5))
        assert model.click_probabilities([2, 1, 2]) == pytest.approx([1, 0.25, 0.375])

    def test_expected_reciprocal_rank(self):
        assert expected_reciprocal_rank([2, 2]) == pytest.approx(3 / 4 + 1 / 4 * 3 / 4 / 2)


class TestLearning:
    def test_two_zone_closed_form(self):
        """g = (n10r + n01n) / toplam; IIR 6.1.2'deki örnek sayımlar için 1/4."""
        assert two_zone_optimum(n10r=0, n10n=1, n01r=2, n01n=1) == pytest.approx(0.25)
        with pytest.raises(ValueError):
            two_zone_optimum(0, 0, 0, 0)

    def test_least_squares_agrees_with_closed_form(self):
        s = np.array([[1, 0]] * 1 + [[0, 1]] * 3 + [[1, 1]] * 2)
        r = np.array([0, 1, 1, 0, 1, 0])
        assert fit_least_squares(s, r)[0] == pytest.approx(two_zone_optimum(0, 1, 2, 1), abs=1e-6)

    def test_simplex_grid(self):
        grid = list(simplex_grid(0.1))
        assert len(grid) == 286 == math.comb(13, 3)
        assert all(sum(g) == pytest.approx(1) for g in grid)

    def test_grid_search(self):
        assert grid_search(lambda w: -abs(w.title - 0.5) - abs(w.brand - 0.5)).as_tuple() == (0.5, 0.5, 0, 0)


class TestSignificance:
    def test_holm(self):
        assert holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
        assert holm([0.9, 0.8]) == [1.0, 1.0]

    def test_identical_systems(self):
        result = compare([0.1, 0.5], [0.1, 0.5])
        assert result.wilcoxon_p == 1 and result.mean_diff == 0

    def test_clear_difference(self):
        base = np.linspace(0, 0.5, 30)
        result = compare(base + np.linspace(0.1, 0.2, 30), base)
        assert result.wins == 30 and result.wilcoxon_p < 0.001 and result.ci[0] > 0.1

    def test_bootstrap_is_reproducible(self):
        values = np.arange(20) / 20
        assert bootstrap_ci(values) == bootstrap_ci(values)
        low, high = bootstrap_ci(values)
        assert low < values.mean() < high
