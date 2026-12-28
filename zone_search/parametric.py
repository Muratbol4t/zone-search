"""
Parametrik indeks ve filtreler (IIR 6.1).

Fiyat ve puan sıralı dizilerde tutulur; aralık sorgusu ikili aramayla O(log N + sonuç) sürer.
Kategori ve marka ayrık değerlerdir; değer -> doküman kümesi eşlemesiyle bulunur.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Collection, Dict, Iterable, List, Optional, Set, Tuple

from .catalog import Product


@dataclass(frozen=True)
class Filters:
    """Parametrik kısıtlar. None / boş demet: kısıt yok."""

    price_min: Optional[float] = None
    price_max: Optional[float] = None
    min_rating: Optional[float] = None
    categories: Tuple[str, ...] = ()
    brands: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for value in (self.price_min, self.price_max):
            if value is not None and value < 0:
                raise ValueError("Fiyat negatif olamaz.")
        if self.price_min is not None and self.price_max is not None and self.price_min > self.price_max:
            raise ValueError(f"En düşük fiyat ({self.price_min:g}) en yüksek fiyattan ({self.price_max:g}) büyük.")
        if self.min_rating is not None and not 0 <= self.min_rating <= 5:
            raise ValueError("En düşük puan 0-5 arasında olmalıdır.")

    def __bool__(self) -> bool:
        return self != Filters()

    def merge(self, other: "Filters") -> "Filters":
        """İki filtreyi VE ile birleştirir: sayısal sınırlarda daha dar olan geçerlidir."""
        def pick(fn, a, b):
            values = [v for v in (a, b) if v is not None]
            return fn(values) if values else None
        return Filters(
            price_min=pick(max, self.price_min, other.price_min),
            price_max=pick(min, self.price_max, other.price_max),
            min_rating=pick(max, self.min_rating, other.min_rating),
            categories=self.categories or other.categories,
            brands=self.brands or other.brands,
        )

    def describe(self) -> str:
        parts = []
        if self.price_min is not None:
            parts.append(f"fiyat ≥ {_tl(self.price_min)}")
        if self.price_max is not None:
            parts.append(f"fiyat ≤ {_tl(self.price_max)}")
        if self.min_rating is not None:
            parts.append(f"puan ≥ {self.min_rating:g}")
        if self.categories:
            parts.append("kategori: " + ", ".join(self.categories))
        if self.brands:
            parts.append("marka: " + ", ".join(self.brands))
        return " · ".join(parts) or "yok"


def _tl(value: float) -> str:
    return f"{value:,.0f} TL".replace(",", ".")


class _RangeIndex:
    """Tek bir sayısal alan için sıralı (değer, doküman) dizisi."""

    def __init__(self, pairs: Iterable[Tuple[float, int]]):
        ordered = sorted(pairs)
        self.values = [v for v, _ in ordered]
        self.ids = [d for _, d in ordered]

    def between(self, low: Optional[float], high: Optional[float]) -> Set[int]:
        start = 0 if low is None else bisect_left(self.values, low)
        stop = len(self.values) if high is None else bisect_right(self.values, high)
        return set(self.ids[start:stop])


class ParametricIndex:
    """Fiyat, puan, kategori ve marka üzerinde kesin (metin dışı) arama."""

    def __init__(self, products: Collection[Product]):
        self._price = _RangeIndex((p.price, p.product_id) for p in products)
        self._rating = _RangeIndex((p.rating, p.product_id) for p in products)
        self._category: Dict[str, Set[int]] = defaultdict(set)
        self._brand: Dict[str, Set[int]] = defaultdict(set)
        for p in products:
            self._category[p.category].add(p.product_id)
            self._brand[p.brand].add(p.product_id)

    @property
    def categories(self) -> List[str]:
        return sorted(self._category)

    @property
    def brands(self) -> List[str]:
        return sorted(self._brand)

    @property
    def price_bounds(self) -> Tuple[float, float]:
        values = self._price.values
        return (values[0], values[-1]) if values else (0.0, 0.0)

    def select(self, filters: Optional[Filters]) -> Optional[Set[int]]:
        """Filtreleri sağlayan dokümanlar; filtre yoksa None (kısıtlama yok)."""
        if not filters:
            return None
        sets: List[Set[int]] = []
        if filters.price_min is not None or filters.price_max is not None:
            sets.append(self._price.between(filters.price_min, filters.price_max))
        if filters.min_rating is not None:
            sets.append(self._rating.between(filters.min_rating, None))
        if filters.categories:
            sets.append(set().union(*(self._category.get(c, set()) for c in filters.categories)))
        if filters.brands:
            sets.append(set().union(*(self._brand.get(b, set()) for b in filters.brands)))
        # En küçük kümeden başlamak ara sonucu küçük tutar (IIR 1.3)
        sets.sort(key=len)
        return set.intersection(*sets)

    def facets(self, doc_ids: Collection[int]) -> Dict[str, List[Tuple[str, int]]]:
        """Bir sonuç kümesinin kategori ve marka dağılımı, büyükten küçüğe."""
        def count(groups: Dict[str, Set[int]]) -> List[Tuple[str, int]]:
            counts = Counter({name: len(ids.intersection(doc_ids)) for name, ids in groups.items()})
            return [(name, n) for name, n in counts.most_common() if n]
        return {"category": count(self._category), "brand": count(self._brand)}
