"""
Deneysel karşılaştırma (tek komut):   python -m zone_search.experiments

Üretilen çıktılar:
  results/*.csv, results/summary.json   -> sayısal sonuçlar
  docs/figures/*.png                    -> raporda kullanılan grafikler

Deneyler
  E1  Ağırlık kombinasyonları × skorlayıcılar: P@k, MAP, MRR, NDCG, tahmini CTR, ERR
  E2  Ağırlık öğrenme: simpleks üzerinde ızgara arama + 2-katlı çapraz doğrulama, ısı haritası
  E3  Sorgu tipine göre başarım
  E4  İstatistiksel anlamlılık (eşleştirilmiş Wilcoxon ve t-testi, sorgu başına NDCG@10)
  E5  Gürültü analizi: aksesuar sızması ve yanlış marka oranı
  E6  Parametrik filtrelerin etkisi (kategori filtresi) ve filtreli gecikme
  E7  Tıklama modeli: konum-CTR eğrisi, simülasyon güven aralıkları, η duyarlılığı
  E8  Gövdeleme karşılaştırması (yok / Snowball / F5)
  E9  Gecikme ve indeks istatistikleri
  E10 Statik kalite skoru (ürün puanı) ağırlığı λ'nın etkisi
"""
from __future__ import annotations

import csv
import itertools
import json
import statistics
import time
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from . import Filters, Preprocessor, ZoneSearchEngine, ZoneWeights  # noqa: E402
from .click_model import (ClickModelParams, bootstrap_ci, err, pbm_expected_clicks,  # noqa: E402
                          pbm_expected_ctr, pbm_position_ctr, simulate_cascade)
from .evaluation import evaluate_run, load_queries, mean_metrics, precision_at_k  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"
FIGS = ROOT / "docs" / "figures"

ACCESSORY_CATS = {"Telefon Kılıfı", "Şarj Aleti", "Laptop Çantası", "Saat Kordonu"}

WEIGHT_CONFIGS = {
    "Hoca (0.4/0.3/0.2/0.1)": ZoneWeights(0.4, 0.3, 0.2, 0.1),
    "Eşit (0.25×4)": ZoneWeights(0.25, 0.25, 0.25, 0.25),
    "Sadece Başlık": ZoneWeights(1.0, 0.0, 0.0, 0.0),
    "Marka Ağırlıklı": ZoneWeights(0.3, 0.5, 0.15, 0.05),
    "Açıklama Ağırlıklı": ZoneWeights(0.2, 0.1, 0.6, 0.1),
    "Yorum Ağırlıklı": ZoneWeights(0.2, 0.1, 0.2, 0.5),
}
BASELINE = "Hoca (0.4/0.3/0.2/0.1)"
SCORER_LABELS = {"binary": "Boole WZS", "fractional": "Kısmi WZS", "cosine": "Kosinüs WZS (lnc.ltc)"}

plt.rcParams.update({"figure.dpi": 130, "font.size": 9, "axes.grid": True, "grid.alpha": 0.3,
                     "axes.spines.top": False, "axes.spines.right": False})


# ---------------------------------------------------------------------------
def _write_csv(name, rows, fields=None):
    RESULTS.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    fields = fields or list(rows[0].keys())
    with open(RESULTS / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})


def run_config(engine, queries, weights, scorer, k=10, filters_fn=None, quality_weight=0.0):
    """Tüm sorgular için sıralı listeleri, metrikleri ve tıklama tahminlerini döndürür."""
    per_q = []
    for q in queries:
        filt = filters_fn(q) if filters_fn else None
        ids = engine.ranked_ids(q["query"], weights=weights, scorer=scorer, k=k, filters=filt,
                                quality_weight=quality_weight)
        grades = [q["qrels"].get(d, 0) for d in ids]
        m = evaluate_run(ids, q["qrels"], k)
        m["CTR@3"] = pbm_expected_ctr(grades, k=3)   # mobilde ilk ekranda görünen 3 ürün
        m["CTR_PBM"] = pbm_expected_ctr(grades, k=k)
        m["Tık/Oturum"] = pbm_expected_clicks(grades, k=k)
        m["ERR"] = err(grades, k)
        per_q.append({"qid": q["qid"], "query": q["query"], "type": q["type"], "ids": ids,
                      "grades": grades, "metrics": m})
    return per_q


def summarize(per_q):
    return mean_metrics([p["metrics"] for p in per_q])


