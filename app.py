"""Web arayüzü. Çalıştırma: python main.py web"""
from __future__ import annotations

from html import escape
from pathlib import Path
from typing import Mapping, Optional

import pandas as pd
import streamlit as st

from zone_search import RANKERS, ZONE_LABELS, ZONES, Filters, SearchResponse, ZoneSearchEngine, ZoneWeights
from zone_search.clicks import PositionBasedModel
from zone_search.evaluation import evaluate, load_queries
from zone_search.highlight import highlight, snippet

ROOT = Path(__file__).resolve().parent
PRESETS = {
    "Proje (0,4 / 0,3 / 0,2 / 0,1)": (0.4, 0.3, 0.2, 0.1), "Eşit": (0.25, 0.25, 0.25, 0.25),
    "Sadece başlık": (1.0, 0.0, 0.0, 0.0), "Marka ağırlıklı": (0.3, 0.5, 0.15, 0.05),
    "Açıklama ağırlıklı": (0.2, 0.1, 0.6, 0.1), "Yorum ağırlıklı": (0.2, 0.1, 0.2, 0.5),
}
EXAMPLES = ["samsung telefon", "10.000 tl altı kablosuz kulaklık 4 yıldız üstü", "samsung telefon kılıfı",
            "gurultu engelleyen kulaklik", "iphone 15"]
ZONE_COLORS = dict(zip(ZONES, ("#257de0", "#f47230", "#00b894", "#f2a600")))
GRADES = {2: ("tam uygun", "#0a7d1c"), 1: ("kısmen uygun", "#8a6100"), 0: ("alakasız", "#b3261e")}

CSS = """<style>
.block-container {padding-top: 2.2rem; max-width: 1240px;}
h1 {font-size: 1.9rem !important; padding-bottom: .4rem !important;}
.product {padding: .85rem 0 .9rem; border-bottom: 1px solid #e6e8eb;}
.product .name {font-weight: 600; font-size: 1.02rem;}
.product .rank {color: #666; font-weight: 400; margin-right: .45rem;}
.product .meta {color: #444; font-size: .88rem; margin: .15rem 0 .3rem;}
.product .text {color: #555; font-size: .86rem; line-height: 1.45;}
.product mark {background: #fff0b8; color: inherit; padding: 0 1px; border-radius: 2px;}
.bar {display: flex; gap: 2px; height: 8px; margin: .5rem 0 .3rem; background: #eef0f3; border-radius: 4px; overflow: hidden;}
.legend {font-size: .8rem; color: #444;}
.legend i {display: inline-block; width: 9px; height: 9px; border-radius: 2px; margin: 0 .3rem 0 .7rem;}
.legend i:first-child {margin-left: 0;}
.tag {font-size: .78rem; font-weight: 600; margin-left: .5rem;}
</style>"""


@st.cache_resource(show_spinner="Katalog indeksleniyor…")
def get_engine() -> ZoneSearchEngine:
    return ZoneSearchEngine.from_file(ROOT / "data" / "products.csv")


@st.cache_data
def get_queries():
    return load_queries(ROOT / "data" / "queries.json")


def number(value: float, digits: int = 0) -> str:
    """Türkçe biçim: 12.345,67"""
    return f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def weight_picker(key: str, default: int = 0) -> ZoneWeights:
    """Hazır ayar + dört kaydırıcı. Toplam 1 olmak zorunda değildir; motor normalize eder."""
    preset = st.selectbox("Ağırlık ayarı", list(PRESETS), index=default, key=f"{key}-preset")
    cells = [*st.columns(2), *st.columns(2)]
    values = [cell.number_input(ZONE_LABELS[z], 0.0, 1.0, value, 0.05, key=f"{key}-{preset}-{z}")
              for cell, z, value in zip(cells, ZONES, PRESETS[preset])]
    if not any(values):
        st.error("En az bir ağırlık sıfırdan büyük olmalı.")
        st.stop()
    return ZoneWeights(*values).normalized()


