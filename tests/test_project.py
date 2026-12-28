"""Uçtan uca kontroller: veri üretimi, deney tezgâhı, komut satırı ve web arayüzü."""
import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from data.generate_catalog import CatalogGenerator, build_queries, public_view
from experiments.common import CONFIGS, ZONE_RANKERS, Bench, column
from zone_search.evaluation import load_queries

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def generated():
    return CatalogGenerator().generate()


def test_committed_data_matches_generator(generated):
    """Depodaki veri, üreticinin varsayılan ayarlarıyla birebir aynıdır."""
    with open(ROOT / "data" / "products.csv", encoding="utf-8", newline="") as f:
        assert [r["title"] for r in csv.DictReader(f)] == [p["title"] for p in public_view(generated)]
    assert json.loads((ROOT / "data" / "queries.json").read_text(encoding="utf-8")) == build_queries(generated)


def test_hidden_attributes_are_not_published(generated):
    assert not any(key.startswith("_") for key in public_view(generated)[0])


def test_relevance_does_not_depend_on_text(generated):
    """Açıklamasında yazmasa da OLED model, 'oled televizyon' için tam alakalıdır."""
    query = next(q for q in build_queries(generated) if q["query"] == "oled televizyon")
    silent = [p for p in generated if p["_model"] == "OLED C3" and "OLED panel" not in p["description"]]
    assert silent and all(query["qrels"][str(p["product_id"])] == 2 for p in silent)


@pytest.mark.parametrize("ranker", ZONE_RANKERS)
def test_bench_matches_engine(catalog_engine, ranker):
    """Deneylerin matris tabanlı hızlı yolu, gerçek motorla aynı sıralamayı verir."""
    bench = Bench(catalog_engine, load_queries(ROOT / "data" / "queries.json")[::6])
    for weights in CONFIGS.values():
        for i, q in enumerate(bench.queries):
            ids = bench.candidates(i, ranker).docs[bench.top(i, weights, ranker)].tolist()
            assert ids == catalog_engine.ranked_ids(q.text, weights=weights, ranker=ranker)


def test_project_weights_beat_title_only(catalog_engine):
    bench = Bench(catalog_engine, load_queries(ROOT / "data" / "queries.json"))
    project, title = (column(bench.run(CONFIGS[c]), "NDCG@10").mean() for c in ("Proje", "Sadece başlık"))
    assert project > 0.85 and project > title + 0.15


def _main(*args):
    return subprocess.run([sys.executable, "main.py", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def test_main_demo_runs():
    result = _main()
    assert result.returncode == 0, result.stderr
    assert "NDCG@10" in result.stdout


def test_cli_reports_user_errors_without_traceback():
    result = _main("search", "telefon", "--weights", "0", "0", "0", "0")
    assert result.returncode == 2 and "Hata:" in result.stderr and "Traceback" not in result.stderr


@pytest.fixture
def web_app():
    testing = pytest.importorskip("streamlit.testing.v1")
    return testing.AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()


def test_web_app_renders(web_app):
    assert not web_app.exception and not web_app.error


def test_web_app_category_suggestion(web_app):
    """Önerilen kategoriye basınca filtre uygulanır."""
    web_app.text_input(key="query").set_value("iphone kılıf").run()
    web_app.button(key="narrow-Telefon Kılıfı").click().run()
    assert not web_app.exception
    assert web_app.multiselect(key="categories").value == ["Telefon Kılıfı"]
    assert any("kategori: Telefon Kılıfı" in c.value for c in web_app.caption)


def test_web_app_reports_conflicting_filters(web_app):
    web_app.text_input(key="query").set_value("9000 tl üstü 5000 tl altı saat").run()
    assert not web_app.exception
    assert any("büyük" in e.value for e in web_app.error)
