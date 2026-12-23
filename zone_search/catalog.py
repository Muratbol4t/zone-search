"""
Ürün kataloğunun JSON veya CSV dosyasından yüklenmesi.
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

# Aranabilir metin alanları (zone'lar) ve parametrik (yapısal) alanlar
ZONES = ("title", "brand", "description", "reviews")
ZONE_LABELS_TR = {"title": "Başlık", "brand": "Marka", "description": "Açıklama", "reviews": "Yorumlar"}


@dataclass(frozen=True)
class Product:
    product_id: int
    title: str
    brand: str
    description: str
    reviews: str
    category: str
    price: float
    rating: float
    review_count: int = 0
    extra: Dict[str, str] = field(default_factory=dict, compare=False, hash=False)

    def zone_text(self, zone: str) -> str:
        return getattr(self, zone)


def _to_product(row: dict) -> Product:
    try:
        return Product(
            product_id=int(row["product_id"]),
            title=str(row.get("title", "")),
            brand=str(row.get("brand", "")),
            description=str(row.get("description", "")),
            reviews=str(row.get("reviews", "")),
            category=str(row.get("category", "")),
            price=float(row.get("price", 0) or 0),
            rating=float(row.get("rating", 0) or 0),
            review_count=int(float(row.get("review_count", 0) or 0)),
        )
    except (KeyError, ValueError) as exc:
        raise ValueError(f"Geçersiz ürün satırı: {row!r} ({exc})") from exc


def load_catalog(path: str | Path) -> List[Product]:
    """JSON (liste) veya CSV formatındaki kataloğu okur."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Katalog bulunamadı: {path}")
    if path.suffix.lower() == ".json":
        with path.open(encoding="utf-8") as f:
            rows = json.load(f)
    elif path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
    else:
        raise ValueError("Desteklenen formatlar: .json, .csv")
    products = [_to_product(r) for r in rows]
    ids = [p.product_id for p in products]
    if len(ids) != len(set(ids)):
        raise ValueError("Katalogda tekrar eden product_id var.")
    return products