def product_html(engine: ZoneSearchEngine, response: SearchResponse, result, note: str = "", details: bool = True) -> str:
    p, terms, pre = result.product, response.terms, engine.preprocessor
    html = (f'<div class="product"><div class="name"><span class="rank">{result.rank}</span>'
            f'{highlight(p.title, terms, pre)}{note}</div>'
            f'<div class="meta">{highlight(p.brand, terms, pre)} · {escape(p.category)} · <b>{number(p.price)} TL</b> · '
            f'★ {number(p.rating, 1)} ({number(p.review_count)} yorum) · skor {number(result.score, 3)}</div>')
    if details:
        html += (f'<div class="text">{snippet(p.description, terms, pre, 190)}</div>'
                 f'<div class="text">Yorumlar: {snippet(p.reviews, terms, pre, 150)}</div>')
        if result.contributions:
            total = sum(result.contributions.values()) or 1
            bar = "".join(f'<div style="width:{100 * v / total:.1f}%;background:{ZONE_COLORS[z]}"></div>'
                          for z, v in result.contributions.items() if v)
            legend = "".join(f'<i style="background:{ZONE_COLORS[z]}"></i>{ZONE_LABELS[z]} {number(v, 3)}'
                             for z, v in result.contributions.items())
            html += f'<div class="bar">{bar}</div><div class="legend">{legend}</div>'
    return html + "</div>"


def show_results(engine, response, notes: Optional[Mapping[int, str]] = None, details: bool = True) -> None:
    if not response.results:
        st.info("Bu sorgu ve filtrelerle eşleşen ürün yok. Filtreleri gevşetin veya sorguyu kısaltın.")
        return
    notes = notes or {}
    st.html("".join(product_html(engine, response, r, notes.get(r.product.product_id, ""), details)
                    for r in response.results))


def grade_notes(qrels, response) -> dict:
    """Test sorgusu sonuçlarının yanına alaka derecesini yazar."""
    def tag(grade: int) -> str:
        label, color = GRADES[grade]
        return f'<span class="tag" style="color:{color}">{label}</span>'
    return {r.product.product_id: tag(qrels.get(r.product.product_id, 0)) for r in response.results}


# --------------------------------------------------------------------- sekmeler
def search_tab(engine: ZoneSearchEngine, options: dict, filters: Filters) -> None:
    def use_example() -> None:
        if st.session_state.example:
            st.session_state.query = st.session_state.example

    st.session_state.setdefault("query", EXAMPLES[0])
    query = st.text_input("Ürün ara", key="query", placeholder="ör. 20.000 tl altı samsung telefon")
    st.pills("Örnek sorgular", EXAMPLES, key="example", on_change=use_example)
    try:
        response = engine.search(query, filters=filters, **options)
    except ValueError as exc:
        st.error(str(exc))
        return

    summary = f"{number(response.total)} ürün, {number(response.elapsed_ms, 1)} ms"
    if response.filters:
        summary += f"  |  Uygulanan filtre: {response.filters.describe()}"
    st.caption(summary)
    if not response.filters.categories:
        category_buttons(engine, response)

    main, side = st.columns([3, 1], gap="large")
    with main:
        show_results(engine, response)
    with side:
        facets = engine.parametric.facets(response.matched_ids)
        for title, key in (("Kategoriler", "category"), ("Markalar", "brand")):
            if facets[key]:
                st.dataframe(pd.DataFrame(facets[key][:8], columns=[title, "Ürün"]), hide_index=True, width="stretch")
    if response.results and options["ranker"] == "cosine" and response.terms:
        with st.expander("Skor nasıl hesaplandı?"):
            explain(engine, response, options["weights"])


def category_buttons(engine: ZoneSearchEngine, response: SearchResponse) -> None:
    """Olası kategorileri düğme olarak önerir. Kendiliğinden uygulamaz: E6'da otomatik filtre zarar vermiştir."""
    likely = [c for c, p in engine.classifier.posterior(response.terms)[:3] if p >= 0.1]
    if likely:
        with st.container(horizontal=True, vertical_alignment="center"):
            st.markdown("Kategoriye daralt:", width="content")
            for category in likely:
                st.button(category, key=f"narrow-{category}", type="tertiary", icon=":material/filter_alt:",
                          on_click=lambda c=category: st.session_state.update(categories=[c]))


