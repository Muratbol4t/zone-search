"""
Tahmini tıklama oranı (CTR) modelleri.

Gerçek kullanıcı tıklama logu olmadığı için literatürdeki standart tıklama modelleriyle
"tahmini" CTR hesaplanır. Her model, sonuç listesindeki alakalılık derecelerini (0/1/2)
kullanır.

1) Position-Based Model (PBM)   — Craswell vd. (2008), Chuklin vd. (2015)
   P(tık | sıra i) = θ_i · α(g_i)
     θ_i  : kullanıcının i. sıraya bakma (inceleme) olasılığı = 1 / i^η   (konum yanlılığı)
     α(g) : ürün görülürse tıklanma olasılığı (çekicilik), alakalılık derecesine bağlı
   Beklenen CTR@k = 1 - Π_{i≤k} (1 - θ_i·α_i)   (en az bir tıklama olasılığı)
   Beklenen tıklama sayısı = Σ θ_i·α_i

2) Cascade Model — Craswell vd. (2008)
   Kullanıcı listeyi yukarıdan aşağı okur; i. ürüne α(g_i) olasılıkla tıklar.
   Tıkladıktan sonra s(g_i) olasılıkla tatmin olup aramayı bırakır.
   Bu modelden ERR (Expected Reciprocal Rank, Chapelle vd. 2009) türetilir.

3) Monte Carlo simülasyonu: Cascade modelle N sanal kullanıcı oturumu simüle edilir,
   gözlenen CTR ve %95 güven aralığı (bootstrap) raporlanır.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Sequence

DEFAULT_ATTRACTIVENESS = {0: 0.05, 1: 0.30, 2: 0.90}
DEFAULT_SATISFACTION = {0: 0.00, 1: 0.30, 2: 0.85}


@dataclass
class ClickModelParams:
    eta: float = 1.0                                   # konum yanlılığı üssü
    attractiveness: Dict[int, float] = field(default_factory=lambda: dict(DEFAULT_ATTRACTIVENESS))
    satisfaction: Dict[int, float] = field(default_factory=lambda: dict(DEFAULT_SATISFACTION))

    def theta(self, i: int) -> float:
        return 1.0 / (i ** self.eta)


def pbm_expected_ctr(grades: Sequence[int], p: ClickModelParams = ClickModelParams(), k: int = 10) -> float:
    no_click = 1.0
    for i, g in enumerate(grades[:k], 1):
        no_click *= 1 - p.theta(i) * p.attractiveness.get(g, 0.0)
    return 1 - no_click


def pbm_expected_clicks(grades: Sequence[int], p: ClickModelParams = ClickModelParams(), k: int = 10) -> float:
    return sum(p.theta(i) * p.attractiveness.get(g, 0.0) for i, g in enumerate(grades[:k], 1))


def pbm_position_ctr(grades: Sequence[int], p: ClickModelParams = ClickModelParams(), k: int = 10) -> List[float]:
    """Her sıra için beklenen CTR (konum-CTR eğrisi)."""
    return [p.theta(i) * p.attractiveness.get(g, 0.0) for i, g in enumerate(grades[:k], 1)]


def err(grades: Sequence[int], k: int = 10, g_max: int = 2) -> float:
    """Expected Reciprocal Rank: R_i = (2^g - 1) / 2^g_max."""
    p_continue, s = 1.0, 0.0
    for i, g in enumerate(grades[:k], 1):
        r = (2 ** g - 1) / (2 ** g_max)
        s += p_continue * r / i
        p_continue *= 1 - r
    return s


def simulate_cascade(grades: Sequence[int], n_sessions: int = 1000, seed: int = 0,
                     p: ClickModelParams = ClickModelParams(), k: int = 10) -> Dict[str, float]:
    """Cascade modeli ile oturum simülasyonu. Dönen: ctr, tatmin oranı, ilk tıklama sırası."""
    rng = random.Random(seed)
    clicked_sessions, satisfied, first_click_ranks = 0, 0, []
    outcomes = []
    for _ in range(n_sessions):
        clicked = False
        for i, g in enumerate(grades[:k], 1):
            if rng.random() < p.attractiveness.get(g, 0.0):
                if not clicked:
                    first_click_ranks.append(i)
                clicked = True
                if rng.random() < p.satisfaction.get(g, 0.0):
                    satisfied += 1
                    break
        clicked_sessions += clicked
        outcomes.append(1 if clicked else 0)
    return {
        "ctr": clicked_sessions / n_sessions,
        "satisfaction_rate": satisfied / n_sessions,
        "mean_first_click_rank": (sum(first_click_ranks) / len(first_click_ranks)) if first_click_ranks else float("nan"),
        "outcomes": outcomes,
    }


def bootstrap_ci(values: Sequence[float], n_boot: int = 2000, alpha: float = 0.05, seed: int = 0):
    """Ortalamanın yüzdelik bootstrap güven aralığı."""
    rng = random.Random(seed)
    n = len(values)
    if n == 0:
        return (float("nan"), float("nan"))
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    lo = means[int(n_boot * alpha / 2)]
    hi = means[int(n_boot * (1 - alpha / 2)) - 1]
    return lo, hi
