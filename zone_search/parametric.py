"""
Parametrik indeks: fiyat aralığı, kategori ve minimum puan filtreleri.

IIR Bölüm 6.1: Parametrik alanlar (tarih, fiyat, puan) serbest metin değil, sıralanabilir
değerlerdir. Aralık sorguları için değerler sıralı tutulur ve ikili arama (bisect, O(log N))
ile aday küme bulunur. Kategori gibi ayrık alanlar için doğrudan eşleme (hash) kullanılır.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from .catalog import Product


@dataclass(frozen=True)
class Filters:
    price_min: Optional[float] = None
    price_max: Optional[float] = None
    categories: Optional[Tuple[str, ...]] = None
    min_rating: Optional[float] = None

    def is_empty(self) -> bool:
        return (self.price_min is None and self.price_max is None
                and not self.categories and self.min_rating is None)

    def __post_init__(self):
        if self.price_min is not None and self.price_max is not None and self.price_min > self.price_max:
            raise ValueError("price_min, price_max değerinden büyük olamaz.")
        if self.min_rating is not None and not 0 <= self.min_rating <= 5:
            raise ValueError("min_rating 0-5 arasında olmalıdır.")


class _SortedField:
    def __init__(self, pairs: List[Tuple[float, int]]):
        pairs.sort()
        self.values = [v for v, _ in pairs]
        self.ids = [i for _, i in pairs]

    def range(self, lo: Optional[float], hi: Optional[float]) -> Set[int]:
        i = 0 if lo is None else bisect_left(self.values, lo)
        j = len(self.values) if hi is None else bisect_right(self.values, hi)
        return set(self.ids[i:j])


class ParametricIndex:
    def __init__(self):
        self._price: Optional[_SortedField] = None
        self._rating: Optional[_SortedField] = None
        self._category: Dict[str, Set[int]] = defaultdict(set)
        self._all: Set[int] = set()

    def build(self, products: Iterable[Product]) -> "ParametricIndex":
        price, rating = [], []
        for p in products:
            price.append((p.price, p.product_id))
            rating.append((p.rating, p.product_id))
            self._category[p.category].add(p.product_id)
            self._all.add(p.product_id)
        self._price = _SortedField(price)
        self._rating = _SortedField(rating)
        return self

    @property
    def categories(self) -> List[str]:
        return sorted(self._category)

    @property
    def price_bounds(self) -> Tuple[float, float]:
        return self._price.values[0], self._price.values[-1]

    def allowed(self, filters: Optional[Filters]) -> Optional[Set[int]]:
        """Filtreleri sağlayan belge kümesi. Filtre yoksa None (= kısıtlama yok)."""
        if filters is None or filters.is_empty():
            return None
        sets: List[Set[int]] = []
        if filters.price_min is not None or filters.price_max is not None:
            sets.append(self._price.range(filters.price_min, filters.price_max))
        if filters.min_rating is not None:
            sets.append(self._rating.range(filters.min_rating, None))
        if filters.categories:
            cat: Set[int] = set()
            for c in filters.categories:
                cat |= self._category.get(c, set())
            sets.append(cat)
        sets.sort(key=len)  # küçük kümeden başlayarak kesişim (IIR: işlem sırası optimizasyonu)
        out = sets[0].copy()
        for s in sets[1:]:
            out &= s
            if not out:
                break
        return out
