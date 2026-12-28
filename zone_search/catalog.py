"""Ürün modeli ve JSON / CSV katalog okuyucu."""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import List

#: Serbest metin alanları. Sıra, indeksteki tf demetlerinin sırasıdır.
ZONES = ("title", "brand", "description", "reviews")
ZONE_LABELS = {"title": "Başlık", "brand": "Marka", "description": "Açıklama", "reviews": "Yorumlar"}


class CatalogError(ValueError):
    """Katalog dosyası okunamadığında veya geçersiz satır içerdiğinde yükseltilir."""


@dataclass(frozen=True)
class Product:
    """Bir ürün: dört zone (metin) + parametrik alanlar (kategori, fiyat, puan)."""

    product_id: int
    title: str
    brand: str = ""
    description: str = ""   # tanıtım metni + teknik özellikler
    reviews: str = ""
    category: str = ""
    price: float = 0.0
    rating: float = 0.0
    review_count: int = 0

    def zone_text(self, zone: str) -> str:
        return getattr(self, zone)


def _parse_row(row: dict, line: int) -> Product:
    try:
        product = Product(
            product_id=int(row["product_id"]),
            title=str(row["title"]).strip(),
            brand=str(row.get("brand") or ""),
            description=str(row.get("description") or ""),
            reviews=str(row.get("reviews") or ""),
            category=str(row.get("category") or ""),
            price=float(row.get("price") or 0),
            rating=float(row.get("rating") or 0),
            review_count=int(float(row.get("review_count") or 0)),
        )
    except KeyError as exc:
        raise CatalogError(f"{line}. kayıtta zorunlu alan eksik: {exc}") from exc
    except (TypeError, ValueError) as exc:
        raise CatalogError(f"{line}. kayıt okunamadı: {exc}") from exc
    if product.price < 0 or not 0 <= product.rating <= 5:
        raise CatalogError(f"{line}. kayıtta fiyat negatif ya da puan 0-5 dışında.")
    return product


def load_catalog(path: str | Path) -> List[Product]:
    """Kataloğu okur, doğrular ve product_id sırasıyla döndürür."""
    path = Path(path)
    if not path.is_file():
        raise CatalogError(f"Katalog bulunamadı: {path}")
    suffix = path.suffix.lower()
    if suffix == ".json":
        try:
            rows = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise CatalogError(f"JSON bozuk: {exc}") from exc
        if not isinstance(rows, list):
            raise CatalogError("JSON katalog bir ürün listesi olmalıdır.")
    elif suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
    else:
        raise CatalogError("Desteklenen katalog biçimleri: .json ve .csv")

    products = [_parse_row(row, i) for i, row in enumerate(rows, 1)]
    if len({p.product_id for p in products}) != len(products):
        raise CatalogError("Katalogda tekrar eden product_id var.")
    return sorted(products, key=lambda p: p.product_id)
