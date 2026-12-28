"""Eşleştirilmiş istatistiksel karşılaştırma: Wilcoxon, t-testi, bootstrap ve Holm düzeltmesi."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Sequence, Tuple

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class PairedTest:
    """Aynı sorgulardaki iki sistemin farkı (a - b)."""

    mean_diff: float
    ci: Tuple[float, float]      # farkın %95 bootstrap güven aralığı
    wins: int
    losses: int
    t_p: float
    wilcoxon_p: float


def bootstrap_ci(values: Sequence[float], n_boot: int = 10_000, seed: int = 0) -> Tuple[float, float]:
    """Ortalamanın %95 yüzdelik bootstrap aralığı. Örnekleme birimi SORGUDUR."""
    values = np.asarray(values, float)
    picks = np.random.default_rng(seed).integers(0, len(values), size=(n_boot, len(values)))
    low, high = np.percentile(values[picks].mean(axis=1), [2.5, 97.5])
    return float(low), float(high)


def compare(a: Sequence[float], b: Sequence[float]) -> PairedTest:
    diff = np.round(np.asarray(a, float) - np.asarray(b, float), 12)
    if not diff.any():
        return PairedTest(0.0, (0.0, 0.0), 0, 0, 1.0, 1.0)
    return PairedTest(float(diff.mean()), bootstrap_ci(diff), int((diff > 0).sum()), int((diff < 0).sum()),
                      float(stats.ttest_1samp(diff, 0).pvalue), float(stats.wilcoxon(diff).pvalue))


def holm(p_values: Sequence[float]) -> List[float]:
    """Holm-Bonferroni ile düzeltilmiş p değerleri (çoklu karşılaştırma)."""
    m, adjusted, running = len(p_values), [0.0] * len(p_values), 0.0
    for rank, i in enumerate(sorted(range(m), key=lambda i: p_values[i])):
        running = max(running, (m - rank) * p_values[i])
        adjusted[i] = min(1.0, running)
    return adjusted
