"""
Sıralama fonksiyonları.

Weighted Zone Score (IIR 6.1.1):

    score(q, d) = Σ_z g_z · s_z(q, d)      g_z ≥ 0,  Σ g_z = 1,  s_z ∈ [0, 1]

s_z için üç tanım vardır:

    BooleanZoneScorer     s_z = 1, zone sorgunun BÜTÜN terimlerini içeriyorsa; yoksa 0 (kitaptaki tanım)
    FractionalZoneScorer  s_z = zone'da bulunan sorgu terimi / sorgu terimi sayısı
    CosineZoneScorer      s_z = cos(q, d_z), SMART lnc.ltc

Karşılaştırma için zone skoru üretmeyen üç referans yöntem:

    FlatTfIdfRanker       bütün alanlar tek metin, lnc.ltc kosinüs
    FlatBM25Ranker        bütün alanlar tek metin, Okapi BM25
    BM25FRanker           zone ağırlıklı BM25 (Robertson vd., 2004)
"""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections import Counter
from dataclasses import astuple, dataclass
from typing import Callable, Collection, Dict, List, Mapping, Optional, Sequence, Tuple, Type

from .catalog import ZONES
from .index import ZoneIndex, intersect, log_tf

ZoneScores = Tuple[float, ...]
Allowed = Optional[Collection[int]]        # None: filtre yok


@dataclass(frozen=True)
class ZoneWeights:
    """Zone ağırlıkları g. Varsayılan değerler proje tanımındaki ağırlıklardır."""

    title: float = 0.4
    brand: float = 0.3
    description: float = 0.2
    reviews: float = 0.1

    def __post_init__(self) -> None:
        values = astuple(self)
        if any(not math.isfinite(v) or v < 0 for v in values):
            raise ValueError("Zone ağırlıkları negatif veya sonsuz olamaz.")
        if sum(values) <= 0:
            raise ValueError("En az bir zone ağırlığı sıfırdan büyük olmalıdır.")

    def normalized(self) -> "ZoneWeights":
        """Toplamı 1 olacak şekilde ölçekler."""
        total = sum(astuple(self))
        return ZoneWeights(*(v / total for v in astuple(self)))

    def as_tuple(self) -> ZoneScores:
        return astuple(self)

    def __str__(self) -> str:
        return " / ".join(f"{v:.2f}" for v in astuple(self))


DEFAULT_WEIGHTS = ZoneWeights()


def weighted_zone_score(weights: ZoneWeights, scores: Sequence[float]) -> float:
    """Σ g_z · s_z. Ağırlıkların toplamı 1 olmalıdır (bkz. ZoneWeights.normalized)."""
    return sum(g * s for g, s in zip(weights.as_tuple(), scores))


class Ranker(ABC):
    """Bütün sıralayıcıların ortak arayüzü."""

    name: str
    label: str

    def __init__(self, index: ZoneIndex):
        self.index = index

    @abstractmethod
    def score(self, terms: Sequence[str], weights: ZoneWeights, allowed: Allowed = None) -> Dict[int, float]:
        """Sorguyla eşleşen (ve izin verilen) her doküman için skor."""


# ---------------------------------------------------------------- zone skorlayıcılar
class ZoneScorer(Ranker):
    """Weighted Zone Score ailesi. Alt sınıflar yalnızca s_z hesabını tanımlar."""

    @abstractmethod
    def zone_scores(self, terms: Sequence[str], allowed: Allowed = None) -> Dict[int, ZoneScores]:
        """Her aday doküman için (s_title, s_brand, s_description, s_reviews)."""

    def score(self, terms, weights, allowed=None):
        g = weights.normalized()
        totals = ((d, weighted_zone_score(g, s)) for d, s in self.zone_scores(terms, allowed).items())
        return {d: total for d, total in totals if total > 0}


