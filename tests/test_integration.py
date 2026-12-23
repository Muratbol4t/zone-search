"""Gerçek katalog + test sorguları üzerinde uçtan uca kontrol (yaklaşık 1 sn)."""
from pathlib import Path
from statistics import mean

from zone_search import ZoneSearchEngine, ZoneWeights
from zone_search.evaluation import evaluate_run, load_queries

ROOT = Path(__file__).resolve().parent.parent


def _ndcg(engine, queries, w, scorer="cosine"):
    return mean(evaluate_run(engine.ranked_ids(q["query"], weights=w, scorer=scorer), q["qrels"])["NDCG@10"]
                for q in queries)


def test_end_to_end_quality():
    engine = ZoneSearchEngine.from_file(ROOT / "data" / "products.csv")
    queries = load_queries(ROOT / "data" / "queries.json")
    assert engine.zone_index.N > 1000 and len(queries) == 46
    base = _ndcg(engine, queries, ZoneWeights(0.4, 0.3, 0.2, 0.1))
    title_only = _ndcg(engine, queries, ZoneWeights(1, 0, 0, 0))
    assert base > 0.8
    assert base > title_only + 0.1          # zone ağırlıklandırma tek alana göre belirgin üstün


def test_json_and_csv_give_same_ranking():
    a = ZoneSearchEngine.from_file(ROOT / "data" / "products.csv")
    b = ZoneSearchEngine.from_file(ROOT / "data" / "products.json")
    for q in ("samsung telefon", "kablosuz kulaklık", "oled televizyon"):
        assert a.ranked_ids(q) == b.ranked_ids(q)