# ---------------------------------------------------------------------------
def e1_weight_configs(engine, queries):
    rows, runs = [], {}
    for scorer in engine.scorer_names:
        for name, w in WEIGHT_CONFIGS.items():
            pq = run_config(engine, queries, w, scorer)
            runs[(scorer, name)] = pq
            s = summarize(pq)
            rows.append({"skorlayıcı": scorer, "konfigürasyon": name, "ağırlıklar": w.label(), **s})
    _write_csv("e1_weight_configs.csv", rows)

    # Grafik: kosinüs ve kısmi skorlayıcı için NDCG@10 / MAP@10 / P@5
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.8), sharey=True)
    names = list(WEIGHT_CONFIGS)
    for ax, scorer in zip(axes, engine.scorer_names):
        sub = [r for r in rows if r["skorlayıcı"] == scorer]
        x = range(len(names))
        for j, (metric, off) in enumerate([("NDCG@10", -0.27), ("MAP@10", 0), ("P@5", 0.27)]):
            ax.bar([i + off for i in x], [r[metric] for r in sub], width=0.27, label=metric)
        ax.set_xticks(list(x))
        ax.set_xticklabels([n.split(" (")[0] for n in names], rotation=35, ha="right")
        ax.set_title(SCORER_LABELS[scorer])
        ax.set_ylim(0, 1)
    axes[0].set_ylabel("Skor")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper right", ncol=3, fontsize=8, frameon=False)
    fig.suptitle("E1 — Zone ağırlık kombinasyonlarına göre arama başarımı (46 sorgu)")
    fig.tight_layout()
    fig.savefig(FIGS / "e1_weight_configs.png")
    plt.close(fig)
    return rows, runs


def _simplex(step=0.1, n=4):
    m = round(1 / step)
    for c in itertools.product(range(m + 1), repeat=n - 1):
        if sum(c) <= m:
            yield tuple(x * step for x in c) + ((m - sum(c)) * step,)


def e2_learn_weights(engine, queries, scorer="cosine", step=0.1):
    """Simpleks üzerinde ızgara arama. 2-katlı çapraz doğrulama ile ezberleme kontrolü."""
    grid = list(_simplex(step))
    cache = {}

    def ndcg_of(wt, qs):
        key = (wt, tuple(q["qid"] for q in qs))
        if key not in cache:
            w = ZoneWeights(*[round(v, 3) for v in wt])
            cache[key] = statistics.mean(
                evaluate_run(engine.ranked_ids(q["query"], weights=w, scorer=scorer), q["qrels"])["NDCG@10"]
                for q in qs)
        return cache[key]

    folds = [[q for i, q in enumerate(queries) if i % 2 == 0], [q for i, q in enumerate(queries) if i % 2 == 1]]
    cv_rows = []
    for f in range(2):
        train, test = folds[f], folds[1 - f]
        best = max(grid, key=lambda wt: ndcg_of(wt, train))
        cv_rows.append({
            "fold": f + 1, "öğrenilen_ağırlık": ZoneWeights(*best).label(),
            "train_NDCG": ndcg_of(best, train), "test_NDCG": ndcg_of(best, test),
            "hoca_test_NDCG": ndcg_of((0.4, 0.3, 0.2, 0.1), test),
        })
    full_scores = sorted(((ndcg_of(wt, queries), wt) for wt in grid), reverse=True)
    best_full = full_scores[0][1]
    top10 = [{"sıra": i + 1, "ağırlık": ZoneWeights(*wt).label(), "NDCG@10": s}
             for i, (s, wt) in enumerate(full_scores[:10])]
    baseline_rank = 1 + [wt for _, wt in full_scores].index(
        min((wt for _, wt in full_scores), key=lambda wt: sum(abs(a - b) for a, b in zip(wt, (0.4, 0.3, 0.2, 0.1)))))
    _write_csv("e2_cv_learned_weights.csv", cv_rows)
    _write_csv("e2_grid_top10.csv", top10)

    # Isı haritası: yorum ağırlığı sabit 0.1, açıklama = 0.9 - başlık - marka
    vals = [round(i * step, 1) for i in range(int(0.9 / step) + 1)]
    import numpy as np
    H = np.full((len(vals), len(vals)), np.nan)
    for i, t in enumerate(vals):
        for j, b in enumerate(vals):
            d = round(0.9 - t - b, 1)
            if d >= -1e-9:
                H[j, i] = ndcg_of((t, b, max(d, 0.0), 0.1), queries)
    fig, ax = plt.subplots(figsize=(5.6, 4.6))
    im = ax.imshow(H, origin="lower", cmap="viridis", aspect="auto")
    ax.set_xticks(range(len(vals)))
    ax.set_xticklabels(vals)
    ax.set_yticks(range(len(vals)))
    ax.set_yticklabels(vals)
    ax.set_xlabel("Başlık ağırlığı (g_title)")
    ax.set_ylabel("Marka ağırlığı (g_brand)")
    ax.scatter([vals.index(0.4)], [vals.index(0.3)], marker="*", s=180, c="red", label="Hoca (0.4/0.3)")
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(False)
    fig.colorbar(im, ax=ax, label="NDCG@10")
    ax.set_title("E2 — NDCG@10 ısı haritası\n(yorum = 0.1 sabit, açıklama = 0.9 − başlık − marka)")
    fig.tight_layout()
    fig.savefig(FIGS / "e2_weight_heatmap.png")
    plt.close(fig)
    return {"cv": cv_rows, "top10": top10, "best_full": ZoneWeights(*best_full),
            "grid_size": len(grid), "baseline_rank_in_grid": baseline_rank}


