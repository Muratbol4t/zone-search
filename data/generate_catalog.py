"""
Sentetik Türkçe pazaryeri kataloğu ve etiketli test sorguları.

Gerçek kataloglarda "bu ürün bu sorgu için uygun mu?" bilgisi yoktur. Burada her ürün önce gizli
niteliklerle (kategori, marka, model, özellikler) yaratılır, metinler sonra bu niteliklerden yazılır.
Alaka dereceleri METİNDEN DEĞİL gizli niteliklerden hesaplanır; yani bir özelliğe sahip olduğu halde
açıklamasında yazmayan ürün de alakalıdır.

Metinler gerçek pazaryeri sorunlarını taşır; oranları NoiseConfig'tedir ve E7 deneyinde değiştirilir.

    python data/generate_catalog.py            # products.csv, products.json, queries.json
"""
from __future__ import annotations

import csv
import json
import random
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:          # "python data/generate_catalog.py" ile de çalışsın
    sys.path.insert(0, str(ROOT))

from data.vocabulary import (ACCESSORIES, CATEGORIES, COMPARISONS, NEGATIVE_REVIEWS,  # noqa: E402
                             POSITIVE_REVIEWS, QUERIES)
from zone_search.preprocessing import turkish_lower  # noqa: E402

PUBLIC_FIELDS = ("product_id", "title", "brand", "description", "reviews", "category",
                 "price", "rating", "review_count")


@dataclass(frozen=True)
class NoiseConfig:
    """Metinlere eklenen gürültü ve eksikliklerin olasılıkları."""

    brandless_title: float = 0.35      # başlıkta marka yok (marka ayrı alanda gösterilir)
    missing_brand: float = 0.04        # satıcı marka alanına "Diğer" yazmış
    unlisted_feature: float = 0.25     # ürünün özelliği açıklamada anılmamış
    rival_review: float = 0.30         # yorum rakip markayla kıyaslıyor
    feature_review: float = 0.30       # yorum ürünün gerçek bir özelliğini anıyor
    missing_feature_review: float = 0.08   # yorum ürünün OLMAYAN özelliğinden yakınıyor
    compatibility: float = 0.60        # kulaklık/saat açıklaması uyumlu telefon markalarını sayıyor
    keyword_stuffing: float = 0.06     # açıklamada anahtar kelime tekrarı


