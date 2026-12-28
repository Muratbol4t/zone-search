"""
Bölgesel (zone) ters dizin.

IIR 6.1 iki tasarım verir: her zone için ayrı sözlük (samsung.title, samsung.brand ...) veya
zone'u gönderim listesine kodlamak. Burada ikincisi kullanılır:

    samsung -> [ (doküman 1, tf = (1, 1, 2, 0)), (doküman 7, tf = (0, 0, 0, 1)), ... ]
                               başlık,marka,açıklama,yorum

Sözlük tek kalır ve bir terimin bütün zone'lardaki geçişleri tek taramada okunur.
Gönderim listeleri doküman numarasına göre sıralıdır; böylece kesişim O(x + y) sürer.
"""
from __future__ import annotations

import gzip
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple

from .catalog import ZONES, Product
from .preprocessing import Preprocessor

TermFreqs = Tuple[int, ...]           # her zone için bir tf değeri
FORMAT_VERSION = 1


def log_tf(tf: int) -> float:
    """Logaritmik terim frekansı: 1 + log10(tf), tf = 0 ise 0."""
    return 1.0 + math.log10(tf) if tf > 0 else 0.0


@dataclass
class PostingsList:
    """Bir terimin gönderim listesi. doc_ids artan sıradadır, tfs[i] doc_ids[i]'ye aittir."""

    doc_ids: List[int] = field(default_factory=list)
    tfs: List[TermFreqs] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.doc_ids)

    def __iter__(self):
        return zip(self.doc_ids, self.tfs)


def intersect(a: Sequence[Tuple[int, int]], b: Sequence[Tuple[int, int]]) -> List[Tuple[int, int]]:
    """İki sıralı (doküman, zone maskesi) listesinin kesişimi; iki işaretçi, O(x + y).

    Maske, terimin geçtiği zone'ların bitleridir. Maskelerin VE'si her iki terimi birden
    içeren zone'ları verir; hiçbir zone kalmazsa doküman elenir.
    """
    out, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        if a[i][0] == b[j][0]:
            mask = a[i][1] & b[j][1]
            if mask:
                out.append((a[i][0], mask))
            i += 1
            j += 1
        elif a[i][0] < b[j][0]:
            i += 1
        else:
            j += 1
    return out