class BooleanZoneScorer(ZoneScorer):
    """Kitaptaki ZONESCORE: sıralı gönderim listelerinin kesişimi, en kısa listeden başlayarak."""

    name, label = "boolean", "Boole WZS"

    def zone_scores(self, terms, allowed=None):
        lists = sorted((self.index.get(t) for t in set(terms)), key=len)
        if not lists or not lists[0]:
            return {}
        masked = [[(d, _zone_mask(tf)) for d, tf in plist] for plist in lists]
        result = masked[0]
        for other in masked[1:]:
            result = intersect(result, other)
        return {d: tuple(float(mask >> z & 1) for z in range(len(ZONES)))
                for d, mask in result if allowed is None or d in allowed}


class FractionalZoneScorer(ZoneScorer):
    """Boole tanımının kısmi eşleşmeye izin veren hali."""

    name, label = "fractional", "Kısmi WZS"

    def zone_scores(self, terms, allowed=None):
        unique = set(terms)
        hits: Dict[int, List[int]] = {}
        for term in unique:
            for doc, tf in self.index.get(term):
                if allowed is None or doc in allowed:
                    row = hits.setdefault(doc, [0] * len(ZONES))
                    for z, f in enumerate(tf):
                        row[z] += f > 0
        return {d: tuple(h / len(unique) for h in row) for d, row in hits.items()}


class CosineZoneScorer(ZoneScorer):
    """Zone başına kosinüs benzerliği, SMART lnc.ltc; terim terim (TAAT) hesap.

    Doküman zone'u lnc: (1 + log tf) / ||d_z||.  Sorgu ltc: (1 + log tf) · idf / ||q||.

    Sorgu vektörü bütün zone'larda aynıdır ve normuna BÜTÜN sorgu terimleri girer. "samsung
    telefon kılıfı" sorgusunda marka alanı yalnızca "samsung" ile eşleşir ve kısmi skor alır.
    `per_zone_idf=True` ise her zone kendi idf'ini kullanır; o zone'da hiç geçmeyen terimler
    normdan düştüğü için tek terimlik eşleşme bile s_z = 1 alır (E8'de karşılaştırılır).
    """

    name, label = "cosine", "Kosinüs WZS"

    def __init__(self, index: ZoneIndex, per_zone_idf: bool = False):
        super().__init__(index)
        self.per_zone_idf = per_zone_idf

    def query_vectors(self, terms: Sequence[str]) -> List[Dict[str, float]]:
        """Her zone için birim uzunlukta sorgu vektörü."""
        counts = Counter(terms)
        if not self.per_zone_idf:
            return [_ltc(counts, self.index.idf)] * len(ZONES)
        return [_ltc(counts, lambda t, z=z: self.index.zone_idf(t, z)) for z in range(len(ZONES))]

    def zone_scores(self, terms, allowed=None):
        vectors = self.query_vectors(terms)
        norms = self.index.zone_norm
        acc: Dict[int, List[float]] = {}
        for term in set(terms):
            q = [v.get(term, 0.0) for v in vectors]
            for doc, tf in self.index.get(term):
                if allowed is None or doc in allowed:
                    row = acc.setdefault(doc, [0.0] * len(ZONES))
                    for z, f in enumerate(tf):
                        if f:
                            row[z] += q[z] * log_tf(f) / norms[doc][z]
        return {d: tuple(row) for d, row in acc.items()}


# -------------------------------------------------------------- referans yöntemler
class FlatTfIdfRanker(Ranker):
    """Zone ayrımı yapmayan lnc.ltc kosinüs. Ağırlıkları yok sayar."""

    name, label = "flat_tfidf", "Düz TF-IDF"

    def score(self, terms, weights, allowed=None):
        q = _ltc(Counter(terms), self.index.idf)
        acc: Dict[int, float] = {}
        for term, weight in q.items():
            for doc, tf in self.index.get(term):
                if allowed is None or doc in allowed:
                    acc[doc] = acc.get(doc, 0.0) + weight * log_tf(sum(tf)) / self.index.doc_norm[doc]
        return acc