class CatalogGenerator:
    def __init__(self, seed: int = 42, listings_per_model: int = 12, accessories_per_model: int = 4,
                 noise: NoiseConfig = NoiseConfig()):
        self.rng = random.Random(seed)
        self.listings_per_model = listings_per_model
        self.accessories_per_model = accessories_per_model
        self.noise = noise
        self.products: List[Dict] = []

    def generate(self) -> List[Dict]:
        for category, spec in CATEGORIES.items():
            for brand, models in spec["brands"].items():
                for tier, model in enumerate(models):
                    for _ in range(self.listings_per_model):
                        self._add_main_product(category, brand, model, tier / max(1, len(models) - 1))
        for category, spec in ACCESSORIES.items():
            for brand, models in CATEGORIES[spec["target"]]["brands"].items():
                for model in models:
                    for _ in range(self.accessories_per_model):
                        self._add_accessory(category, brand, model)
        # Satıcılar ilanları karışık sırada girer; doc_id kategori hakkında bilgi vermesin
        self.rng.shuffle(self.products)
        for product_id, product in enumerate(self.products, 1):
            product["product_id"] = product_id
        return self.products

    # ------------------------------------------------------------ ürünler
    def _add_main_product(self, category: str, brand: str, model: str, tier: float) -> None:
        rng, spec = self.rng, CATEGORIES[category]
        size, color, kind = rng.choice(spec["sizes"]), rng.choice(spec["colors"]), rng.choice(spec["kinds"])
        names = list(spec["features"])
        features = [f for f in names if f in spec["model_features"].get(model, ())]
        optional = [f for f in names if f not in features and f not in spec["exclusive"]]
        features += rng.sample(optional, min(len(optional), rng.randint(1, 2)))

        title = f"{model} {size} {kind} {color}"
        if not self._chance("brandless_title"):
            title = f"{brand} {title}"
        self._append(
            category, title, brand,
            description=self._description(spec, brand, model, kind, size, color, features),
            reviews=self._reviews(category, brand, features),
            price=self._price(spec["price"], tier), model=model, features=features,
        )

    def _description(self, spec, brand, model, kind, size, color, features) -> str:
        rng = self.rng
        listed = [f for f in features if not self._chance("unlisted_feature")]
        opening = rng.choice([f"{brand} {model} {{}}.", f"Bu {turkish_lower(kind)} {{}}.", f"{model} modeli {{}}."])
        phrases = [spec["features"][f]["text"] for f in listed] or ["günlük kullanım için tasarlanmıştır"]
        sentences = [opening.format(phrases[0])] + [f"Ayrıca {p}." for p in phrases[1:]]
        sentences.append(f"Teknik özellikler: {size}, {turkish_lower(color)} renk, {rng.choice(spec['details'])}.")
        if spec.get("compatible_with") and self._chance("compatibility"):
            others = rng.sample([b for b in spec["compatible_with"] if b != brand], 2)
            sentences.append(f"{others[0]} ve {others[1]} telefonlarla uyumludur.")
        if self._chance("keyword_stuffing"):
            sentences.append(" ".join([turkish_lower(kind)] * 5) + " en ucuz en iyi fiyat.")
        return " ".join(sentences)

    def _reviews(self, category: str, brand: str, features) -> str:
        rng, spec = self.rng, CATEGORIES[category]
        reviews = []
        for _ in range(rng.randint(2, 5)):
            lacking = [f for f in spec["features"] if f not in features]
            if self._chance("rival_review"):
                rivals = [b for b in spec["brands"] if b != brand]
                reviews.append(rng.choice(COMPARISONS).format(f"{rng.choice(rivals)} {spec['noun']}"))
            elif features and self._chance("feature_review"):
                reviews.append(spec["features"][rng.choice(features)]["review"])
            elif lacking and self._chance("missing_feature_review"):
                reviews.append(spec["features"][rng.choice(lacking)]["complaint"])
            else:
                reviews.append(rng.choice(POSITIVE_REVIEWS if rng.random() < 0.7 else NEGATIVE_REVIEWS))
        return " | ".join(dict.fromkeys(reviews))   # aynı yorum iki kez yazılmaz

    def _add_accessory(self, category: str, target_brand: str, target_model: str) -> None:
        rng, spec = self.rng, ACCESSORIES[category]
        brand = rng.choice(spec["brands"])
        title = rng.choice(spec["titles"]).format(brand=target_brand, model=target_model)
        noun = CATEGORIES[spec["target"]]["noun"]
        reviews = [rng.choice(POSITIVE_REVIEWS + NEGATIVE_REVIEWS), f"{target_brand} {noun} için aldım, tam oturdu."]
        self._append(
            category, title, brand,
            description=f"{brand} {turkish_lower(category)}, {target_brand} {target_model} ile uyumludur. {rng.choice(spec['details'])}",
            reviews=" | ".join(reviews), price=self._price(spec["price"], rng.random()),
            model=target_model, features=(), target_brand=target_brand,
        )

    # ---------------------------------------------------------- yardımcılar
    def _chance(self, name: str) -> bool:
        return self.rng.random() < getattr(self.noise, name)

    def _price(self, bounds: Tuple[int, int], tier: float) -> float:
        low, high = bounds
        base = low + (high - low) * (0.03 + 0.8 * tier) * self.rng.uniform(0.6, 1.25)
        return round(min(max(base, low), high), -1)

    def _append(self, category, title, brand, description, reviews, price, model, features, target_brand="") -> None:
        rng = self.rng
        self.products.append({
            "title": title,
            "brand": "Diğer" if self._chance("missing_brand") else brand,
            "description": description, "reviews": reviews, "category": category, "price": price,
            "rating": round(min(5.0, max(1.5, rng.gauss(4.2, 0.45))), 1),
            "review_count": int(min(5000, rng.lognormvariate(4.5, 1.3))) + 1,
            # Gizli nitelikler: yalnızca alaka etiketi hesabında kullanılır, dosyaya yazılmaz
            "_brand": brand, "_model": model, "_features": frozenset(features), "_target": target_brand,
        })


# ------------------------------------------------------------------ alaka etiketleri
def relevance(product: Dict, need: Dict) -> int:
    """Gizli niteliklerden alaka derecesi.

    2: sorguda istenen her koşulu sağlar.
    1: doğru kategoride ama marka / model / özellik koşullarından biri eksik (ikame ürün).
    0: yanlış kategori (ör. telefon ararken çıkan kılıf) veya birden çok eksik.
    """
    if "category" in need and product["category"] != need["category"]:
        return 0
    checks = []
    if "brand" in need:
        owner = product["_target"] if product["category"] in ACCESSORIES and "category" in need else product["_brand"]
        checks.append(owner == need["brand"])
    if "model" in need:
        checks.append(product["_model"].startswith(need["model"]) if need.get("family")
                      else product["_model"] == need["model"])
    if "feature" in need:
        checks.append(need["feature"] in product["_features"])
    missing = checks.count(False)
    if missing == 0:
        return 2
    return 1 if missing == 1 and "category" in need else 0


def build_queries(products: List[Dict]) -> List[Dict]:
    rows = []
    for kind, items in QUERIES.items():
        for text, need in items:
            grades = {str(p["product_id"]): g for p in products if (g := relevance(p, need))}
            if 2 not in grades.values():
                raise ValueError(f"Sorgunun tam uygun ürünü yok: {text}")
            rows.append({"qid": f"Q{len(rows) + 1:03d}", "query": text, "type": kind,
                         "intent": {k: need[k] for k in ("category", "brand") if k in need}, "qrels": grades})
    return rows


def public_view(products: List[Dict]) -> List[Dict]:
    """Gizli nitelikleri ayıklanmış kayıtlar (motorun gördüğü katalog)."""
    return [{k: p[k] for k in PUBLIC_FIELDS} for p in products]


def main() -> None:
    folder = Path(__file__).resolve().parent
    products = CatalogGenerator().generate()
    rows, queries = public_view(products), build_queries(products)
    with open(folder / "products.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=PUBLIC_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    (folder / "products.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
    (folder / "queries.json").write_text(json.dumps(queries, ensure_ascii=False), encoding="utf-8")
    print(f"{len(rows)} ürün ve {len(queries)} test sorgusu yazıldı: {folder.name}/")


if __name__ == "__main__":
    main()
