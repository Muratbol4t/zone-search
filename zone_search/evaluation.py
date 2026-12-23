"""
Bilgi erişim değerlendirme metrikleri (dereceli alakalılık: 0, 1, 2).

  P@k, R@k      : ilk k sonuçta alakalı belge oranı / kapsama oranı
  AP, MAP       : alakalı belgelerin bulunduğu sıralardaki P@k ortalaması
  RR, MRR       : ilk alakalı belgenin sırasının tersi
  DCG@k, NDCG@k : DCG = Σ (2^g - 1) / log2(i + 1),  NDCG = DCG / IDCG

`threshold` parametresi ikili metriklerde hangi derecenin "alakalı" sayılacağını belirler:
  threshold=2 -> yalnızca tam istenen ürün (katı), threshold=1 -> kısmen alakalı da sayılır.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Sequence

Qrels = Dict[int, int]


def load_queries(path: str | Path) -> List[dict]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    for q in data:
        q["qrels"] = {int(k): int(v) for k, v in q["qrels"].items()}
    return data


def precision_at_k(ranked: Sequence[int], qrels: Qrels, k: int, threshold: int = 2) -> float:
    if k <= 0:
        return 0.0
    return sum(1 for d in ranked[:k] if qrels.get(d, 0) >= threshold) / k


def recall_at_k(ranked: Sequence[int], qrels: Qrels, k: int, threshold: int = 2) -> float:
    total = sum(1 for g in qrels.values() if g >= threshold)
    if total == 0:
        return 0.0
    return sum(1 for d in ranked[:k] if qrels.get(d, 0) >= threshold) / total


def average_precision(ranked: Sequence[int], qrels: Qrels, threshold: int = 2, k: int | None = None) -> float:
    """AP@k. Payda: min(toplam alakalı, k) — kesik listelerde standart kullanım."""
    total = sum(1 for g in qrels.values() if g >= threshold)
    if total == 0:
        return 0.0
    lst = ranked if k is None else ranked[:k]
    hits, s = 0, 0.0
    for i, d in enumerate(lst, 1):
        if qrels.get(d, 0) >= threshold:
            hits += 1
            s += hits / i
    denom = total if k is None else min(total, k)
    return s / denom


def reciprocal_rank(ranked: Sequence[int], qrels: Qrels, threshold: int = 2) -> float:
    for i, d in enumerate(ranked, 1):
        if qrels.get(d, 0) >= threshold:
            return 1.0 / i
    return 0.0


def dcg_at_k(gains: Sequence[int], k: int) -> float:
    return sum((2 ** g - 1) / math.log2(i + 1) for i, g in enumerate(gains[:k], 1))


def ndcg_at_k(ranked: Sequence[int], qrels: Qrels, k: int = 10) -> float:
    gains = [qrels.get(d, 0) for d in ranked]
    ideal = sorted(qrels.values(), reverse=True)
    idcg = dcg_at_k(ideal, k)
    return dcg_at_k(gains, k) / idcg if idcg else 0.0


def evaluate_run(ranked: Sequence[int], qrels: Qrels, k: int = 10) -> Dict[str, float]:
    """Tek sorgu için tüm metrikler."""
    return {
        "P@1": precision_at_k(ranked, qrels, 1),
        "P@5": precision_at_k(ranked, qrels, 5),
        "P@10": precision_at_k(ranked, qrels, 10),
        "P@10(≥1)": precision_at_k(ranked, qrels, 10, threshold=1),
        "R@10": recall_at_k(ranked, qrels, 10),
        "AP@10": average_precision(ranked, qrels, k=k),
        "RR": reciprocal_rank(ranked, qrels),
        "NDCG@10": ndcg_at_k(ranked, qrels, k),
    }


def mean_metrics(per_query: List[Dict[str, float]]) -> Dict[str, float]:
    if not per_query:
        return {}
    keys = per_query[0].keys()
    out = {k: sum(m[k] for m in per_query) / len(per_query) for k in keys}
    # MAP ve MRR, AP ve RR'nin sorgular üzerinden ortalamasıdır
    out["MAP@10"] = out.pop("AP@10")
    out["MRR"] = out.pop("RR")
    return out