class BM25FRanker(Ranker):
    """BM25F: önce zone'lar ağırlıklı ve uzunluk düzeltilmiş tf'te birleşir, sonra doygunluk uygulanır.

        tf~ = Σ_z w_z · tf_z / (1 - b + b · len_z / avglen_z)
        score = Σ_t idf_t · tf~ · (k1 + 1) / (k1 + tf~)

    w_z = ℓ · g_z alınır; eşit ağırlıkta her zone'un katsayısı 1 olur ve k1 klasik ölçeğinde kalır.
    """

    name, label = "bm25f", "BM25F"

    def __init__(self, index: ZoneIndex, k1: float = 1.2, b: float = 0.75):
        super().__init__(index)
        if k1 < 0 or not 0 <= b <= 1:
            raise ValueError("BM25 için k1 ≥ 0 ve 0 ≤ b ≤ 1 olmalıdır.")
        self.k1, self.b = k1, b

    def _idf(self, term: str) -> float:
        df = self.index.df(term)
        return math.log(1 + (self.index.size - df + 0.5) / (df + 0.5))

    def _saturate(self, tf: float) -> float:
        return tf * (self.k1 + 1) / (self.k1 + tf) if tf else 0.0

    def score(self, terms, weights, allowed=None):
        w = [len(ZONES) * g for g in weights.normalized().as_tuple()]
        avg = self.index.avg_len
        acc: Dict[int, float] = {}
        for term in set(terms):
            idf = self._idf(term)
            for doc, tf in self.index.get(term):
                if allowed is None or doc in allowed:
                    length = self.index.zone_len[doc]
                    pseudo = sum(w[z] * f / (1 - self.b + self.b * length[z] / avg[z])
                                 for z, f in enumerate(tf) if f)
                    acc[doc] = acc.get(doc, 0.0) + idf * self._saturate(pseudo)
        return {d: s for d, s in acc.items() if s > 0}


class FlatBM25Ranker(BM25FRanker):
    """Bütün alanları tek metin sayan Okapi BM25. Ağırlıkları yok sayar."""

    name, label = "bm25", "Düz BM25"

    def score(self, terms, weights, allowed=None):
        avg = sum(self.index.avg_len)
        acc: Dict[int, float] = {}
        for term in set(terms):
            idf = self._idf(term)
            for doc, tf in self.index.get(term):
                if allowed is None or doc in allowed:
                    norm = 1 - self.b + self.b * sum(self.index.zone_len[doc]) / avg
                    acc[doc] = acc.get(doc, 0.0) + idf * self._saturate(sum(tf) / norm)
        return acc


RANKERS: Dict[str, Type[Ranker]] = {
    cls.name: cls for cls in (CosineZoneScorer, FractionalZoneScorer, BooleanZoneScorer,
                              BM25FRanker, FlatBM25Ranker, FlatTfIdfRanker)
}


def _zone_mask(tf: Sequence[int]) -> int:
    """Terimin geçtiği zone'ların bit maskesi: (1, 0, 2, 0) -> 0b0101."""
    return sum(1 << z for z, f in enumerate(tf) if f)


def _ltc(counts: Mapping[str, int], idf: Callable[[str], float]) -> Dict[str, float]:
    """Birim uzunlukta ltc sorgu vektörü.

    Terimlerin hepsi her üründe geçiyorsa bütün idf'ler 0 olur ("telefon" araması, yalnızca telefon
    satan katalog). O zaman sonuçsuz kalmamak için idf'siz (lnc) vektör kullanılır.
    """
    vector = {t: log_tf(tf) * idf(t) for t, tf in counts.items()}
    if not any(vector.values()):
        vector = {t: log_tf(tf) for t, tf in counts.items()}
    norm = math.sqrt(sum(v * v for v in vector.values()))
    return {t: v / norm for t, v in vector.items()}
