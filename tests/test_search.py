"""Katalog, zone indeks, skorlama, filtreler ve motor. Beklenen değerler elle hesaplanmıştır."""
import csv
import json
import math

import pytest

from zone_search import CatalogError, Filters, Product, ZoneIndex, ZoneSearchEngine, ZoneWeights, load_catalog
from zone_search.catalog import ZONES
from zone_search.index import intersect
from zone_search.scoring import CosineZoneScorer, weighted_zone_score


class TestCatalog:
    def test_csv_and_json_are_equivalent(self, tmp_path, products):
        rows = [vars(p) for p in products]
        with open(tmp_path / "c.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
        (tmp_path / "c.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        assert load_catalog(tmp_path / "c.csv") == load_catalog(tmp_path / "c.json") == products

    @pytest.mark.parametrize("content, message", [
        ('[{"product_id": 1, "title": "a"}, {"product_id": 1, "title": "b"}]', "tekrar"),
        ('[{"product_id": 1}]', "eksik"),
        ('[{"product_id": 1, "title": "a", "price": "pahalı"}]', "okunamadı"),
        ('[{"product_id": 1, "title": "a", "rating": 9}]', "0-5"),
        ('{"product_id": 1}', "listesi"),
        ("bozuk", "bozuk"),
    ])
    def test_invalid_catalogs_are_rejected(self, tmp_path, content, message):
        path = tmp_path / "c.json"
        path.write_text(content, encoding="utf-8")
        with pytest.raises(CatalogError, match=message):
            load_catalog(path)

    def test_missing_file(self, tmp_path):
        with pytest.raises(CatalogError, match="bulunamadı"):
            load_catalog(tmp_path / "yok.csv")


class TestZoneIndex:
    def test_postings_are_sorted_and_encode_zones(self, engine):
        postings = engine.index.get("samsung")
        assert postings.doc_ids == [1, 2, 3, 4]
        #                         başlık, marka, açıklama, yorum
        assert postings.tfs == [(1, 1, 1, 0), (0, 0, 1, 0), (0, 0, 0, 1), (0, 0, 0, 1)]

    def test_document_frequencies(self, engine):
        assert engine.index.df("a55") == 2
        assert engine.index.idf("a55") == pytest.approx(math.log10(4 / 2))
        assert engine.index.zone_idf("samsung", ZONES.index("brand")) == pytest.approx(math.log10(4))
        assert engine.index.idf("yok") == 0

    def test_intersect_requires_a_common_zone(self):
        a = [(1, 0b0001), (3, 0b0011), (5, 0b0100)]
        b = [(1, 0b0010), (3, 0b0010), (4, 0b0001), (5, 0b0110)]
        assert intersect(a, b) == [(3, 0b0010), (5, 0b0100)]

    def test_save_and_load(self, tmp_path, products, engine):
        engine.index.save(tmp_path / "i.gz")
        loaded = ZoneSearchEngine(products, index=ZoneIndex.load(tmp_path / "i.gz"))
        assert loaded.index.postings == engine.index.postings
        assert loaded.ranked_ids("samsung telefon") == engine.ranked_ids("samsung telefon")

    def test_index_must_match_catalog(self, products, engine):
        with pytest.raises(ValueError, match="uyuşmuyor"):
            ZoneSearchEngine(products[:2], index=engine.index)


class TestWeights:
    def test_defaults_are_the_assignment_weights(self):
        assert ZoneWeights().as_tuple() == (0.4, 0.3, 0.2, 0.1)

    def test_normalization(self):
        assert ZoneWeights(2, 1, 1, 0).normalized().as_tuple() == (0.5, 0.25, 0.25, 0)

    @pytest.mark.parametrize("values", [(0, 0, 0, 0), (-1, 1, 1, 1), (math.nan, 1, 1, 1), (math.inf, 1, 1, 1)])
    def test_invalid_weights(self, values):
        with pytest.raises(ValueError):
            ZoneWeights(*values)

    def test_weighted_sum(self):
        assert weighted_zone_score(ZoneWeights(), (1, 0, 1, 0.5)) == pytest.approx(0.4 + 0.2 + 0.05)


class TestScorers:
    TERMS = ["samsung", "telefon"]

    def test_boolean_needs_every_term_in_the_same_zone(self, engine):
        scores = engine.rankers["boolean"].zone_scores(self.TERMS)
        assert scores == {1: (1, 0, 1, 0)}      # 4. üründe "telefondan" ayrı bir terimdir
        assert engine.search("samsung telefon", ranker="boolean").results[0].score == pytest.approx(0.6)

    def test_fractional(self, engine):
        scores = engine.rankers["fractional"].zone_scores(self.TERMS)
        assert scores[1] == (1, 0.5, 1, 0)
        assert scores[3] == (0.5, 0, 0.5, 0.5)

    def test_cosine_by_hand(self, engine):
        """df(samsung)=4 -> idf 0; df(telefon)=3 -> tek etkili terim telefon, q = 1."""
        scores = engine.rankers["cosine"].zone_scores(self.TERMS)
        assert scores[1][0] == pytest.approx(1 / math.sqrt(4))     # başlıkta 4 farklı terim
        assert scores[3][2] == pytest.approx(1 / math.sqrt(2))     # açıklama: "apple telefon"

    def test_cosine_query_norm_covers_unmatched_terms(self, engine):
        """Marka alanı sorgunun yalnızca bir terimini içeriyorsa kosinüs 1 olamaz."""
        brand = ZONES.index("brand")
        scorer = engine.rankers["cosine"]
        idf = [engine.index.idf(t) for t in ("apple", "15")]
        assert scorer.zone_scores(["apple", "15"])[3][brand] == pytest.approx(idf[0] / math.hypot(*idf))
        assert CosineZoneScorer(engine.index, per_zone_idf=True).zone_scores(["apple", "15"])[3][brand] == pytest.approx(1)

    @pytest.mark.parametrize("name", ["cosine", "fractional", "boolean"])
    def test_zone_scores_stay_in_unit_interval(self, catalog_engine, name):
        for query in ("samsung telefon", "kablosuz kulaklık kulaklık", "apple watch kordon"):
            terms = catalog_engine.preprocessor(query)
            for row in catalog_engine.rankers[name].zone_scores(terms).values():
                assert all(0 <= s <= 1 + 1e-9 for s in row)

    def test_bm25f_by_hand(self, engine):
        ranker, index = engine.rankers["bm25f"], engine.index
        tf, length = dict(index.get("apple"))[3], index.zone_len[3]
        pseudo = sum(4 * g * f / (0.25 + 0.75 * n / avg)
                     for g, f, n, avg in zip((0.4, 0.3, 0.2, 0.1), tf, length, index.avg_len))
        expected = math.log(1 + (4 - 1 + 0.5) / 1.5) * pseudo * 2.2 / (1.2 + pseudo)
        assert ranker.score(["apple"], ZoneWeights())[3] == pytest.approx(expected)

    def test_flat_rankers_ignore_weights(self, engine):
        for name in ("bm25", "flat_tfidf"):
            ranker = engine.rankers[name]
            assert ranker.score(["telefon"], ZoneWeights()) == ranker.score(["telefon"], ZoneWeights(1, 0, 0, 0))

    def test_allowed_documents_only(self, engine):
        for ranker in engine.rankers.values():
            assert set(ranker.score(["telefon"], ZoneWeights(), allowed={3})) <= {3}


class TestFilters:
    def test_price_bounds_are_inclusive(self, engine):
        assert engine.parametric.select(Filters(price_min=300, price_max=15000)) == {1, 2, 4}

    def test_filters_are_combined_with_and(self, engine):
        assert engine.parametric.select(Filters(price_max=20000, min_rating=4.0, categories=("Telefon",))) == {1}

    def test_values_in_the_same_field_are_combined_with_or(self, engine):
        assert engine.parametric.select(Filters(brands=("Apple", "Xiaomi"))) == {3, 4}

    def test_no_filter_means_no_restriction(self, engine):
        assert engine.parametric.select(Filters()) is None
        assert engine.parametric.select(Filters(categories=("yok",))) == set()

    def test_merge_keeps_the_narrower_range(self):
        merged = Filters(price_max=500, min_rating=3).merge(Filters(price_min=100, price_max=900, min_rating=4))
        assert merged == Filters(price_min=100, price_max=500, min_rating=4)

    @pytest.mark.parametrize("kwargs", [{"price_min": 10, "price_max": 5}, {"price_max": -1}, {"min_rating": 6}])
    def test_invalid_filters(self, kwargs):
        with pytest.raises(ValueError):
            Filters(**kwargs)

    def test_facets(self, engine):
        assert engine.parametric.facets({1, 2, 3})["category"] == [("Telefon", 2), ("Kılıf", 1)]


class TestEngine:
    def test_brand_zone_beats_brand_mentions(self, engine):
        """'apple' araması, markası Apple olan ürünü getirir."""
        assert engine.ranked_ids("apple")[0] == 3

    def test_contributions_add_up(self, catalog_engine):
        for r in catalog_engine.search("samsung telefon").results:
            assert sum(r.contributions.values()) == pytest.approx(r.score)

    def test_explanation_adds_up(self, catalog_engine):
        top = catalog_engine.search("apple bluetooth kulaklık").results[0]
        rows = catalog_engine.explain("apple bluetooth kulaklık", top.product.product_id)
        assert sum(r["katkı"] for r in rows) == pytest.approx(top.score)

    def test_constraints_in_query_text(self, catalog_engine):
        response = catalog_engine.search("10.000 tl altı kulaklık 4 yıldız üstü", k=50)
        assert response.results
        assert all(r.product.price <= 10000 and r.product.rating >= 4 for r in response.results)

    def test_filters_only_search(self, engine):
        assert engine.ranked_ids("", filters=Filters(categories=("Telefon",)))[0] == 3
        assert engine.search("").results == []

    def test_auto_category(self, catalog_engine):
        response = catalog_engine.search("iphone kılıf", auto_category=True)
        assert response.predicted_category == "Telefon Kılıfı"
        assert catalog_engine.search("samsung", auto_category=True).predicted_category is None

    def test_bayesian_quality_distrusts_few_reviews(self):
        engine = ZoneSearchEngine([
            Product(1, "a", rating=5.0, review_count=1), Product(2, "a", rating=4.8, review_count=2000),
            Product(3, "a", rating=3.0, review_count=500),
        ])
        assert engine.quality[2] > engine.quality[1] > engine.quality[3]
        assert engine.ranked_ids("a", quality_weight=0.5) == [2, 1, 3]

    @pytest.mark.parametrize("kwargs", [{"ranker": "yok"}, {"k": 0}, {"quality_weight": 1.5}])
    def test_invalid_arguments(self, engine, kwargs):
        with pytest.raises(ValueError):
            engine.search("telefon", **kwargs)

    def test_empty_catalog(self):
        with pytest.raises(ValueError):
            ZoneSearchEngine([])

    def test_term_in_every_product_still_returns_results(self):
        """idf = log(N/N) = 0 olsa bile arama boş dönmemelidir."""
        engine = ZoneSearchEngine([Product(1, "kırmızı telefon"), Product(2, "telefon")])
        assert engine.ranked_ids("telefon") == [2, 1]
        assert engine.ranked_ids("telefon", ranker="flat_tfidf") == [2, 1]

    def test_no_match(self, engine):
        assert engine.search("buzdolabı").total == 0
