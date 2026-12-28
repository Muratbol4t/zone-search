"""
Arama motoru: sorgu ayrıştırma, parametrik filtre, zone skorlama ve ilk k seçimi.

    sorgu ─► parse_query ─► metin ─► Preprocessor ─► terimler ─┐
                  └► filtreler ─► ParametricIndex.select ─► izinli dokümanlar
                                                               ▼
                                        Ranker.score ─► (kalite) ─► heap ile ilk k
"""
from __future__ import annotations

import heapq
import time
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Dict, FrozenSet, List, Optional, Sequence

from .catalog import ZONES, Product, load_catalog
from .index import ZoneIndex, log_tf
from .intent import CategoryClassifier
from .parametric import Filters, ParametricIndex
from .preprocessing import Preprocessor
from .query_parser import parse_query
from .scoring import DEFAULT_WEIGHTS, RANKERS, CosineZoneScorer, Ranker, ZoneScorer, ZoneWeights

_PRIOR_REVIEWS = 50   # Bayes ortalamasında "sanal" yorum sayısı


@dataclass(frozen=True)
class SearchResult:
    """Tek bir sonuç. zone_scores (s_z) ve contributions (g_z · s_z) yalnızca zone skorlayıcılarda doludur."""

    rank: int
    product: Product
    score: float
    zone_scores: Dict[str, float] = field(default_factory=dict)
    contributions: Dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class SearchResponse:
    query: str
    terms: List[str]
    filters: Filters
    results: List[SearchResult]
    matched_ids: FrozenSet[int]
    elapsed_ms: float
    predicted_category: Optional[str] = None

    @property
    def total(self) -> int:
        return len(self.matched_ids)


class ZoneSearchEngine:
    """Kataloğu indeksler ve ağırlıklı zone araması yapar."""

    def __init__(self, products: Sequence[Product], preprocessor: Optional[Preprocessor] = None,
                 index: Optional[ZoneIndex] = None):
        if not products:
            raise ValueError("Boş katalog indekslenemez.")
        start = time.perf_counter()
        self.products: Dict[int, Product] = {p.product_id: p for p in products}
        self.index = index or ZoneIndex.build(products, preprocessor)
        if self.index.zone_len.keys() != self.products.keys():
            raise ValueError("İndeks dosyası bu katalogla uyuşmuyor; yeniden oluşturun.")
        self.preprocessor = self.index.preprocessor
        self.parametric = ParametricIndex(products)
        self.classifier = CategoryClassifier(products, self.preprocessor)
        self.rankers: Dict[str, Ranker] = {name: cls(self.index) for name, cls in RANKERS.items()}
        self.quality = self._bayesian_ratings()
        self.build_ms = (time.perf_counter() - start) * 1000

    @classmethod
    def from_file(cls, path: str | Path, **kwargs) -> "ZoneSearchEngine":
        return cls(load_catalog(path), **kwargs)

    def _bayesian_ratings(self) -> Dict[int, float]:
        """Statik kalite skoru, [0, 1]. Az yorumlu ürünün puanı katalog ortalamasına çekilir:

            q(d) = (n·puan + m·ortalama) / (n + m) / 5
        """
        mean = sum(p.rating for p in self.products.values()) / len(self.products)
        return {d: (p.review_count * p.rating + _PRIOR_REVIEWS * mean) / (p.review_count + _PRIOR_REVIEWS) / 5
                for d, p in self.products.items()}

    def _ranker(self, name: str) -> Ranker:
        try:
            return self.rankers[name]
        except KeyError:
            raise ValueError(f"Bilinmeyen sıralayıcı: {name!r}. Seçenekler: {', '.join(self.rankers)}") from None

    # ------------------------------------------------------------- arama
    def search(self, query: str, weights: ZoneWeights = DEFAULT_WEIGHTS, filters: Optional[Filters] = None,
               k: int = 10, ranker: str = "cosine", quality_weight: float = 0.0,
               auto_category: bool = False) -> SearchResponse:
        """Sorguyu çalıştırır.

        quality_weight (λ): net = (1 - λ)·skor + λ·q(d)   (IIR 7.1.4)
        auto_category: kategori filtresi seçilmemişse ve sınıflandırıcı eminse kategoriyi uygular.
        """
        scorer = self._ranker(ranker)
        if k < 1:
            raise ValueError("k en az 1 olmalıdır.")
        if not 0 <= quality_weight <= 1:
            raise ValueError("quality_weight 0-1 arasında olmalıdır.")

        start = time.perf_counter()
        parsed = parse_query(query)
        filters = (filters or Filters()).merge(parsed.filters)
        terms = self.preprocessor(parsed.text)
        category = None
        if auto_category and not filters.categories:
            category = self.classifier.predict(terms)
            if category:
                filters = replace(filters, categories=(category,))

        allowed = self.parametric.select(filters)
        if terms:
            scores = scorer.score(terms, weights, allowed)
            if quality_weight:
                scores = {d: (1 - quality_weight) * s + quality_weight * self.quality[d]
                          for d, s in scores.items()}
        else:   # metin yoksa saf parametrik arama: kaliteye göre sırala
            scores = {d: self.quality[d] for d in allowed or ()}

        top = heapq.nsmallest(k, scores, key=lambda d: self._sort_key(d, scores[d]))
        details = self._details(scorer, terms, weights, set(top))
        results = [SearchResult(i, self.products[d], scores[d], *details.get(d, ({}, {})))
                   for i, d in enumerate(top, 1)]
        return SearchResponse(query, terms, filters, results, frozenset(scores),
                              (time.perf_counter() - start) * 1000, category)

    def _sort_key(self, doc: int, score: float):
        """Skora göre azalan; eşitlikte kalite skoru, sonra küçük doküman numarası."""
        return -round(score, 10), -self.quality[doc], doc

    @staticmethod
    def _details(scorer: Ranker, terms, weights, docs):
        """İlk k sonucun zone skorları ve katkıları."""
        if not terms or not isinstance(scorer, ZoneScorer):
            return {}
        g = weights.normalized().as_tuple()
        return {d: (dict(zip(ZONES, s)), {z: gz * sz for z, gz, sz in zip(ZONES, g, s)})
                for d, s in scorer.zone_scores(terms, docs).items()}

    def ranked_ids(self, query: str, **kwargs) -> List[int]:
        """Yalnızca doküman numaraları (değerlendirme için)."""
        return [r.product.product_id for r in self.search(query, **kwargs).results]

    # -------------------------------------------------------- açıklanabilirlik
    def explain(self, query: str, product_id: int, weights: ZoneWeights = DEFAULT_WEIGHTS) -> List[dict]:
        """Kosinüs WZS hesabının dökümü: her (zone, terim) çifti için bir satır."""
        scorer: CosineZoneScorer = self.rankers["cosine"]
        terms = self.preprocessor(parse_query(query).text)
        vectors, g = scorer.query_vectors(terms), weights.normalized().as_tuple()
        rows = []
        for term in dict.fromkeys(terms):
            tf = dict(self.index.get(term)).get(product_id)
            for z, zone in enumerate(ZONES):
                if tf and tf[z]:
                    q, d = vectors[z][term], log_tf(tf[z]) / self.index.zone_norm[product_id][z]
                    rows.append({"zone": zone, "terim": term, "tf": tf[z], "idf": self.index.idf(term),
                                 "q": q, "d": d, "g": g[z], "katkı": g[z] * q * d})
        return rows