def e3_by_query_type(runs, scorer="cosine"):
    rows = []
    types = ["brand_cat", "brand", "model", "cat_feat", "accessory"]
    tr = {"brand_cat": "Marka+Kategori", "brand": "Sadece Marka", "model": "Model Adı",
          "cat_feat": "Kategori+Özellik", "accessory": "Aksesuar"}
    for name in WEIGHT_CONFIGS:
        pq = runs[(scorer, name)]
        row = {"konfigürasyon": name}
        for t in types:
            vals = [p["metrics"]["NDCG@10"] for p in pq if p["type"] == t]
            row[tr[t]] = statistics.mean(vals) if vals else float("nan")
        rows.append(row)
    _write_csv("e3_by_query_type.csv", rows)
    fig, ax = plt.subplots(figsize=(10, 3.8))
    width = 0.13
    for i, r in enumerate(rows):
        ax.bar([j + (i - 2.5) * width for j in range(len(types))], [r[tr[t]] for t in types],
               width=width, label=r["konfigürasyon"].split(" (")[0])
    ax.set_xticks(range(len(types)))
    ax.set_xticklabels([tr[t] for t in types])
    ax.set_ylabel("NDCG@10")
    ax.set_ylim(0, 1.05)
    ax.legend(ncol=3, fontsize=7.5, loc="lower left")
    ax.set_title(f"E3 — Sorgu tipine göre NDCG@10 ({SCORER_LABELS[scorer]})")
    fig.tight_layout()
    fig.savefig(FIGS / "e3_by_query_type.png")
    plt.close(fig)
    return rows


def e4_significance(runs, scorer="cosine"):
    from scipy import stats
    base = [p["metrics"]["NDCG@10"] for p in runs[(scorer, BASELINE)]]
    rows = []
    for name in WEIGHT_CONFIGS:
        if name == BASELINE:
            continue
        other = [p["metrics"]["NDCG@10"] for p in runs[(scorer, name)]]
        diff = [o - b for o, b in zip(other, base)]
        nonzero = [d for d in diff if abs(d) > 1e-12]
        t = stats.ttest_rel(other, base)
        w = stats.wilcoxon(nonzero) if len(nonzero) >= 6 else None
        rows.append({
            "karşılaştırma": f"{name} − Hoca",
            "ortalama_fark": statistics.mean(diff),
            "kazanan_sorgu": sum(d > 1e-12 for d in diff),
            "kaybeden_sorgu": sum(d < -1e-12 for d in diff),
            "t_p": float(t.pvalue) if t.pvalue == t.pvalue else 1.0,
            "wilcoxon_p": float(w.pvalue) if w else 1.0,
            "anlamlı(p<0.05)": "Evet" if w and w.pvalue < 0.05 else "Hayır",
        })
    _write_csv("e4_significance.csv", rows)
    return rows


