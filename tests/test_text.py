"""Ön işleme, sorgu ayrıştırma ve vurgulama."""
import pytest

from zone_search import Filters, Preprocessor, parse_query
from zone_search.highlight import highlight, snippet
from zone_search.preprocessing import fold, turkish_lower


class TestPreprocessor:
    def test_turkish_lowercase(self):
        assert turkish_lower("ISPARTA İSTANBUL") == "ısparta istanbul"

    @pytest.mark.parametrize("stemmer", Preprocessor.STEMMERS)
    def test_english_product_names_survive_turkish_rules(self, stemmer):
        """'Inspiron' Türkçe kuralla 'ınspiron' olur; sorgu 'inspiron' yine de eşleşmelidir."""
        pre = Preprocessor(stemmer)
        assert pre("Dell INSPIRON IdeaPad") == pre("dell inspiron ideapad")

    def test_without_folding_the_names_break(self):
        pre = Preprocessor(ascii_fold=False)
        assert pre("Inspiron") != pre("inspiron")

    def test_query_without_turkish_letters_matches(self):
        pre = Preprocessor()
        assert pre("kulaklik supurge") == pre("Kulaklık Süpürge")

    def test_stopword_su_is_not_water(self):
        """'şu' durak kelimedir, 'su' değildir: katlama durak kelime temizliğinden sonra yapılmalı."""
        assert Preprocessor()("şu su geçirmez saat") == ["su", "gecir", "saat"]

    def test_apostrophes(self):
        pre = Preprocessor("none")
        assert pre("iPhone'a De'Longhi") == ["iphone", "delonghi"]

    def test_prefix_stemmer_keeps_model_codes(self):
        assert Preprocessor("f5")("telefonlar 1000xm5") == ["telef", "1000xm5"]

    def test_english_pipeline(self):
        assert Preprocessor("snowball", language="en")("The Running Shoes") == ["run", "shoe"]

    @pytest.mark.parametrize("kwargs", [{"stemmer": "porter"}, {"language": "de"}])
    def test_invalid_options(self, kwargs):
        with pytest.raises(ValueError):
            Preprocessor(**kwargs)

    def test_fold_preserves_length(self):
        text = "çğıöşü İstanbul"
        assert len(fold(turkish_lower(text))) == len(text)


class TestQueryParser:
    @pytest.mark.parametrize("query, text, filters", [
        ("20.000 TL altı samsung telefon", "samsung telefon", Filters(price_max=20000)),
        ("5000-10000 tl arası kulaklık", "kulaklık", Filters(price_min=5000, price_max=10000)),
        ("10-20 bin tl laptop", "laptop", Filters(price_min=10000, price_max=20000)),
        ("en fazla 3 bin lira süpürge", "süpürge", Filters(price_max=3000)),
        ("15 bin TL'ye kadar televizyon", "televizyon", Filters(price_max=15000)),
        ("min 500 tl max 900 tl kılıf", "kılıf", Filters(price_min=500, price_max=900)),
        ("2500₺ üzeri ayakkabı", "ayakkabı", Filters(price_min=2500)),
        ("4,5 yıldız üstü saat", "saat", Filters(min_rating=4.5)),
        ("KULAKLIK 40 BİN TL ALTI", "KULAKLIK", Filters(price_max=40000)),
    ])
    def test_constraints_become_filters(self, query, text, filters):
        parsed = parse_query(query)
        assert (parsed.text, parsed.filters) == (text, filters)

    @pytest.mark.parametrize("query", ["iphone 15", "galaxy s24 512 gb", "15.6 inç laptop", "15 puan", ""])
    def test_other_numbers_are_left_alone(self, query):
        assert parse_query(query).text == query
        assert not parse_query(query).filters


class TestHighlight:
    def test_marks_inflected_forms(self):
        pre = Preprocessor()
        assert highlight("Telefonları inceledik", pre("telefon"), pre) == "<mark>Telefonları</mark> inceledik"

    def test_escapes_html(self):
        pre = Preprocessor()
        assert "<script>" not in highlight("<script>telefon</script>", pre("telefon"), pre)

    def test_snippet_centres_on_match(self):
        pre = Preprocessor()
        text = "dolgu " * 60 + "kablosuz kulaklık " + "dolgu " * 60
        out = snippet(text, pre("kablosuz kulaklık"), pre, width=60)
        assert out.count("<mark>") == 2 and out.startswith("… ") and out.endswith(" …")
