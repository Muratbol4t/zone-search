import json
import math

import pytest

from zone_search import Filters, Preprocessor, Product, ZoneSearchEngine, ZoneWeights, load_catalog
from zone_search.catalog import ZONES
from zone_search.click_model import err, pbm_expected_clicks, pbm_expected_ctr
from zone_search.evaluation import (average_precision, dcg_at_k, ndcg_at_k, precision_at_k, recall_at_k,
                                    reciprocal_rank)
from zone_search.highlight import highlight
from zone_search.scoring import weighted_zone_score


def P(pid, title, brand, desc="", rev="", cat="Telefon", price=100.0, rating=4.0):
    return Product(pid, title, brand, desc, rev, cat, price, rating)


@pytest.fixture
def tiny():
    return [
        P(1, "Samsung Galaxy A55 Telefon", "Samsung", "Samsung telefon uzun pil", "harika", "Telefon", 15000, 4.5),
        P(2, "Galaxy A55 Uyumlu Kılıf", "Spigen", "Samsung Galaxy A55 için kılıf", "güzel", "Kılıf", 300, 4.0),
        P(3, "iPhone 15 Telefon", "Apple", "Apple telefon", "daha önce samsung kullanıyordum", "Telefon", 40000, 4.8),
        P(4, "Redmi Note 13", "Xiaomi", "ucuz telefon", "samsung telefondan iyi", "Telefon", 8000, 3.9),
    ]


@pytest.fixture
def engine(tiny):
    return ZoneSearchEngine(tiny, preprocessor=Preprocessor(stemmer="none"))


# ---------------------------------------------------------------- ön işleme
class TestPreprocessing:
    def test_turkish_case_folding(self):
        assert Preprocessor(stemmer="none")("ISPARTA İSTANBUL") == ["ısparta", "istanbul"]

    def test_apostrophe_rules(self):
        pre = Preprocessor(stemmer="none")
        assert pre("iPhone'a") == ["iphone"]          # kısa ek atılır
        assert pre("De'Longhi") == ["delonghi"]       # uzun parça birleştirilir

    def test_stopwords_removed(self):
        assert Preprocessor(stemmer="none")("telefon ve kılıf için") == ["telefon", "kılıf"]

    def test_f5_keeps_model_codes(self):
        pre = Preprocessor(stemmer="f5")
        assert pre("telefonlar a55 kulaklığı") == ["telef", "a55", "kulak"]

    def test_query_and_doc_use_same_pipeline(self):
        pre = Preprocessor()
        assert pre("Telefonlar")[0] == pre("telefon")[0]

    def test_invalid_stemmer(self):
        with pytest.raises(ValueError):
            Preprocessor(stemmer="porter")


