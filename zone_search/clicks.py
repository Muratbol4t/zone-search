"""
Tıklama modelleriyle tahmini CTR.

Elde gerçek tıklama günlüğü yoktur; sonuç listesinin alaka derecelerinden tıklama TAHMİN edilir.
İki model kullanılır, ikisi de simülasyonsuz, kapalı biçimde hesaplanır.

1. Konum tabanlı model (PBM; Craswell vd., 2008)

       P(tık_i) = θ_i · α(derece_i),   θ_i = 1 / i^η  (kullanıcının i. sıraya bakma olasılığı)

2. Bağımlı tıklama modeli (DCM; Guo vd., 2009). Kullanıcı yukarıdan aşağı bakar, tıkladıktan
   sonra tatmin olup durabilir:

       P(bak_1) = 1,   P(tık_i) = P(bak_i)·α_i,   P(bak_{i+1}) = P(bak_i)·(1 - α_i·σ_i)

   α (tıklama) ve σ (durma) değerleri çevrimiçi sıralama öğrenme çalışmalarında yaygın olan
   üç kullanıcı profilidir (0-1-2 dereceli veri için değerler: Wang, 2024, Tablo 2.1).

Ölçüler (k gösterim için):

       CTR@k            = Σ P(tık_i) / k             tıklama / gösterim
       Tıklamalı oturum = 1 - Π (1 - P(tık_i))       PBM'de en az bir tıklama olasılığı
"""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

ByGrade = Tuple[float, float, float]      # derece 0, 1, 2 için değer


class ClickModel(ABC):
    @abstractmethod
    def click_probabilities(self, grades: Sequence[int]) -> List[float]:
        """Her sıra için beklenen tıklama olasılığı."""

    def ctr(self, grades: Sequence[int], k: int = 10) -> float:
        """Beklenen tıklama / gösterim. Liste k'dan kısaysa boş sıralar tıklama getirmez."""
        return sum(self.click_probabilities(grades[:k])) / k


@dataclass(frozen=True)
class PositionBasedModel(ClickModel):
    eta: float = 1.0
    attractiveness: ByGrade = (0.05, 0.50, 0.95)

    def click_probabilities(self, grades):
        return [self.attractiveness[g] / i ** self.eta for i, g in enumerate(grades, 1)]

    def session_click_rate(self, grades: Sequence[int], k: int = 10) -> float:
        return 1 - math.prod(1 - p for p in self.click_probabilities(grades[:k]))


@dataclass(frozen=True)
class DependentClickModel(ClickModel):
    click: ByGrade
    stop: ByGrade

    def click_probabilities(self, grades):
        examine, out = 1.0, []
        for g in grades:
            out.append(examine * self.click[g])
            examine *= 1 - self.click[g] * self.stop[g]
        return out


USER_PROFILES: Dict[str, DependentClickModel] = {
    "kusursuz": DependentClickModel(click=(0.00, 0.50, 1.00), stop=(0.0, 0.0, 0.0)),
    "hedef odaklı": DependentClickModel(click=(0.05, 0.50, 0.95), stop=(0.2, 0.5, 0.9)),
    "keşfeden": DependentClickModel(click=(0.40, 0.70, 0.90), stop=(0.1, 0.3, 0.5)),
}


def expected_reciprocal_rank(grades: Sequence[int], k: int = 10, max_grade: int = 2) -> float:
    """ERR (Chapelle vd., 2009): kullanıcının tatmin olduğu sıranın tersinin beklenen değeri.

        ERR = Σ (1/i) · R_i · Π_{j<i} (1 - R_j),     R = (2^derece - 1) / 2^en_yüksek_derece
    """
    keep_going, total = 1.0, 0.0
    for i, g in enumerate(grades[:k], 1):
        stop = (2 ** g - 1) / 2 ** max_grade
        total += keep_going * stop / i
        keep_going *= 1 - stop
    return total
