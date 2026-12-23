"""zone_search — Çok alanlı (zone/parametric) e-ticaret ürün arama motoru."""
from .catalog import ZONES, Product, load_catalog
from .engine import SearchResponse, SearchResult, ZoneSearchEngine
from .parametric import Filters
from .preprocessing import Preprocessor
from .scoring import DEFAULT_WEIGHTS, ZoneWeights

__all__ = ["ZONES", "Product", "load_catalog", "ZoneSearchEngine", "SearchResponse",
           "SearchResult", "Filters", "Preprocessor", "ZoneWeights", "DEFAULT_WEIGHTS"]
__version__ = "1.0.0"