# ---------------------------------------------------------------- katalog
class TestCatalog:
    def test_csv_and_json_equivalent(self, tmp_path, tiny):
        import csv
        cols = ["product_id", "title", "brand", "description", "reviews", "category", "price", "rating"]
        rows = [{c: getattr(p, c) for c in cols} for p in tiny]
        with open(tmp_path / "c.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
        (tmp_path / "c.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        a, b = load_catalog(tmp_path / "c.csv"), load_catalog(tmp_path / "c.json")
        assert [p.title for p in a] == [p.title for p in b] == [p.title for p in tiny]

    def test_duplicate_ids_rejected(self, tmp_path):
        (tmp_path / "d.json").write_text(json.dumps([{"product_id": 1}, {"product_id": 1}]), encoding="utf-8")
        with pytest.raises(ValueError):
            load_catalog(tmp_path / "d.json")

    def test_missing_file(self):
        with pytest.raises(FileNotFoundError):
            load_catalog("yok.csv")


# ---------------------------------------------------------------- zone indeks
class TestZoneIndex:
    def test_postings_store_zones(self, engine):
        post = engine.zone_index.get_postings("samsung")
        assert post[1] == {"title": 1, "brand": 1, "description": 1}
        assert set(post[2]) == {"description"}          # kılıf: sadece açıklamada
        assert set(post[3]) == {"reviews"}              # rakip marka yorumu

    def test_zone_specific_df(self, engine):
        zi = engine.zone_index
        assert zi.zone_df["brand"]["samsung"] == 1
        assert zi.zone_df["reviews"]["samsung"] == 2
        assert zi.idf("samsung", "brand") == pytest.approx(math.log10(4 / 1))


# ---------------------------------------------------------------- skorlama
class TestScoring:
    def test_weights_normalize(self):
        w = ZoneWeights(2, 1, 1, 0).normalized()
        assert sum(w.as_dict().values()) == pytest.approx(1.0)
        assert w.title == pytest.approx(0.5)

    def test_invalid_weights(self):
        with pytest.raises(ValueError):
            ZoneWeights(0, 0, 0, 0)
        with pytest.raises(ValueError):
            ZoneWeights(-0.1, 0.5, 0.5, 0.1)

    def test_wzs_formula(self):
        s = {"title": 1.0, "brand": 0.0, "description": 1.0, "reviews": 0.5}
        assert weighted_zone_score(s, ZoneWeights()) == pytest.approx(0.4 + 0.2 + 0.05)

    def test_binary_scorer_requires_all_terms(self, engine):
        r = engine.search("samsung telefon", scorer="binary")
        top = {x.product.product_id: x for x in r.results}
        # Ürün 1: başlıkta ve açıklamada iki terim de var, markada sadece "samsung" -> marka 0
        assert top[1].zone_scores == {"title": 1.0, "brand": 0.0, "description": 1.0, "reviews": 0.0}
        assert top[1].score == pytest.approx(0.6)

    def test_fractional_scorer(self, engine):
        r = engine.search("samsung telefon", scorer="fractional")
        z = {x.product.product_id: x.zone_scores for x in r.results}
        assert z[1]["brand"] == pytest.approx(0.5)
        assert z[3]["reviews"] == pytest.approx(0.5)

    def test_cosine_scores_bounded(self, engine):
        for x in engine.search("samsung galaxy telefon", scorer="cosine").results:
            assert 0 <= x.score <= 1 + 1e-9
            assert all(0 <= v <= 1 + 1e-9 for v in x.zone_scores.values())

    def test_brand_weight_beats_noise(self, engine):
        """Marka zone'u, yorumlarda rakip marka geçen ürünlerin önüne gerçek markayı koyar."""
        ids = engine.ranked_ids("samsung", scorer="cosine")
        assert ids[0] == 1
        ids_review = engine.ranked_ids("samsung", weights=ZoneWeights(0, 0, 0, 1), scorer="cosine")
        assert ids_review[0] in (3, 4)

    def test_title_only_ranks_accessory_first(self, engine):
        ids = engine.ranked_ids("galaxy a55 kılıf", weights=ZoneWeights(1, 0, 0, 0))
        assert ids[0] == 2


# ---------------------------------------------------------------- filtreler
class TestFilters:
    def test_price_range(self, engine):
        ids = engine.ranked_ids("telefon", filters=Filters(price_min=5000, price_max=20000))
        assert set(ids) == {1, 4}

    def test_category_and_rating(self, engine):
        ids = engine.ranked_ids("samsung", filters=Filters(categories=("Telefon",), min_rating=4.4))
        assert set(ids) <= {1, 3} and 2 not in ids

    def test_empty_query_parametric_only(self, engine):
        r = engine.search("", filters=Filters(categories=("Kılıf",)))
        assert [x.product.product_id for x in r.results] == [2]

    def test_invalid_filters(self):
        with pytest.raises(ValueError):
            Filters(price_min=10, price_max=5)
        with pytest.raises(ValueError):
            Filters(min_rating=7)


# ---------------------------------------------------------------- motor
class TestEngine:
    def test_top_k_and_ranks(self, engine):
        r = engine.search("telefon", k=2)
        assert len(r.results) == 2 and [x.rank for x in r.results] == [1, 2]
        assert r.results[0].score >= r.results[1].score

    def test_unknown_scorer(self, engine):
        with pytest.raises(ValueError):
            engine.search("x", scorer="bm25")

    def test_quality_weight_bounds(self, engine):
        with pytest.raises(ValueError):
            engine.search("x", quality_weight=2)

    def test_contributions_sum_to_score(self, engine):
        for x in engine.search("samsung telefon").results:
            assert sum(x.contributions.values()) == pytest.approx(x.score, abs=1e-3)

    def test_no_match(self, engine):
        assert engine.search("buzdolabı").results == []


# ---------------------------------------------------------------- değerlendirme
class TestEvaluation:
    # Vize Soru 8: R_toplam = 4, [R,N,R,N,N,R,N,R,N,N] -> AP = 0.6667
    ranked = list(range(1, 11))
    qrels = {1: 2, 3: 2, 6: 2, 8: 2}

    def test_precision_recall(self):
        assert precision_at_k(self.ranked, self.qrels, 3) == pytest.approx(2 / 3)
        assert recall_at_k(self.ranked, self.qrels, 6) == pytest.approx(3 / 4)

    def test_average_precision_midterm(self):
        assert average_precision(self.ranked, self.qrels) == pytest.approx((1 + 2 / 3 + 0.5 + 0.5) / 4)

    def test_reciprocal_rank(self):
        assert reciprocal_rank([5, 9, 1], {1: 2}) == pytest.approx(1 / 3)

    def test_dcg_and_ndcg(self):
        assert dcg_at_k([2, 0, 1], 3) == pytest.approx(3 / 1 + 0 + 1 / 2)
        assert ndcg_at_k([1, 2, 3], {1: 2, 2: 1, 3: 0}, 3) == pytest.approx(1.0)
        assert ndcg_at_k([3, 2, 1], {1: 2, 2: 1, 3: 0}, 3) < 1.0


# ---------------------------------------------------------------- tıklama modeli
class TestClickModel:
    def test_pbm_ctr(self):
        # θ_1 = 1, θ_2 = 1/2, α(2) = 0.9, α(0) = 0.05
        assert pbm_expected_ctr([2, 0], k=2) == pytest.approx(1 - (1 - 0.9) * (1 - 0.5 * 0.05))
        assert pbm_expected_clicks([2, 0], k=2) == pytest.approx(0.9 + 0.025)

    def test_better_ranking_higher_ctr(self):
        assert pbm_expected_ctr([2, 2, 0, 0]) > pbm_expected_ctr([0, 0, 2, 2])
        assert err([2, 0, 0]) > err([0, 0, 2])


def test_highlight_matches_stemmed():
    pre = Preprocessor(stemmer="f5")
    out = highlight("Samsung Telefonları", pre("telefon"), pre)
    assert "<mark>Telefonları</mark>" in out and "<mark>Samsung</mark>" not in out


def test_zones_constant():
    assert ZONES == ("title", "brand", "description", "reviews")
