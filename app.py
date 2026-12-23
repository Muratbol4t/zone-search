"""
Streamlit web demo arayüzü.

Çalıştırma:  streamlit run app.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from zone_search import Filters, ZoneSearchEngine, ZoneWeights
from zone_search.catalog import ZONE_LABELS_TR, ZONES
from zone_search.click_model import err, pbm_expected_ctr
from zone_search.evaluation import evaluate_run, load_queries
from zone_search.highlight import highlight, snippet

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Zone Search — E-Ticaret Ürün Arama", page_icon="🔎", layout="wide")

PRESETS = {
    "Hoca (0.4 / 0.3 / 0.2 / 0.1)": (0.4, 0.3, 0.2, 0.1),
    "Eşit (0.25 × 4)": (0.25, 0.25, 0.25, 0.25),
    "Sadece Başlık": (1.0, 0.0, 0.0, 0.0),
    "Marka Ağırlıklı": (0.3, 0.5, 0.15, 0.05),
    "Açıklama Ağırlıklı": (0.2, 0.1, 0.6, 0.1),
    "Yorum Ağırlıklı": (0.2, 0.1, 0.2, 0.5),
}
SCORERS = {"cosine": "Kosinüs WZS (lnc.ltc)", "fractional": "Kısmi WZS", "binary": "Boole WZS (klasik)"}
ZONE_COLORS = {"title": "#4C72B0", "brand": "#DD8452", "description": "#55A868", "reviews": "#C44E52"}

st.markdown("""
<style>
mark {background:#ffe58f; padding:0 2px; border-radius:3px;}
.card {border:1px solid #e6e6e6; border-radius:10px; padding:12px 16px; margin-bottom:10px;}
.meta {color:#666; font-size:0.86rem;}
.bar {display:flex; height:10px; border-radius:5px; overflow:hidden; margin-top:6px; background:#f2f2f2;}
.small {font-size:0.82rem; color:#555;}
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def get_engine() -> ZoneSearchEngine:
    return ZoneSearchEngine.from_file(ROOT / "data" / "products.csv")


@st.cache_data
def get_queries():
    return load_queries(ROOT / "data" / "queries.json")


engine = get_engine()


def weight_controls(key: str, default_preset: str = "Hoca (0.4 / 0.3 / 0.2 / 0.1)") -> ZoneWeights:
    preset = st.selectbox("Hazır ağırlık seti", list(PRESETS), index=list(PRESETS).index(default_preset), key=f"{key}_p")
    vals = PRESETS[preset]
    row1, row2 = st.columns(2), st.columns(2)
    cells = [row1[0], row1[1], row2[0], row2[1]]
    w = [cells[i].number_input(ZONE_LABELS_TR[z], 0.0, 1.0, float(vals[i]), 0.05, key=f"{key}_{z}_{preset}")
         for i, z in enumerate(ZONES)]
    if sum(w) == 0:
        st.error("En az bir ağırlık sıfırdan büyük olmalı.")
        st.stop()
    zw = ZoneWeights(*w)
    if abs(sum(w) - 1) > 1e-6:
        st.caption(f"Toplam {sum(w):.2f}; normalize edildi → {zw.normalized().label()}")
    return zw


def render_results(resp, show_explain=True, grades=None):
    if not resp.results:
        st.info("Sonuç bulunamadı. Filtreleri gevşetmeyi deneyin.")
        return
    for r in resp.results:
        p = r.product
        bar = "".join(
            f'<div title="{ZONE_LABELS_TR[z]}: {r.contributions.get(z, 0):.3f}" '
            f'style="width:{100 * r.contributions.get(z, 0) / max(r.score, 1e-9) if resp.terms else 0:.1f}%;'
            f'background:{ZONE_COLORS[z]}"></div>' for z in ZONES)
        grade_txt = ""
        if grades is not None:
            g = grades.get(p.product_id, 0)
            grade_txt = {2: " · ✅ tam alakalı", 1: " · 🟡 kısmen alakalı", 0: " · ❌ alakasız"}[g]
        body = (f'<div class="card"><b>{r.rank}. {highlight(p.title, resp.terms, engine.pre)}</b>'
                f'<div class="meta">Marka: <b>{highlight(p.brand, resp.terms, engine.pre)}</b> · {p.category} · '
                f'<b>{p.price:,.0f} TL</b> · ★ {p.rating} ({p.review_count} değerlendirme) · skor {r.score:.4f}{grade_txt}</div>'
                f'<div class="small">{snippet(p.description, resp.terms, engine.pre, 180)}</div>'
                f'<div class="small">💬 {snippet(p.reviews, resp.terms, engine.pre, 140)}</div>')
        if show_explain and resp.terms:
            body += f'<div class="bar">{bar}</div><div class="small">' + " · ".join(
                f'<span style="color:{ZONE_COLORS[z]}">■</span> {ZONE_LABELS_TR[z]} s={r.zone_scores[z]:.2f}'
                f' → {r.contributions[z]:.3f}' for z in ZONES) + "</div>"
        st.markdown(body + "</div>", unsafe_allow_html=True)


# ------------------------------------------------------------------ kenar çubuğu
with st.sidebar:
    st.header("⚙️ Sıralama ayarları")
    scorer = st.radio("Zone skorlayıcı (s_i)", list(SCORERS), format_func=SCORERS.get)
    weights = weight_controls("main")
    quality = st.slider("Ürün puanı etkisi λ (statik kalite)", 0.0, 0.5, 0.0, 0.05,
                        help="net_skor = (1−λ)·WZS + λ·(puan/5)")
    k = st.slider("Sonuç sayısı (k)", 5, 30, 10)
    st.header("🔎 Parametrik filtreler")
    cats = st.multiselect("Kategori", engine.param_index.categories, placeholder="Tüm kategoriler")
    lo, hi = engine.param_index.price_bounds
    price = st.slider("Fiyat aralığı (TL)", float(lo), float(hi), (float(lo), float(hi)), step=50.0)
    min_rating = st.slider("Minimum puan", 0.0, 5.0, 0.0, 0.1)

filters = Filters(
    price_min=price[0] if price[0] > lo else None,
    price_max=price[1] if price[1] < hi else None,
    categories=tuple(cats) or None,
    min_rating=min_rating or None,
)

st.title("🔎 Çok Alanlı (Zone) E-Ticaret Ürün Arama Motoru")
st.caption(f"{engine.zone_index.N} ürün · {engine.zone_index.stats()['vocabulary']} terim · "
           f"indeks {engine.build_ms:.0f} ms'de kuruldu · score(q,d) = Σ gᵢ·sᵢ(q,d)")

tab_search, tab_compare, tab_eval, tab_exp = st.tabs(
    ["Arama", "Ağırlık Karşılaştırma", "Test Sorguları", "Deney Sonuçları"])

with tab_search:
    query = st.text_input("Ürün ara", value="samsung telefon", placeholder="ör. kablosuz kulaklık, iphone 15, oled televizyon")
    resp = engine.search(query, weights=weights, filters=filters, k=k, scorer=scorer, quality_weight=quality)
    st.caption(f"Terimler: {resp.terms} · {resp.total_matches} eşleşme · {resp.elapsed_ms:.2f} ms")
    render_results(resp)

with tab_compare:
    st.write("Aynı sorgunun iki farklı ağırlık setiyle nasıl sıralandığını yan yana görün.")
    q2 = st.text_input("Sorgu", value="samsung", key="cmpq")
    ca, cb = st.columns(2)
    with ca:
        st.subheader("A")
        wa = weight_controls("A")
        ra = engine.search(q2, weights=wa, filters=filters, k=k, scorer=scorer)
    with cb:
        st.subheader("B")
        wb = weight_controls("B", "Sadece Başlık")
        rb = engine.search(q2, weights=wb, filters=filters, k=k, scorer=scorer)
    ids_a = [r.product.product_id for r in ra.results]
    ids_b = [r.product.product_id for r in rb.results]
    overlap = len(set(ids_a) & set(ids_b))
    st.metric("Ortak sonuç sayısı (ilk k)", f"{overlap} / {k}")
    with ca:
        render_results(ra, show_explain=False)
    with cb:
        render_results(rb, show_explain=False)

with tab_eval:
    queries = get_queries()
    labels = [f"{q['qid']} · {q['query']}  ({q['type']})" for q in queries]
    sel = st.selectbox("Test sorgusu", labels)
    q = queries[labels.index(sel)]
    r = engine.search(q["query"], weights=weights, k=10, scorer=scorer, quality_weight=quality)
    ids = [x.product.product_id for x in r.results]
    grades = [q["qrels"].get(d, 0) for d in ids]
    m = evaluate_run(ids, q["qrels"])
    cols = st.columns(6)
    for col, (name, val) in zip(cols, [("NDCG@10", m["NDCG@10"]), ("AP@10", m["AP@10"]), ("P@5", m["P@5"]),
                                       ("RR", m["RR"]), ("CTR (PBM)", pbm_expected_ctr(grades)), ("ERR", err(grades))]):
        col.metric(name, f"{val:.3f}")
    st.caption("Alakalılık: 2 = tam istenen ürün, 1 = kısmen alakalı, 0 = alakasız")
    render_results(r, grades=q["qrels"])

with tab_exp:
    res = ROOT / "results"
    figs = ROOT / "docs" / "figures"
    if not (res / "summary.json").exists():
        st.warning("Önce deneyleri çalıştırın:  python -m zone_search.experiments")
    else:
        summary = json.loads((res / "summary.json").read_text(encoding="utf-8"))
        st.subheader("E1 — Ağırlık kombinasyonları")
        df = pd.read_csv(res / "e1_weight_configs.csv")
        st.dataframe(df[["skorlayıcı", "konfigürasyon", "ağırlıklar", "NDCG@10", "MAP@10", "P@5", "P@10",
                         "MRR", "CTR@3", "CTR_PBM", "ERR"]], hide_index=True, width="stretch")
        for name, cap in [("e1_weight_configs.png", ""), ("e2_weight_heatmap.png", "Ağırlık ısı haritası"),
                          ("e3_by_query_type.png", ""), ("e5_noise.png", ""), ("e7_click_model.png", ""),
                          ("precision_at_k.png", "")]:
            if (figs / name).exists():
                st.image(str(figs / name), caption=cap or None)
        st.subheader("E4 — İstatistiksel anlamlılık")
        st.dataframe(pd.read_csv(res / "e4_significance.csv"), hide_index=True, width="stretch")
        st.subheader("E6 — Parametrik filtre etkisi")
        st.json(summary["e6_summary"])