def e5_noise(engine, runs, queries, scorer="cosine"):
    intents = {q["qid"]: q for q in queries}
    brand_of = {}
    from data.generate_catalog import QUERY_SPECS  # noqa: WPS433 (veri üreticisindeki niyet bilgisi)
    for i, (_, qtype, params) in enumerate(QUERY_SPECS, 1):
        brand_of[f"Q{i:02d}"] = params.get("brand")
    rows = []
    for name in WEIGHT_CONFIGS:
        acc, wrong, n_acc, n_wrong = 0, 0, 0, 0
        for p in runs[(scorer, name)]:
            if p["type"] in ("brand_cat", "brand", "model"):
                prods = [engine.products[d] for d in p["ids"]]
                acc += sum(pr.category in ACCESSORY_CATS for pr in prods)
                n_acc += len(prods)
                b = brand_of[p["qid"]]
                wrong += sum(pr.brand != b for pr in prods)
                n_wrong += len(prods)
        rows.append({"konfigürasyon": name,
                     "aksesuar_sızma_oranı": acc / max(1, n_acc),
                     "yanlış_marka_oranı": wrong / max(1, n_wrong)})
    _write_csv("e5_noise.csv", rows)
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    x = range(len(rows))
    ax.bar([i - 0.2 for i in x], [r["aksesuar_sızma_oranı"] for r in rows], width=0.4, label="Aksesuar sızması")
    ax.bar([i + 0.2 for i in x], [r["yanlış_marka_oranı"] for r in rows], width=0.4, label="Yanlış marka")
    ax.set_xticks(list(x))
    ax.set_xticklabels([r["konfigürasyon"].split(" (")[0] for r in rows], rotation=25, ha="right")
    ax.set_ylabel("İlk 10 sonuçtaki oran")
    ax.legend(fontsize=8)
    ax.set_title("E5 — Marka/model sorgularında gürültü (Kosinüs WZS)")
    fig.tight_layout()
    fig.savefig(FIGS / "e5_noise.png")
    plt.close(fig)
    return rows


def e6_filters(engine, queries, scorer="cosine"):
    from data.generate_catalog import QUERY_SPECS
    intent_cat = {}
    for i, (_, qtype, params) in enumerate(QUERY_SPECS, 1):
        if "cat" in params:
            intent_cat[f"Q{i:02d}"] = params["cat"]
    sel = [q for q in queries if q["qid"] in intent_cat]
    w = WEIGHT_CONFIGS[BASELINE]
    no_f = run_config(engine, sel, w, scorer)
    with_f = run_config(engine, sel, w, scorer, filters_fn=lambda q: Filters(categories=(intent_cat[q["qid"]],)))
    rows = []
    for a, b in zip(no_f, with_f):
        rows.append({"qid": a["qid"], "sorgu": a["query"], "tip": a["type"],
                     "NDCG_filtresiz": a["metrics"]["NDCG@10"], "NDCG_kategori_filtreli": b["metrics"]["NDCG@10"],
                     "P@10_filtresiz": a["metrics"]["P@10"], "P@10_filtreli": b["metrics"]["P@10"]})
    _write_csv("e6_filters_per_query.csv", rows)
    summary = {
        "sorgu_sayısı": len(rows),
        "NDCG_filtresiz": statistics.mean(r["NDCG_filtresiz"] for r in rows),
        "NDCG_filtreli": statistics.mean(r["NDCG_kategori_filtreli"] for r in rows),
        "P@10_filtresiz": statistics.mean(r["P@10_filtresiz"] for r in rows),
        "P@10_filtreli": statistics.mean(r["P@10_filtreli"] for r in rows),
        "aksesuar_NDCG_filtresiz": statistics.mean(r["NDCG_filtresiz"] for r in rows if r["tip"] == "accessory"),
        "aksesuar_NDCG_filtreli": statistics.mean(r["NDCG_kategori_filtreli"] for r in rows if r["tip"] == "accessory"),
    }
    # Fiyat + puan filtrelerinin aday küme ve gecikme etkisi
    lat_rows = []
    combos = {
        "Filtre yok": None,
        "Kategori": Filters(categories=("Akıllı Telefon",)),
        "Fiyat ≤ 20.000": Filters(price_max=20000),
        "Puan ≥ 4.5": Filters(min_rating=4.5),
        "Kategori + Fiyat + Puan": Filters(categories=("Akıllı Telefon",), price_max=20000, min_rating=4.5),
    }
    for name, f in combos.items():
        times, matches = [], []
        for _ in range(20):
            for q in queries:
                r = engine.search(q["query"], filters=f, scorer=scorer)
                times.append(r.elapsed_ms)
                matches.append(r.total_matches)
        lat_rows.append({"filtre": name, "ort_eşleşme": statistics.mean(matches),
                         "ort_ms": statistics.mean(times),
                         "p95_ms": sorted(times)[int(0.95 * len(times)) - 1]})
    _write_csv("e6_filter_latency.csv", lat_rows)
    return rows, summary, lat_rows


