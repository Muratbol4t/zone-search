"""
Bilgi erişim metrikleri (IIR Bölüm 8), dereceli alaka ile.

Derece 2: istenen ürün, 1: kısmen uygun, 0: alakasız. İkili metriklerde (P, R, AP, RR) yalnızca
derece 2 alakalı sayılır; NDCG bütün dereceleri kullanır.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Sequence

Qrels = Mapping[int, int]
RELEVANT = 2


@dataclass(frozen=True)
class TestQuery:
    """Etiketli sorgu. intent: kullanıcının aradığı kategori ve marka (yalnızca analizde kullanılır)."""

    __test__ = False   # pytest bunu test sınıfı sanmasın

    qid: str
    text: str
    type: str
    qrels: Qrels
    intent: Mapping[str, str] = field(default_factory=dict)


def load_queries(path: str | Path) -> List[TestQuery]:
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    return [TestQuery(r["qid"], r["query"], r["type"], {int(d): g for d, g in r["qrels"].items()},
                      r.get("intent", {})) for r in rows]


def exponential_gain(grade: int) -> float:
    """2^derece - 1: tam alakalı ürün (3), kısmen uygun ürünün (1) üç katı değerlidir."""
    return 2.0 ** grade - 1


def precision_at_k(ranked: Sequence[int], qrels: Qrels, k: int) -> float:
    return sum(qrels.get(d, 0) >= RELEVANT for d in ranked[:k]) / k


def recall_at_k(ranked: Sequence[int], qrels: Qrels, k: int) -> float:
    total = sum(g >= RELEVANT for g in qrels.values())
    return sum(qrels.get(d, 0) >= RELEVANT for d in ranked[:k]) / total if total else 0.0


def average_precision(ranked: Sequence[int], qrels: Qrels, k: int) -> float:
    """AP@k; payda min(alakalı sayısı, k), böylece ideal liste 1 alır."""
    total = sum(g >= RELEVANT for g in qrels.values())
    hits, area = 0, 0.0
    for i, d in enumerate(ranked[:k], 1):
        if qrels.get(d, 0) >= RELEVANT:
            hits += 1
            area += hits / i
    return area / min(total, k) if total else 0.0


def reciprocal_rank(ranked: Sequence[int], qrels: Qrels) -> float:
    return next((1 / i for i, d in enumerate(ranked, 1) if qrels.get(d, 0) >= RELEVANT), 0.0)


def ndcg_at_k(ranked: Sequence[int], qrels: Qrels, k: int,
              gain: Callable[[int], float] = exponential_gain) -> float:
    """DCG@k / IDCG@k; DCG = Σ kazanç(derece_i) / log2(i + 1)."""
    def dcg(grades: Sequence[int]) -> float:
        return sum(gain(g) / math.log2(i + 1) for i, g in enumerate(grades[:k], 1))
    ideal = dcg(sorted(qrels.values(), reverse=True))
    return dcg([qrels.get(d, 0) for d in ranked]) / ideal if ideal else 0.0


def evaluate(ranked: Sequence[int], qrels: Qrels, k: int = 10) -> Dict[str, float]:
    """Tek sorgu için bütün metrikler."""
    return {
        "NDCG@10": ndcg_at_k(ranked, qrels, k),
        "MAP@10": average_precision(ranked, qrels, k),
        "P@5": precision_at_k(ranked, qrels, 5),
        "P@10": precision_at_k(ranked, qrels, k),
        "R@10": recall_at_k(ranked, qrels, k),
        "MRR": reciprocal_rank(ranked[:k], qrels),
    }


def mean_metrics(rows: Sequence[Mapping[str, float]]) -> Dict[str, float]:
    """Sorgular üzerinden ortalama (AP -> MAP, RR -> MRR)."""
    return {key: sum(r[key] for r in rows) / len(rows) for key in rows[0]} if rows else {}