class ZoneIndex:
    """Ürünlerden kurulan, diske yazılıp geri okunabilen zone kodlu ters dizin."""

    def __init__(self, preprocessor: Preprocessor | None = None):
        self.preprocessor = preprocessor or Preprocessor()
        self.zones = ZONES
        self.postings: Dict[str, PostingsList] = {}
        self.zone_df: List[Counter] = [Counter() for _ in ZONES]   # zone -> terim -> df
        self.zone_len: Dict[int, TermFreqs] = {}                   # doküman -> zone uzunlukları
        self.zone_norm: Dict[int, Tuple[float, ...]] = {}          # doküman -> zone başına lnc normu
        self.doc_norm: Dict[int, float] = {}                       # doküman -> tüm metnin lnc normu
        self.avg_len: Tuple[float, ...] = (0.0,) * len(ZONES)

    # ------------------------------------------------------------- kurma
    @classmethod
    def build(cls, products: Iterable[Product], preprocessor: Preprocessor | None = None) -> "ZoneIndex":
        index = cls(preprocessor)
        shared: Dict[TermFreqs, TermFreqs] = {}   # eşit tf demetleri bellekte bir kez tutulur
        postings: Dict[str, PostingsList] = defaultdict(PostingsList)
        for product in sorted(products, key=lambda p: p.product_id):
            counts: Dict[str, List[int]] = {}
            for z, zone in enumerate(ZONES):
                for term in index.preprocessor(product.zone_text(zone)):
                    counts.setdefault(term, [0] * len(ZONES))[z] += 1
            for term, tf in counts.items():
                key = tuple(tf)
                plist = postings[term]
                plist.doc_ids.append(product.product_id)
                plist.tfs.append(shared.setdefault(key, key))
            index.zone_len[product.product_id] = tuple(
                sum(tf[z] for tf in counts.values()) for z in range(len(ZONES)))
        index.postings = dict(postings)
        index._finalize()
        return index

    def _finalize(self) -> None:
        """Gönderim listelerinden df, norm ve ortalama uzunlukları hesaplar."""
        n_zones = range(len(ZONES))
        squares: Dict[int, List[float]] = {d: [0.0] * len(ZONES) for d in self.zone_len}
        flat: Dict[int, float] = dict.fromkeys(self.zone_len, 0.0)
        for term, plist in self.postings.items():
            for doc, tf in plist:
                for z in n_zones:
                    if tf[z]:
                        self.zone_df[z][term] += 1
                        squares[doc][z] += log_tf(tf[z]) ** 2
                flat[doc] += log_tf(sum(tf)) ** 2
        self.zone_norm = {d: tuple(math.sqrt(s) or 1.0 for s in sq) for d, sq in squares.items()}
        self.doc_norm = {d: math.sqrt(s) or 1.0 for d, s in flat.items()}
        n = max(1, len(self.zone_len))
        self.avg_len = tuple(sum(ln[z] for ln in self.zone_len.values()) / n or 1.0 for z in n_zones)

    # -------------------------------------------------------------- okuma
    @property
    def size(self) -> int:
        """Koleksiyondaki doküman sayısı (N)."""
        return len(self.zone_len)

    def get(self, term: str) -> PostingsList:
        return self.postings.get(term) or PostingsList()

    def df(self, term: str) -> int:
        """Terimi herhangi bir zone'da içeren doküman sayısı."""
        return len(self.get(term))

    def idf(self, term: str) -> float:
        """log10(N / df); terim koleksiyonda yoksa 0."""
        df = self.df(term)
        return math.log10(self.size / df) if df else 0.0

    def zone_idf(self, term: str, zone: int) -> float:
        """Yalnızca tek bir zone'un df değeriyle hesaplanan idf (E8 ablasyonunda kullanılır)."""
        df = self.zone_df[zone][term]
        return math.log10(self.size / df) if df else 0.0

    def stats(self) -> Dict[str, object]:
        return {
            "ürün": self.size,
            "sözlük": len(self.postings),
            "gönderim": sum(len(p) for p in self.postings.values()),
            "zone_kaydı": sum(sum(df.values()) for df in self.zone_df),
            "zone_sözlüğü": {z: len(self.zone_df[i]) for i, z in enumerate(ZONES)},
            "zone_ort_uzunluk": {z: round(self.avg_len[i], 2) for i, z in enumerate(ZONES)},
        }

    # --------------------------------------------------------------- disk
    def save(self, path: str | Path) -> None:
        """İndeksi sıkıştırılmış JSON olarak yazar. Doküman numaraları fark (gap) olarak saklanır."""
        payload = {
            "version": FORMAT_VERSION,
            "zones": ZONES,
            "preprocessor": self.preprocessor.config,
            "zone_len": {str(d): ln for d, ln in self.zone_len.items()},
            "postings": {t: [_gaps(p.doc_ids), p.tfs] for t, p in self.postings.items()},
        }
        with gzip.open(path, "wt", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))

    @classmethod
    def load(cls, path: str | Path) -> "ZoneIndex":
        with gzip.open(path, "rt", encoding="utf-8") as f:
            payload = json.load(f)
        if payload.get("version") != FORMAT_VERSION or tuple(payload.get("zones", ())) != ZONES:
            raise ValueError("İndeks dosyası bu sürümle uyumlu değil; yeniden oluşturun.")
        index = cls(Preprocessor(**payload["preprocessor"]))
        index.zone_len = {int(d): tuple(ln) for d, ln in payload["zone_len"].items()}
        index.postings = {t: PostingsList(_ungaps(gaps), [tuple(tf) for tf in tfs])
                          for t, (gaps, tfs) in payload["postings"].items()}
        index._finalize()
        return index


def _gaps(ids: Sequence[int]) -> List[int]:
    return [b - a for a, b in zip([0, *ids], ids)]


def _ungaps(gaps: Sequence[int]) -> List[int]:
    out, current = [], 0
    for gap in gaps:
        current += gap
        out.append(current)
    return out
