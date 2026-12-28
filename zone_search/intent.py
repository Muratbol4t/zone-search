"""
Sorgudan kategori niyeti tahmini: Multinomial Naive Bayes (IIR 13.2).

"samsung telefon kılıfı" yazan kullanıcı telefon değil kılıf arar. Zone ağırlıkları bunu ayırt
edemez, çünkü Samsung telefonları da iki terimle eşleşir. Model, katalogdaki ürün başlıklarından
ve kategori adlarından öğrenir (etiket = ürünün kategorisi); test sorgularının alaka etiketlerini hiç görmez.

    c* = argmax_c [ log P(c) + Σ_t log P(t | c) ]      P(t | c): Laplace düzeltmeli
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .catalog import Product
from .preprocessing import Preprocessor


class CategoryClassifier:
    """Ürün başlıklarıyla eğitilen, sorgu terimlerinden kategori tahmin eden sınıflandırıcı."""

    def __init__(self, products: Iterable[Product], preprocessor: Preprocessor):
        self._class_docs: Counter = Counter()
        self._term_counts: Dict[str, Counter] = defaultdict(Counter)
        self._vocabulary = set()
        for p in products:
            terms = preprocessor(f"{p.title} {p.category}")
            self._class_docs[p.category] += 1
            self._term_counts[p.category].update(terms)
            self._vocabulary.update(terms)
        self._class_tokens = {c: sum(tc.values()) for c, tc in self._term_counts.items()}

    def posterior(self, terms: Sequence[str]) -> List[Tuple[str, float]]:
        """Kategoriler ve P(c | sorgu), büyükten küçüğe. Bilinen terim yoksa boş liste."""
        known = [t for t in terms if t in self._vocabulary]
        if not known:
            return []
        n_docs, v = sum(self._class_docs.values()), len(self._vocabulary)
        log_scores = {
            c: math.log(docs / n_docs)
            + sum(math.log((self._term_counts[c][t] + 1) / (self._class_tokens[c] + v)) for t in known)
            for c, docs in self._class_docs.items()
        }
        top = max(log_scores.values())
        exp = {c: math.exp(s - top) for c, s in log_scores.items()}   # taşmayı önlemek için kaydırılır
        total = sum(exp.values())
        return sorted(((c, e / total) for c, e in exp.items()), key=lambda x: -x[1])

    def predict(self, terms: Sequence[str], threshold: float = 0.8) -> Optional[str]:
        """En olası kategori; emin değilse (olasılık < eşik) None."""
        ranked = self.posterior(terms)
        return ranked[0][0] if ranked and ranked[0][1] >= threshold else None