def e7_click_model(runs, scorer="cosine"):
    names = list(WEIGHT_CONFIGS)
    # Konum-CTR eğrisi
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.6))
    for name in names:
        curves = [pbm_position_ctr(p["grades"]) for p in runs[(scorer, name)]]
        mean_curve = [statistics.mean(c[i] for c in curves if len(c) > i) for i in range(10)]
        ax[0].plot(range(1, 11), mean_curve, marker="o", ms=3, label=name.split(" (")[0])
    ax[0].set_xlabel("Sıra (i)")
    ax[0].set_ylabel("Beklenen CTR = θ_i · α(g_i)")
    ax[0].set_title("Konum bazlı beklenen tıklama oranı (PBM)")
    ax[0].legend(fontsize=7)
    ax[0].set_xticks(range(1, 11))

    # Simülasyon + bootstrap güven aralığı
    sim_rows = []
    for name in names:
        outcomes, sat = [], []
        for j, p in enumerate(runs[(scorer, name)]):
            s = simulate_cascade(p["grades"], n_sessions=500, seed=j)
            outcomes.extend(s["outcomes"])
            sat.append(s["satisfaction_rate"])
        lo, hi = bootstrap_ci(outcomes, n_boot=300)
        sim_rows.append({"konfigürasyon": name, "simüle_CTR": statistics.mean(outcomes), "CI_alt": lo,
                         "CI_üst": hi, "tatmin_oranı": statistics.mean(sat)})
    ctr3 = [statistics.mean(pbm_expected_ctr(p["grades"], k=3) for p in runs[(scorer, n)]) for n in names]
    for r, c in zip(sim_rows, ctr3):
        r["CTR@3_PBM"] = c
    ax[1].bar(range(len(names)), ctr3, color="#4C72B0", label="CTR@3 (PBM, ilk ekran)")
    ax[1].plot(range(len(names)), [r["tatmin_oranı"] for r in sim_rows], "o-", color="#DD8452",
               label="Tatmin oranı (Cascade simülasyonu)")
    for i, c in enumerate(ctr3):
        ax[1].text(i, c + 0.01, f"{c:.2f}", ha="center", fontsize=7)
    ax[1].set_xticks(range(len(names)))
    ax[1].set_xticklabels([n.split(" (")[0] for n in names], rotation=25, ha="right")
    ax[1].set_ylim(0.5, 1.02)
    ax[1].set_title("İlk 3 sonuçta tıklama ve kullanıcı tatmini")
    ax[1].legend(fontsize=7, loc="lower left")
    fig.suptitle("E7 — Tahmini tıklama oranı (CTR) analizi")
    fig.tight_layout()
    fig.savefig(FIGS / "e7_click_model.png")
    plt.close(fig)
    _write_csv("e7_ctr_simulation.csv", sim_rows)

    # η duyarlılığı: sonuçlar konum yanlılığı varsayımına bağlı mı?
    eta_rows = []
    for eta in (0.5, 1.0, 1.5):
        params = ClickModelParams(eta=eta)
        row = {"η": eta}
        for name in names:
            row[name] = statistics.mean(pbm_expected_ctr(p["grades"], params) for p in runs[(scorer, name)])
        eta_rows.append(row)
    _write_csv("e7_eta_sensitivity.csv", eta_rows)
    return sim_rows, eta_rows


def e8_stemming(queries):
    rows = []
    for st in Preprocessor.STEMMERS:
        eng = ZoneSearchEngine.from_file(DATA / "products.csv", preprocessor=Preprocessor(stemmer=st))
        for scorer in ("fractional", "cosine"):
            s = summarize(run_config(eng, queries, WEIGHT_CONFIGS[BASELINE], scorer))
            rows.append({"gövdeleme": st, "skorlayıcı": scorer, "sözlük_boyutu": eng.zone_index.stats()["vocabulary"],
                         "NDCG@10": s["NDCG@10"], "MAP@10": s["MAP@10"], "P@10": s["P@10"], "MRR": s["MRR"]})
    _write_csv("e8_stemming.csv", rows)
    return rows


