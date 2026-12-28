"""Deneylerin ortak parçaları: ağırlık ayarları, hızlı değerlendirme tezgâhı, CSV yazıcı."""
from __future__ import annotations

import csv
import math
from functools import cache
from pathlib import Path
from typing import Dict, List, Mapping, NamedTuple, Sequence

import numpy as np

from zone_search import ZoneSearchEngine, ZoneWeights
from zone_search.clicks import USER_PROFILES, PositionBasedModel, expected_reciprocal_rank
from zone_search.evaluation import TestQuery, evaluate, exponential_gain

ROOT = Path(__file__).resolve().parent.parent
DATA, RESULTS, FIGURES = ROOT / "data", ROOT / "results", ROOT / "docs" / "figures"

PROJECT = "Proje"      # proje tanımında verilen 0.4 / 0.3 / 0.2 / 0.1
CONFIGS: Dict[str, ZoneWeights] = {
    PROJECT: ZoneWeights(0.40, 0.30, 0.20, 0.10),
    "Eşit": ZoneWeights(0.25, 0.25, 0.25, 0.25),
    "Sadece başlık": ZoneWeights(1.00, 0.00, 0.00, 0.00),
    "Marka ağırlıklı": ZoneWeights(0.30, 0.50, 0.15, 0.05),
    "Açıklama ağırlıklı": ZoneWeights(0.20, 0.10, 0.60, 0.10),
    "Yorum ağırlıklı": ZoneWeights(0.20, 0.10, 0.20, 0.50),
}
ZONE_RANKERS = ("cosine", "fractional", "boolean")
PBM = PositionBasedModel()


class ScoredCandidates(NamedTuple):
    """Bir sorgunun adayları, eşitlik bozma sırasına (kalite, doc_id) göre önceden dizilmiş."""

    docs: np.ndarray
    zone_scores: np.ndarray     # (aday, zone)
    grades: np.ndarray


class Bench:
    """Zone skor matrislerini bir kez hesaplar; ağırlık değiştirmek yalnızca matris çarpımıdır.

    Sonuçlar ZoneSearchEngine.search ile birebir aynıdır (tests/test_experiments.py doğrular).
    """

    def __init__(self, engine: ZoneSearchEngine, queries: Sequence[TestQuery]):
        self.engine, self.queries = engine, list(queries)
        self._cache: Dict[tuple, ScoredCandidates] = {}
        self._ideal = [_dcg(sorted(q.qrels.values(), reverse=True)[:10]) for q in self.queries]

    def candidates(self, i: int, ranker: str = "cosine") -> ScoredCandidates:
        key = (i, ranker)
        if key not in self._cache:
            q, quality = self.queries[i], self.engine.quality
            scores = self.engine.rankers[ranker].zone_scores(self.engine.preprocessor(q.text))
            docs = sorted(scores, key=lambda d: (-quality[d], d))
            self._cache[key] = ScoredCandidates(
                np.array(docs, int), np.array([scores[d] for d in docs], float).reshape(len(docs), 4),
                np.array([q.qrels.get(d, 0) for d in docs], int))
        return self._cache[key]

    def top(self, i: int, weights: ZoneWeights, ranker: str = "cosine", k: int = 10) -> np.ndarray:
        """i. sorgunun ilk k sonucu; candidates() dizilerine indis olarak."""
        c = self.candidates(i, ranker)
        totals = np.round(c.zone_scores @ np.array(weights.normalized().as_tuple()), 10)
        order = np.argsort(-totals, kind="stable")[:k]
        return order[totals[order] > 0]

    def ndcg(self, i: int, weights: ZoneWeights, ranker: str = "cosine") -> float:
        """Izgara arama için yalnızca NDCG@10."""
        return _dcg(self.candidates(i, ranker).grades[self.top(i, weights, ranker)]) / self._ideal[i]

    def run(self, weights: ZoneWeights, ranker: str = "cosine") -> List[Dict[str, float]]:
        """Her sorgu için alaka ve tıklama metrikleri."""
        rows = []
        for i, q in enumerate(self.queries):
            if ranker in ZONE_RANKERS:
                ids = self.candidates(i, ranker).docs[self.top(i, weights, ranker)].tolist()
            else:
                ids = self.engine.ranked_ids(q.text, weights=weights, ranker=ranker)
            rows.append(score_list(ids, q.qrels))
        return rows


def score_list(ids: Sequence[int], qrels: Mapping[int, int]) -> Dict[str, float]:
    """Tek bir sonuç listesinin alaka metrikleri + tahmini tıklama ölçüleri."""
    grades = [qrels.get(d, 0) for d in ids]
    return {
        **evaluate(ids, qrels),
        "CTR@1": PBM.ctr(grades, k=1),
        "CTR@10": PBM.ctr(grades),
        "Oturum@3": PBM.session_click_rate(grades, k=3),
        **{f"CTR {name}": model.ctr(grades) for name, model in USER_PROFILES.items()},
        "ERR": expected_reciprocal_rank(grades),
    }


@cache
def _discount(i: int) -> float:
    return 1 / math.log2(i + 2)


def _dcg(grades: Sequence[int]) -> float:
    return sum(exponential_gain(int(g)) * _discount(i) for i, g in enumerate(grades))


def column(rows: Sequence[Mapping[str, float]], name: str) -> np.ndarray:
    return np.array([r[name] for r in rows], float)


def write_csv(name: str, rows: Sequence[Mapping]) -> List[Mapping]:
    """results/<name>.csv yazar ve satırları geri döndürür."""
    RESULTS.mkdir(parents=True, exist_ok=True)
    with open(RESULTS / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, 6) if isinstance(v, (float, np.floating)) else v for k, v in row.items()})
    return list(rows)
