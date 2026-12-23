"""
Arama motoru: zone indeks + parametrik indeks + Weighted Zone Score sıralayıcı.

Sorgu işleme hattı:
  1. Sorgu ön işlenir (indekslemedeki hattın aynısı).
  2. Parametrik filtrelerden izin verilen belge kümesi çıkarılır (fiyat, kategori, puan).
  3. Aday belgeler = (sorgu terimlerinden birini içeren belgeler) ∩ (filtre kümesi).
  4. Her aday için zone skorları s_i hesaplanır, score = Σ g_i·s_i.
  5. İsteğe bağlı statik kalite skoru (ürün puanı) eklenir:
         net_score = (1-λ)·WZS + λ·(rating/5)       (IIR 7.1.4, g(d) kalite skoru)
  6. Skora göre azalan, eşitlikte puana göre sıralanır; ilk k sonuç döndürülür.
"""
from __future__ import annotations

import heapq
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from .catalog import Product, load_catalog
from .parametric import Filters, ParametricIndex
from .preprocessing import Preprocessor
from .scoring import DEFAULT_WEIGHTS, SCORERS, ZoneWeights, weighted_zone_score
from .zone_index import ZoneIndex


@dataclass
class SearchResult:
    rank: int
    product: Product
    score: float
    zone_scores: Dict[str, float]
    contributions: Dict[str, float] = field(default_factory=dict)


@dataclass
class SearchResponse:
    query: str
    terms: List[str]
    results: List[SearchResult]
    total_matches: int
    elapsed_ms: float


class ZoneSearchEngine:
    def __init__(self, products: List[Product], preprocessor: Optional[Preprocessor] = None):
        t0 = time.perf_counter()
        self.pre = preprocessor or Preprocessor()
        self.products: Dict[int, Product] = {p.product_id: p for p in products}
        self.zone_index = ZoneIndex(self.pre).build(products)
        self.param_index = ParametricIndex().build(products)
        self._scorers = {name: cls(self.zone_index) for name, cls in SCORERS.items()}
        self.build_ms = (time.perf_counter() - t0) * 1000

    @classmethod
    def from_file(cls, path: str | Path, **kw) -> "ZoneSearchEngine":
        return cls(load_catalog(path), **kw)

    @property
    def scorer_names(self) -> List[str]:
        return list(self._scorers)

    def search(
        self,
        query: str,
        weights: ZoneWeights = DEFAULT_WEIGHTS,
        filters: Optional[Filters] = None,
        k: int = 10,
        scorer: str = "cosine",
        quality_weight: float = 0.0,
    ) -> SearchResponse:
        if scorer not in self._scorers:
            raise ValueError(f"Bilinmeyen skorlayıcı: {scorer}. Seçenekler: {self.scorer_names}")
        if not 0.0 <= quality_weight <= 1.0:
            raise ValueError("quality_weight 0 ile 1 arasında olmalıdır.")
        t0 = time.perf_counter()
        terms = self.pre(query)
        allowed = self.param_index.allowed(filters)

        if terms:
            cands = self.zone_index.candidates(terms)
            if allowed is not None:
                cands &= allowed
        else:
            # Boş metin sorgusu: yalnızca parametrik arama (filtrelere uyan ürünler, puana göre)
            cands = set(allowed) if allowed is not None else set()

        g = weights.normalized()
        scored = []
        if terms:
            zs_all = self._scorers[scorer].zone_scores(terms, cands)
            for d, zs in zs_all.items():
                wzs = weighted_zone_score(zs, g)
                if wzs <= 0:
                    continue
                prod = self.products[d]
                final = (1 - quality_weight) * wzs + quality_weight * (prod.rating / 5.0)
                scored.append((final, prod.rating, -d, d, zs))
        else:
            for d in cands:
                prod = self.products[d]
                scored.append((prod.rating / 5.0, prod.rating, -d, d, {}))

        top = heapq.nlargest(k, scored)
        gd = g.as_dict()
        results = [
            SearchResult(
                rank=i + 1,
                product=self.products[d],
                score=round(s, 6),
                zone_scores={z: round(v, 4) for z, v in zs.items()},
                contributions={z: round(gd[z] * v, 4) for z, v in zs.items()},
            )
            for i, (s, _, _, d, zs) in enumerate(top)
        ]
        return SearchResponse(
            query=query,
            terms=terms,
            results=results,
            total_matches=len(scored),
            elapsed_ms=(time.perf_counter() - t0) * 1000,
        )

    def ranked_ids(self, query: str, **kw) -> List[int]:
        return [r.product.product_id for r in self.search(query, **kw).results]