def e9_latency(engine, queries):
    rows = []
    for scorer in engine.scorer_names:
        times = []
        for _ in range(30):
            for q in queries:
                times.append(engine.search(q["query"], scorer=scorer).elapsed_ms)
        times.sort()
        rows.append({"skorlayıcı": scorer, "ort_ms": statistics.mean(times),
                     "medyan_ms": times[len(times) // 2], "p95_ms": times[int(0.95 * len(times)) - 1],
                     "sorgu/sn": 1000 / statistics.mean(times)})
    _write_csv("e9_latency.csv", rows)
    return rows


def e10_quality(engine, queries, scorer="cosine"):
    rows = []
    for lam in (0.0, 0.1, 0.2, 0.3, 0.5):
        pq = run_config(engine, queries, WEIGHT_CONFIGS[BASELINE], scorer, quality_weight=lam)
        s = summarize(pq)
        avg_rating = statistics.mean(
            statistics.mean(engine.products[d].rating for d in p["ids"]) for p in pq if p["ids"])
        rows.append({"λ": lam, "NDCG@10": s["NDCG@10"], "P@10": s["P@10"], "CTR_PBM": s["CTR_PBM"],
                     "ilk10_ort_puan": avg_rating})
    _write_csv("e10_quality_weight.csv", rows)
    return rows


def precision_curves(runs, scorer="cosine"):
    fig, ax = plt.subplots(figsize=(6, 3.6))
    for name in WEIGHT_CONFIGS:
        pq = runs[(scorer, name)]
        curve = [statistics.mean(precision_at_k(p["ids"], _qrels_cache[p["qid"]], k)
                                 for p in pq) for k in range(1, 11)]
        ax.plot(range(1, 11), curve, marker="o", ms=3, label=name.split(" (")[0])
    ax.set_xlabel("k")
    ax.set_ylabel("P@k (yalnızca tam alakalı, g=2)")
    ax.set_xticks(range(1, 11))
    ax.set_ylim(0, 1.02)
    ax.legend(fontsize=7)
    ax.set_title("Arama hassasiyeti: P@k eğrileri (Kosinüs WZS)")
    fig.tight_layout()
    fig.savefig(FIGS / "precision_at_k.png")
    plt.close(fig)


_qrels_cache: dict = {}


def main():
    FIGS.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    queries = load_queries(DATA / "queries.json")
    _qrels_cache.update({q["qid"]: q["qrels"] for q in queries})
    engine = ZoneSearchEngine.from_file(DATA / "products.csv")
    print(f"İndeks hazır: {engine.zone_index.stats()['documents']} ürün, {engine.build_ms:.1f} ms")

    e1_rows, runs = e1_weight_configs(engine, queries)
    print("E1 tamam")
    e2 = e2_learn_weights(engine, queries)
    print("E2 tamam:", e2["best_full"].label())
    e3 = e3_by_query_type(runs)
    e4 = e4_significance(runs)
    e5 = e5_noise(engine, runs, queries)
    e6_rows, e6_sum, e6_lat = e6_filters(engine, queries)
    print("E3-E6 tamam")
    e7_sim, e7_eta = e7_click_model(runs)
    e8 = e8_stemming(queries)
    e9 = e9_latency(engine, queries)
    e10 = e10_quality(engine, queries)
    precision_curves(runs)
    print("E7-E10 tamam")

    # Öğrenilen ağırlığı E1 tablosuna ekle (tüm skorlayıcılar için)
    learned = e2["best_full"]
    learned_rows = []
    for scorer in engine.scorer_names:
        s = summarize(run_config(engine, queries, learned, scorer))
        learned_rows.append({"skorlayıcı": scorer, "konfigürasyon": "Öğrenilmiş (ızgara arama)",
                             "ağırlıklar": learned.label(), **s})
    _write_csv("e1_weight_configs.csv", e1_rows + learned_rows)

    summary = {
        "index": engine.zone_index.stats(), "build_ms": engine.build_ms, "n_queries": len(queries),
        "e1": e1_rows + learned_rows, "e2": {k: (v.label() if isinstance(v, ZoneWeights) else v) for k, v in e2.items()},
        "e3": e3, "e4": e4, "e5": e5, "e6_summary": e6_sum, "e6_latency": e6_lat,
        "e7_simulation": e7_sim, "e7_eta": e7_eta, "e8": e8, "e9": e9, "e10": e10,
        "runtime_s": time.time() - t0,
    }
    with open(RESULTS / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1, default=float)
    print(f"Bitti ({summary['runtime_s']:.1f} sn). Sonuçlar: results/, grafikler: docs/figures/")


if __name__ == "__main__":
    main()