def explain(engine: ZoneSearchEngine, response: SearchResponse, weights: ZoneWeights) -> None:
    chosen = st.selectbox("Ürün", response.results, format_func=lambda r: f"{r.rank}. {r.product.title}")
    rows = pd.DataFrame(engine.explain(response.query, chosen.product.product_id, weights))
    rows["zone"] = rows["zone"].map(ZONE_LABELS)
    st.latex(r"\text{skor}(q,d)=\sum_{z} g_z \sum_{t \in q \cap d_z} q_t \, d_{z,t}")
    st.dataframe(rows, hide_index=True, width="stretch", column_config={
        "zone": "Zone", "terim": "Terim", "tf": "tf",
        "idf": st.column_config.NumberColumn("idf", format="%.3f"),
        "q": st.column_config.NumberColumn("q (ltc)", format="%.3f", help="(1 + log tf)·idf, birim uzunluğa bölünmüş"),
        "d": st.column_config.NumberColumn("d (lnc)", format="%.3f", help="1 + log tf, zone'un uzunluğuna bölünmüş"),
        "g": st.column_config.NumberColumn("g", format="%.2f", help="zone ağırlığı"),
        "katkı": st.column_config.NumberColumn("g·q·d", format="%.4f")})
    st.markdown(f"Katkıların toplamı: **{number(rows['katkı'].sum(), 4)}**")


def compare_tab(engine: ZoneSearchEngine, options: dict, filters: Filters) -> None:
    query = st.text_input("Karşılaştırılacak sorgu", value="samsung", key="compare-query")
    labelled = {q.text: q for q in get_queries()}.get(query.strip().lower())
    responses = {}
    for name, column, default in zip("AB", st.columns(2, gap="large"), (0, 2)):
        with column:
            st.subheader(f"{name} ayarı")
            weights = weight_picker(f"compare-{name}", default)
            try:
                responses[name] = engine.search(query, filters=filters, **{**options, "weights": weights})
            except ValueError as exc:
                st.error(str(exc))
                return
    ids = {name: [r.product.product_id for r in resp.results] for name, resp in responses.items()}
    common = len(set(ids["A"]) & set(ids["B"]))
    st.caption(f"İki listede ortak ürün: {common} / {options['k']}"
               + ("" if labelled else ".  Alaka etiketi yalnızca test sorgularında gösterilir."))
    for name, column in zip("AB", st.columns(2, gap="large")):
        with column:
            if labelled:
                metrics = evaluate(ids[name], labelled.qrels)
                left, right = st.columns(2)
                left.metric("NDCG@10", number(metrics["NDCG@10"], 3))
                right.metric("Tahmini CTR@10", "%" + number(100 * PositionBasedModel().ctr(
                    [labelled.qrels.get(d, 0) for d in ids[name]]), 1))
            show_results(engine, responses[name], grade_notes(labelled.qrels, responses[name]) if labelled else None,
                         details=False)


def test_tab(engine: ZoneSearchEngine, options: dict) -> None:
    queries = get_queries()
    query = st.selectbox("Test sorgusu", queries, format_func=lambda q: f"{q.text}  ({q.type})")
    settings = {**options, "k": 10}
    response = engine.search(query.text, **settings)
    metrics = evaluate([r.product.product_id for r in response.results], query.qrels)
    for column, (name, value) in zip(st.columns(len(metrics)), metrics.items()):
        column.metric(name, number(value, 3))
    rows = []
    for name, values in PRESETS.items():
        ids = engine.ranked_ids(query.text, **{**settings, "weights": ZoneWeights(*values)})
        rows.append({"Ağırlık ayarı": name, **evaluate(ids, query.qrels),
                     "Tahmini CTR@10": PositionBasedModel().ctr([query.qrels.get(d, 0) for d in ids])})
    st.markdown("**Bu sorguda bütün ağırlık ayarları**")
    st.dataframe(pd.DataFrame(rows).round(3), hide_index=True, width="stretch")
    st.markdown("**Kenar çubuğundaki ayarla ilk 10 sonuç**")
    show_results(engine, response, grade_notes(query.qrels, response))


