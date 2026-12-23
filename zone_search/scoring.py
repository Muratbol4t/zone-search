"""
Weighted Zone Score (Ağırlıklı Bölge Skoru) ve varyantları.

Tanım (IIR, Bölüm 6.1.1):
    score(q, d) = Σ_{i=1..ℓ} g_i · s_i(q, d),     g_i ∈ [0, 1],   Σ g_i = 1
    g_i : i. zone'un ağırlığı (Başlık 0.4, Marka 0.3, Açıklama 0.2, Yorum 0.1)
    s_i : sorgu ile i. zone arasındaki eşleşme skoru, s_i ∈ [0, 1]

Üç farklı s_i tanımı uygulanmıştır:
  1. BinaryZoneScorer      : s_i = 1 eğer sorgunun TÜM terimleri zone'da varsa, aksi halde 0
                             (IIR'deki klasik Boole tanımı, ZONESCORE algoritması)
  2. FractionalZoneScorer  : s_i = (zone'da bulunan sorgu terimi sayısı) / (sorgu terimi sayısı)
                             (Boole tanımının kısmi eşleşmeye izin veren yumuşatılmış hali)
  3. CosineZoneScorer      : s_i = cos(q, zone_i(d)) — SMART lnc.ltc ağırlıklandırması,
                             zone'a özgü IDF ile. Terim frekansı ve nadirliği hesaba katılır.
Hepsinde s_i ∈ [0,1] olduğundan toplam skor da [0,1] aralığındadır.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Sequence

from .catalog import ZONES
from .zone_index import ZoneIndex


@dataclass(frozen=True)
class ZoneWeights:
    title: float = 0.4
    brand: float = 0.3
    description: float = 0.2
    reviews: float = 0.1

    def __post_init__(self):
        vals = self.as_dict().values()
        if any(v < 0 for v in vals):
            raise ValueError("Zone ağırlıkları negatif olamaz.")
        if sum(vals) <= 0:
            raise ValueError("En az bir zone ağırlığı pozitif olmalıdır.")

    def as_dict(self) -> Dict[str, float]:
        return {"title": self.title, "brand": self.brand,
                "description": self.description, "reviews": self.reviews}

    def normalized(self) -> "ZoneWeights":
        """Σ g_i = 1 olacak şekilde ölçekler."""
        s = sum(self.as_dict().values())
        return ZoneWeights(**{k: v / s for k, v in self.as_dict().items()})

    @classmethod
    def from_seq(cls, seq: Sequence[float]) -> "ZoneWeights":
        return cls(*seq)

    def label(self) -> str:
        d = self.as_dict()
        return "T{:.2f}/B{:.2f}/D{:.2f}/R{:.2f}".format(d["title"], d["brand"], d["description"], d["reviews"])


DEFAULT_WEIGHTS = ZoneWeights()  # Hocanın verdiği ağırlıklar: 0.4 / 0.3 / 0.2 / 0.1


class ZoneScorer:
    """Temel sınıf: her aday belge için zone başına s_i(q,d) değerlerini döndürür."""
    name = "base"

    def __init__(self, index: ZoneIndex):
        self.index = index

    def zone_scores(self, q_terms: List[str], doc_ids) -> Dict[int, Dict[str, float]]:
        raise NotImplementedError


class BinaryZoneScorer(ZoneScorer):
    name = "binary"

    def zone_scores(self, q_terms, doc_ids):
        uniq = set(q_terms)
        out: Dict[int, Dict[str, float]] = {}
        for d in doc_ids:
            s = {}
            for z in self.index.zones:
                s[z] = 1.0 if all(z in self.index.get_postings(t).get(d, {}) for t in uniq) else 0.0
            out[d] = s
        return out


class FractionalZoneScorer(ZoneScorer):
    name = "fractional"

    def zone_scores(self, q_terms, doc_ids):
        uniq = set(q_terms)
        n = len(uniq) or 1
        out = {}
        for d in doc_ids:
            hits = {z: 0 for z in self.index.zones}
            for t in uniq:
                for z in self.index.get_postings(t).get(d, {}):
                    hits[z] += 1
            out[d] = {z: hits[z] / n for z in self.index.zones}
        return out


class CosineZoneScorer(ZoneScorer):
    """lnc.ltc: belge zone'u -> (1+log tf) / norm ;  sorgu -> (1+log tf)·idf_zone / norm."""
    name = "cosine"

    def zone_scores(self, q_terms, doc_ids):
        q_tf = Counter(q_terms)
        # Her zone için sorgu vektörü (ltc), zone'a özgü idf ile
        q_vec: Dict[str, Dict[str, float]] = {}
        for z in self.index.zones:
            w = {t: (1 + math.log10(tf)) * self.index.idf(t, z) for t, tf in q_tf.items()}
            norm = math.sqrt(sum(v * v for v in w.values()))
            q_vec[z] = {t: v / norm for t, v in w.items()} if norm else {}
        out = {}
        for d in doc_ids:
            s = {z: 0.0 for z in self.index.zones}
            for t in q_tf:
                for z, tf in self.index.get_postings(t).get(d, {}).items():
                    qw = q_vec[z].get(t, 0.0)
                    if qw:
                        s[z] += qw * (1 + math.log10(tf)) / self.index.zone_norm[z][d]
            out[d] = s
        return out


SCORERS = {cls.name: cls for cls in (BinaryZoneScorer, FractionalZoneScorer, CosineZoneScorer)}


def weighted_zone_score(zone_scores: Dict[str, float], weights: ZoneWeights) -> float:
    """score = Σ g_i · s_i"""
    g = weights.normalized().as_dict()
    return sum(g[z] * zone_scores.get(z, 0.0) for z in ZONES)
