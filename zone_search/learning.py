"""
Zone ağırlıklarını etiketli örneklerden öğrenme (IIR 6.1.2-6.1.3).

    noktasal : Σ (r - Σ_z g_z s_z)²  hatasını g ≥ 0, Σ g = 1 altında en küçükler
    listesel : simpleks ızgarasında bir sıralama metriğini doğrudan en büyükler
"""
from __future__ import annotations

import itertools
from typing import Callable, Iterator, Sequence

import numpy as np
from scipy.optimize import minimize

from .catalog import ZONES
from .scoring import ZoneWeights


def two_zone_optimum(n10r: int, n10n: int, n01r: int, n01n: int) -> float:
    """İki zone'lu Boole durumunun kapalı çözümü (IIR 6.1.3): g = (n10r + n01n) / (toplam).

    n10r: yalnızca 1. zone eşleşmiş ve alakalı örnek sayısı; n01n: yalnızca 2. zone, alakasız ...
    """
    total = n10r + n10n + n01r + n01n
    if total == 0:
        raise ValueError("Zone'ları ayırt eden örnek yok; ağırlık öğrenilemez.")
    return (n10r + n01n) / total


def fit_least_squares(zone_scores: np.ndarray, relevance: np.ndarray) -> np.ndarray:
    """Simpleks kısıtlı en küçük kareler; satırlar (sorgu, doküman) örnekleridir."""
    s, r = np.asarray(zone_scores, float), np.asarray(relevance, float)
    n = s.shape[1]
    gram, moment = s.T @ s / len(s), s.T @ r / len(s)
    result = minimize(
        fun=lambda g: g @ gram @ g - 2 * moment @ g,
        jac=lambda g: 2 * (gram @ g - moment),
        x0=np.full(n, 1 / n), method="SLSQP", bounds=[(0, 1)] * n,
        constraints={"type": "eq", "fun": lambda g: g.sum() - 1, "jac": lambda g: np.ones(n)},
        options={"ftol": 1e-12, "maxiter": 500},
    )
    if not result.success:
        raise RuntimeError(f"En küçük kareler yakınsamadı: {result.message}")
    return np.clip(result.x, 0, 1)


def simplex_grid(step: float = 0.1, n: int = len(ZONES)) -> Iterator[tuple]:
    """Toplamı 1 olan bütün ağırlık vektörleri (adım 0.1 ve 4 zone için 286 nokta)."""
    m = round(1 / step)
    for head in itertools.product(range(m + 1), repeat=n - 1):
        if sum(head) <= m:
            yield tuple(round(v / m, 10) for v in (*head, m - sum(head)))


def grid_search(objective: Callable[[ZoneWeights], float], step: float = 0.1) -> ZoneWeights:
    """Amaç fonksiyonunu en büyük yapan ızgara noktası."""
    return max((ZoneWeights(*g) for g in simplex_grid(step)), key=objective)


__all__: Sequence[str] = ("two_zone_optimum", "fit_least_squares", "simplex_grid", "grid_search")