def experiments_tab() -> None:
    results, figures = ROOT / "results", ROOT / "docs" / "figures"
    sections = [
        ("Ağırlık ayarları ve yöntemler", "e1_agirlik_ayarlari", "e1_agirlik_ayarlari"),
        ("Ağırlık yüzeyi ve öğrenme", "e2_agirlik_yuzeyi", "e2_ogrenme_ozeti"),
        ("Sorgu tipleri", "e3_sorgu_tipi", "e3_sorgu_tipi"),
        ("İstatistiksel anlamlılık", "e4_anlamlilik", "e4_anlamlilik"),
        ("Tahmini tıklama oranı (CTR)", "e5_ctr", "e5_ctr"),
        ("Kategori filtresinin etkisi", None, "e6_kategori_filtresi"),
        ("Gürültüye dayanıklılık", "e7_gurultu_taramasi", "e7_tohum_kararliligi"),
        ("Ön işleme", None, "e8_on_isleme"),
        ("Ölçekleme", "e9_olcekleme", "e9_olcekleme"),
        ("Gerçek Amazon verisi (ESCI)", "e11_esci", "e11_esci"),
    ]
    if not (results / "e1_agirlik_ayarlari.csv").exists():
        st.warning("Deney sonuçları yok. Üretmek için terminalde `python main.py experiments` çalıştırın.")
        return
    title = st.selectbox("Deney", [s[0] for s in sections])
    _, figure, table = next(s for s in sections if s[0] == title)
    if figure:
        st.image(str(figures / f"{figure}.png"), width=860)
    st.dataframe(pd.read_csv(results / f"{table}.csv").round(3), hide_index=True, width="stretch")
    st.caption("Yorumlar için docs/DENEY_RAPORU.md dosyasına bakın.")


# ---------------------------------------------------------------- kenar çubuğu
def sidebar(engine: ZoneSearchEngine) -> tuple[dict, Filters]:
    with st.sidebar:
        st.subheader("Filtreler")
        categories = st.multiselect("Kategori", engine.parametric.categories, key="categories", placeholder="Tümü")
        brands = st.multiselect("Marka", engine.parametric.brands, placeholder="Tümü")
        low, high = st.columns(2)
        price_min = low.number_input("En düşük TL", min_value=0, value=None, step=500, placeholder="0")
        price_max = high.number_input("En yüksek TL", min_value=0, value=None, step=500, placeholder="sınırsız")
        rating = st.slider("En düşük puan", 0.0, 5.0, 0.0, 0.5, format="%.1f")
        st.subheader("Sıralama")
        weights = weight_picker("main")
        ranker = st.selectbox("Skorlama yöntemi", list(RANKERS), format_func=lambda name: RANKERS[name].label)
        if ranker in ("bm25", "flat_tfidf"):
            st.caption("Bu yöntem alan ayrımı yapmaz; ağırlıklar kullanılmaz.")
        quality = st.slider("Ürün puanının etkisi (λ)", 0.0, 0.5, 0.0, 0.05,
                            help="net skor = (1 − λ)·skor + λ·kalite. Kalite, yorum sayısına göre düzeltilmiş puandır.")
        k = st.slider("Sonuç sayısı", 5, 30, 10, 5)
    try:
        filters = Filters(price_min, price_max, rating or None, tuple(categories), tuple(brands))
    except ValueError as exc:
        st.error(str(exc))
        st.stop()
    return {"weights": weights, "ranker": ranker, "quality_weight": quality, "k": k}, filters


def main() -> None:
    st.set_page_config(page_title="Zone Arama", page_icon=":material/search:", layout="wide")
    st.html(CSS)
    engine = get_engine()
    st.title("Çok alanlı ürün arama motoru")
    options, filters = sidebar(engine)
    search, compare, test, experiments = st.tabs(["Arama", "Ağırlık karşılaştırma", "Test sorguları", "Deney sonuçları"])
    with search:
        search_tab(engine, options, filters)
    with compare:
        compare_tab(engine, options, filters)
    with test:
        test_tab(engine, options)
    with experiments:
        experiments_tab()


if __name__ == "__main__":
    main()
