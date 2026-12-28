"""Testlerin ortak ürünleri: elle hesaplanabilecek kadar küçük bir katalog."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from zone_search import Preprocessor, Product, ZoneSearchEngine  # noqa: E402


@pytest.fixture
def products():
    return [
        Product(1, "Samsung Galaxy A55 Telefon", "Samsung", "Samsung telefon uzun pil", "harika", "Telefon", 15000, 4.5, 100),
        Product(2, "Galaxy A55 Uyumlu Kılıf", "Spigen", "Samsung Galaxy A55 kılıfı", "güzel", "Kılıf", 300, 4.0, 20),
        Product(3, "iPhone 15 Telefon", "Apple", "Apple telefon", "önce samsung kullanıyordum", "Telefon", 40000, 4.8, 900),
        Product(4, "Redmi Note 13", "Xiaomi", "ucuz telefon", "samsung telefondan iyi", "Telefon", 8000, 3.9, 5),
    ]


@pytest.fixture
def engine(products):
    return ZoneSearchEngine(products, preprocessor=Preprocessor(stemmer="none"))


@pytest.fixture(scope="session")
def catalog_engine():
    return ZoneSearchEngine.from_file(ROOT / "data" / "products.csv")
