"""
Bölgesel İndeksleme (Zone Indexing).

Manning, Raghavan & Schütze (IIR, Bölüm 6.1) iki tasarım önerir:
  (a) Her zone için ayrı sözlük:   title.samsung -> [1, 4, 9], brand.samsung -> [1, 4]
  (b) Zone'ları gönderim listesine (postings) kodlamak:
        samsung -> 1:{title:1, brand:1}  4:{title:1, brand:1}  9:{title:1}
Bu projede (b) yaklaşımı kullanılır: sözlük boyutu küçük kalır ve Weighted Zone Score
tek bir postings taramasıyla hesaplanır. Zone başına belge frekansı (df) ayrıca tutulur.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Dict, Iterable, List, Sequence

from .catalog import ZONES, Product
from .preprocessing import Preprocessor


class ZoneIndex:
    def __init__(self, preprocessor: Preprocessor | None = None, zones: Sequence[str] = ZONES):
        self.pre = preprocessor or Preprocessor()
        self.zones = tuple(zones)
        # term -> {doc_id -> {zone -> tf}}
        self.postings: Dict[str, Dict[int, Dict[str, int]]] = defaultdict(dict)
        # zone -> term -> df
        self.zone_df: Dict[str, Counter] = {z: Counter() for z in self.zones}
        # zone -> doc_id -> token sayısı
        self.zone_len: Dict[str, Dict[int, int]] = {z: {} for z in self.zones}
        # zone -> doc_id -> lnc L2 normu (kosinüs skorlayıcı için önceden hesaplanır)
        self.zone_norm: Dict[str, Dict[int, float]] = {z: {} for z in self.zones}
        self.doc_ids: List[int] = []

    # ------------------------------------------------------------------ inşa
    def build(self, products: Iterable[Product]) -> "ZoneIndex":
        for p in products:
            self.add(p)
        return self

    def add(self, product: Product) -> None:
        doc_id = product.product_id
        self.doc_ids.append(doc_id)
        for zone in self.zones:
            tokens = self.pre(product.zone_text(zone))
            counts = Counter(tokens)
            self.zone_len[zone][doc_id] = len(tokens)
            # lnc: (1 + log10 tf), idf yok, L2 normalize
            self.zone_norm[zone][doc_id] = math.sqrt(
                sum((1 + math.log10(tf)) ** 2 for tf in counts.values())
            ) or 1.0
            for term, tf in counts.items():
                self.postings[term].setdefault(doc_id, {})[zone] = tf
                self.zone_df[zone][term] += 1

    # ------------------------------------------------------------- sorgulama
    @property
    def N(self) -> int:
        return len(self.doc_ids)

    def idf(self, term: str, zone: str | None = None) -> float:
        """log10(N / df). zone verilirse zone'a özgü df kullanılır."""
        if zone is None:
            df = len(self.postings.get(term, {}))
        else:
            df = self.zone_df[zone].get(term, 0)
        return math.log10(self.N / df) if df else 0.0

    def get_postings(self, term: str) -> Dict[int, Dict[str, int]]:
        return self.postings.get(term, {})

    def candidates(self, terms: Iterable[str]) -> set:
        """Sorgu terimlerinden en az birini herhangi bir zone'da içeren belgeler (OR)."""
        out: set = set()
        for t in terms:
            out.update(self.postings.get(t, {}).keys())
        return out

    def stats(self) -> dict:
        n_postings = sum(len(v) for v in self.postings.values())
        n_zone_postings = sum(len(z) for v in self.postings.values() for z in v.values())
        return {
            "documents": self.N,
            "vocabulary": len(self.postings),
            "postings": n_postings,
            "zone_entries": n_zone_postings,
            "vocabulary_per_zone": {z: len(self.zone_df[z]) for z in self.zones},
            "avg_len_per_zone": {
                z: round(sum(self.zone_len[z].values()) / max(1, self.N), 2) for z in self.zones
            },
        }
