"""Etiketli Türkçe katalog üzerindeki deneyler (E1-E10)."""
from __future__ import annotations

import statistics
import time
from collections import defaultdict
from typing import Dict, List

import numpy as np
from scipy import stats

from data.generate_catalog import CatalogGenerator, NoiseConfig, build_queries, public_view
from data.vocabulary import ACCESSORIES
from zone_search import Filters, Preprocessor, Product, ZoneSearchEngine, ZoneWeights, load_catalog
from zone_search.clicks import USER_PROFILES, PositionBasedModel
from zone_search.evaluation import TestQuery, evaluate, load_queries, mean_metrics
from zone_search.learning import fit_least_squares, simplex_grid
from zone_search.preprocessing import fold
from zone_search.scoring import CosineZoneScorer
from zone_search.significance import bootstrap_ci, compare, holm

from .common import CONFIGS, DATA, PROJECT, ZONE_RANKERS, Bench, column, write_csv

NOISE_SEEDS = range(5)


def load_bench() -> Bench:
    return Bench(ZoneSearchEngine.from_file(DATA / "products.csv"), load_queries(DATA / "queries.json"))


# --------------------------------------------------------------------- E1, E3, E4
def e1_weight_configs(bench: Bench) -> List[dict]:
    """Altı ağırlık ayarı × dört zone'lu yöntem + iki zone'suz referans."""
    rows = []
    for ranker in (*ZONE_RANKERS, "bm25f"):
        for name, weights in CONFIGS.items():
            rows.append({"yöntem": bench.engine.rankers[ranker].label, "ayar": name, "ağırlık": str(weights),
                         **mean_metrics(bench.run(weights, ranker))})
    for ranker in ("bm25", "flat_tfidf"):
        rows.append({"yöntem": bench.engine.rankers[ranker].label, "ayar": "zone yok", "ağırlık": "-",
                     **mean_metrics(bench.run(CONFIGS[PROJECT], ranker))})
    return write_csv("e1_agirlik_ayarlari", rows)


def e3_query_types(bench: Bench) -> List[dict]:
    """Sorgu tipine göre NDCG@10 (kosinüs)."""
    types = list(dict.fromkeys(q.type for q in bench.queries))
    rows = []
    for name, weights in CONFIGS.items():
        ndcg = column(bench.run(weights), "NDCG@10")
        rows.append({"ayar": name, **{t: float(np.mean([v for v, q in zip(ndcg, bench.queries) if q.type == t]))
                                      for t in types}})
    return write_csv("e3_sorgu_tipi", rows)


def e4_significance(bench: Bench) -> List[dict]:
    """Her ayarın ve referansın Proje ağırlıklarına göre farkı; Holm ile düzeltilmiş Wilcoxon."""
    base = column(bench.run(CONFIGS[PROJECT]), "NDCG@10")
    systems = {name: column(bench.run(w), "NDCG@10") for name, w in CONFIGS.items() if name != PROJECT}
    for ranker in ("bm25f", "bm25", "flat_tfidf"):
        systems[bench.engine.rankers[ranker].label] = column(bench.run(CONFIGS[PROJECT], ranker), "NDCG@10")
    tests = {name: compare(values, base) for name, values in systems.items()}
    adjusted = holm([t.wilcoxon_p for t in tests.values()])
    return write_csv("e4_anlamlilik", [
        {"karşılaştırma": name, "fark": t.mean_diff, "GA alt": t.ci[0], "GA üst": t.ci[1], "kazanan": t.wins,
         "kaybeden": t.losses, "t p": t.t_p, "Wilcoxon p": t.wilcoxon_p, "Holm p": p,
         "anlamlı": "evet" if p < 0.05 else "hayır"}
        for (name, t), p in zip(tests.items(), adjusted)])


# ------------------------------------------------------------------------------ E2
def stratified_folds(queries: List[TestQuery], n_folds: int = 5, seed: int = 0) -> np.ndarray:
    """Her katta sorgu tiplerinin oranı aynı kalacak şekilde kat numaraları."""
    rng, by_type, folds = np.random.default_rng(seed), defaultdict(list), np.zeros(len(queries), int)
    for i, q in enumerate(queries):
        by_type[q.type].append(i)
    offset = 0
    for members in by_type.values():
        for j, i in enumerate(rng.permutation(members)):
            folds[i] = (j + offset) % n_folds
        offset += len(members)
    return folds


def least_squares_weights(bench: Bench, query_ids, ranker: str) -> ZoneWeights:
    """IIR 6.1.2: zone skorlarından alakaya (0/1) en küçük kareler. Her sorgu eşit ağırlıkta sayılır."""
    xs, ys = [], []
    for i in query_ids:
        c = bench.candidates(i, ranker)
        scale = 1 / np.sqrt(len(c.docs))
        xs.append(c.zone_scores * scale)
        ys.append((c.grades == 2) * scale)
    return ZoneWeights(*fit_least_squares(np.vstack(xs), np.concatenate(ys)))


def e2_learn_weights(bench: Bench) -> Dict[str, object]:
    """Ağırlık öğrenme: 286 noktalı ızgara ve en küçük kareler, 5 katlı çapraz doğrulama."""
    grid = [ZoneWeights(*g) for g in simplex_grid(0.1)]
    project, folds, n = grid.index(CONFIGS[PROJECT]), stratified_folds(bench.queries), len(bench.queries)
    summary, cv, info = [], [], {}
    for ranker in ("cosine", "fractional"):
        label = bench.engine.rankers[ranker].label
        table = np.array([[bench.ndcg(i, g, ranker) for i in range(n)] for g in grid])   # (ağırlık, sorgu)
        means = table.mean(axis=1)
        order = np.argsort(-means, kind="stable")
        learned = {"ızgara": np.zeros(n), "en küçük kareler": np.zeros(n)}
        for f in range(folds.max() + 1):
            train, test = np.flatnonzero(folds != f), np.flatnonzero(folds == f)
            best = int(table[:, train].mean(axis=1).argmax())
            ls = least_squares_weights(bench, train, ranker)
            learned["ızgara"][test] = table[best, test]
            learned["en küçük kareler"][test] = [bench.ndcg(i, ls, ranker) for i in test]
            cv.append({"yöntem": label, "kat": f + 1, "ızgara ağırlığı": str(grid[best]), "EKK ağırlığı": str(ls),
                       "ızgara eğitim": table[best, train].mean(), "ızgara test": table[best, test].mean(),
                       "EKK test": learned["en küçük kareler"][test].mean(),
                       "Proje test": table[project, test].mean()})
        summary.append({"yöntem": label, "ağırlık kaynağı": f"{PROJECT} (sabit)", "test NDCG@10": means[project],
                        "fark": 0.0, "GA alt": 0.0, "GA üst": 0.0, "Wilcoxon p": 1.0})
        for source, values in learned.items():
            t = compare(values, table[project])
            summary.append({"yöntem": label, "ağırlık kaynağı": source, "test NDCG@10": values.mean(),
                            "fark": t.mean_diff, "GA alt": t.ci[0], "GA üst": t.ci[1], "Wilcoxon p": t.wilcoxon_p})
        info[ranker] = {"best_weights": str(grid[order[0]]), "best_ndcg": float(means[order[0]]),
                        "project_ndcg": float(means[project]), "grid_size": len(grid),
                        "project_rank": int((means > means[project] + 1e-12).sum()) + 1,
                        "worst_ndcg": float(means.min()), "means": means}
    tested = [r for r in summary if r["fark"]]
    adjusted = dict(zip(map(id, tested), holm([r["Wilcoxon p"] for r in tested])))
    for r in summary:
        r["Holm p"] = adjusted.get(id(r), 1.0)
    write_csv("e2_capraz_dogrulama", cv)
    write_csv("e2_ogrenme_ozeti", summary)
    return {"grid": grid, "summary": summary, **info}


# ------------------------------------------------------------------------------ E5
def e5_click_models(bench: Bench) -> Dict[str, List[dict]]:
    """Tahmini CTR: dört kullanıcı modeli, sorgu bazlı bootstrap, konum yanlılığı duyarlılığı."""
    runs = {name: bench.run(w) for name, w in CONFIGS.items()}
    models = ["CTR@10", *(f"CTR {p}" for p in USER_PROFILES)]
    base = column(runs[PROJECT], "CTR@10")
    rows = []
    for name, run in runs.items():
        ctr = column(run, "CTR@10")
        low, high = bootstrap_ci(ctr - base) if name != PROJECT else (0.0, 0.0)
        rows.append({"ayar": name, "CTR@10 (PBM)": ctr.mean(), "fark": (ctr - base).mean(), "GA alt": low,
                     "GA üst": high, "bağıl fark %": 100 * (ctr.mean() / base.mean() - 1), "CTR@1": column(run, "CTR@1").mean(),
                     "Tıklamalı oturum@3": column(run, "Oturum@3").mean(),
                     **{m: column(run, m).mean() for m in models[1:]}, "ERR": column(run, "ERR").mean()})
    write_csv("e5_ctr", rows)

    grades = {name: _top_grades(bench, w) for name, w in CONFIGS.items()}
    sensitivity = []
    for eta in (0.0, 0.5, 1.0, 1.5, 2.0):
        model = PositionBasedModel(eta=eta)
        sensitivity.append({"η": eta, **{n: float(np.mean([model.ctr(g) for g in gs])) for n, gs in grades.items()}})
    write_csv("e5_eta_duyarliligi", sensitivity)

    reference = [column(runs[n], "NDCG@10").mean() for n in CONFIGS]
    agreement = [{"tıklama ölçüsü": m, "Kendall τ (NDCG sırasıyla)": float(stats.kendalltau(
        reference, [column(runs[n], m).mean() for n in CONFIGS]).statistic)} for m in ("CTR@1", *models, "Oturum@3", "ERR")]
    write_csv("e5_siralama_uyumu", agreement)
    curves = {n: np.mean([_padded(PositionBasedModel().click_probabilities(g)) for g in gs], axis=0)
              for n, gs in grades.items()}
    return {"rows": rows, "sensitivity": sensitivity, "agreement": agreement, "curves": curves}


def _top_grades(bench: Bench, weights: ZoneWeights) -> List[List[int]]:
    return [bench.candidates(i).grades[bench.top(i, weights)].tolist() for i in range(len(bench.queries))]


def _padded(values, k: int = 10) -> np.ndarray:
    return np.array([*values, *[0.0] * (k - len(values))])


# ------------------------------------------------------------------------------ E6
def e6_filters(bench: Bench) -> Dict[str, List[dict]]:
    """Kategori filtresinin başarıma, bütün filtrelerin gecikmeye etkisi."""
    engine = bench.engine
    known = [q for q in bench.queries if "category" in q.intent]

    def score(select) -> List[Dict[str, float]]:
        return [evaluate(engine.ranked_ids(q.text, filters=select(q)), q.qrels) for q in known]

    def automatic(threshold: float):
        def select(q):
            category = engine.classifier.predict(engine.preprocessor(q.text), threshold)
            return Filters(categories=(category,)) if category else None
        return select

    variants = {"filtre yok": lambda q: None, "kullanıcı seçer": lambda q: Filters(categories=(q.intent["category"],))}
    variants.update({f"otomatik (eşik {t})": automatic(t) for t in (0.5, 0.8, 0.95)})
    rows = []
    for name, select in variants.items():
        scored = score(select)
        metrics = mean_metrics(scored)
        model = mean_metrics([m for m, q in zip(scored, known) if q.type == "Model"])
        chosen = [select(q) for q in known]
        rows.append({"kategori filtresi": name, "NDCG@10": metrics["NDCG@10"],
                     "model sorguları NDCG@10": model["NDCG@10"], "P@10": metrics["P@10"],
                     "MRR": metrics["MRR"], "uygulanan": sum(c is not None for c in chosen),
                     "yanlış": sum(c is not None and c.categories[0] != q.intent["category"]
                                   for c, q in zip(chosen, known))})
    write_csv("e6_kategori_filtresi", rows)

    phone = ("Akıllı Telefon",)
    combos = {"filtre yok": None, "puan ≥ 4.5": Filters(min_rating=4.5), "fiyat ≤ 20.000": Filters(price_max=20000),
              "kategori": Filters(categories=phone),
              "kategori + fiyat + puan": Filters(price_max=20000, min_rating=4.5, categories=phone)}
    engine.ranked_ids("ısınma turu")
    latency = []
    for name, filters in combos.items():
        responses = [engine.search(q.text, filters=filters) for _ in range(20) for q in bench.queries]
        times = [r.elapsed_ms for r in responses]
        latency.append({"filtre": name, "ort. eşleşen ürün": statistics.mean(r.total for r in responses),
                        "ort. ms": statistics.mean(times), "p95 ms": float(np.percentile(times, 95))})
    write_csv("e6_filtre_gecikmesi", latency)
    return {"rows": rows, "latency": latency}


# ------------------------------------------------------------------------------ E7
def _generated_bench(seed: int, noise: NoiseConfig, accessories: bool = True) -> Bench:
    products = CatalogGenerator(seed=seed, noise=noise).generate()
    queries = [TestQuery(q["qid"], q["query"], q["type"], {int(d): g for d, g in q["qrels"].items()}, q["intent"])
               for q in build_queries(products)]
    if not accessories:
        products = [p for p in products if p["category"] not in ACCESSORIES]
        queries = [q for q in queries if q.type != "Aksesuar"]
    return Bench(ZoneSearchEngine([Product(**row) for row in public_view(products)]), queries)


def e7_robustness() -> Dict[str, List[dict]]:
    """Sonuçlar bizim seçtiğimiz tohuma ve gürültü oranlarına mı bağlı?"""
    sweeps = {"rival_review": (0.0, 0.15, 0.30, 0.45, 0.60), "brandless_title": (0.0, 0.2, 0.35, 0.5, 0.7)}
    rows = []
    for parameter, levels in sweeps.items():
        for level in levels:
            benches = [_generated_bench(100 + s, NoiseConfig(**{parameter: level})) for s in NOISE_SEEDS]
            for name, weights in CONFIGS.items():
                values = [column(b.run(weights), "NDCG@10").mean() for b in benches]
                rows.append({"parametre": parameter, "oran": level, "ayar": name,
                             "NDCG@10": statistics.mean(values), "std": statistics.stdev(values)})
    write_csv("e7_gurultu_taramasi", rows)

    ranks, scores = defaultdict(list), defaultdict(list)
    seeds = range(200, 220)
    for seed in seeds:
        bench = _generated_bench(seed, NoiseConfig())
        ndcg = {name: float(column(bench.run(w), "NDCG@10").mean()) for name, w in CONFIGS.items()}
        for name, value in ndcg.items():
            scores[name].append(value)
            ranks[name].append(1 + sum(v > value for v in ndcg.values()))
    stability = [{"ayar": n, "ort. NDCG@10": statistics.mean(scores[n]), "std": statistics.stdev(scores[n]),
                  "en az": min(scores[n]), "en çok": max(scores[n]), "birincilik": ranks[n].count(1),
                  "ort. sıra": statistics.mean(ranks[n]), "katalog": len(seeds)} for n in CONFIGS]
    write_csv("e7_tohum_kararliligi", stability)
    return {"rows": rows, "stability": stability, "causes": _title_only_gap()}


def _title_only_gap() -> List[dict]:
    """Yalnızca başlıkla aramanın geride kalması neden? Olası nedenler tek tek kaldırılır."""
    clean = NoiseConfig(brandless_title=0.0)
    variants = {"varsayılan katalog": (NoiseConfig(), True), "her başlıkta marka var": (clean, True),
                "aksesuar yok": (NoiseConfig(), False), "ikisi birden": (clean, False)}
    rows = []
    for name, (noise, accessories) in variants.items():
        benches = [_generated_bench(100 + s, noise, accessories) for s in NOISE_SEEDS]
        for group in ("bütün sorgular", "özellik içermeyen", "özellik içeren"):
            scores = {}
            for config in (PROJECT, "Sadece başlık"):
                values = [v for b in benches for v, q in zip(column(b.run(CONFIGS[config]), "NDCG@10"), b.queries)
                          if q.type != "Aksesuar" and (group == "bütün sorgular"
                                                       or ("özellik" in q.type.lower()) == (group == "özellik içeren"))]
                scores[config] = float(np.mean(values))
            rows.append({"katalog": name, "sorgu grubu": group, **scores, "fark": scores[PROJECT] - scores["Sadece başlık"]})
    return write_csv("e7_basligin_eksigi", rows)


# ------------------------------------------------------------------------------ E8
def e8_preprocessing(bench: Bench) -> Dict[str, List[dict]]:
    """Gövdeleme × harf katlama; normal ve Türkçe karaktersiz yazılmış sorgularla."""
    products = load_catalog(DATA / "products.csv")
    ascii_queries = [TestQuery(q.qid, fold(q.text), q.type, q.qrels, q.intent) for q in bench.queries]
    rows = []
    for stemmer in Preprocessor.STEMMERS:
        for folding in (True, False):
            engine = ZoneSearchEngine(products, Preprocessor(stemmer=stemmer, ascii_fold=folding))
            row = {"gövdeleme": stemmer, "harf katlama": "var" if folding else "yok",
                   "sözlük": len(engine.index.postings)}
            for label, queries in (("NDCG@10", bench.queries), ("NDCG@10 (ASCII sorgu)", ascii_queries)):
                row[label] = column(Bench(engine, queries).run(CONFIGS[PROJECT]), "NDCG@10").mean()
            row["Kısmi WZS NDCG@10"] = column(Bench(engine, bench.queries).run(
                CONFIGS[PROJECT], "fractional"), "NDCG@10").mean()
            rows.append(row)
    write_csv("e8_on_isleme", rows)

    ablation = []
    original = bench.engine.rankers["cosine"]
    for label, per_zone in (("ortak idf (varsayılan)", False), ("zone başına idf", True)):
        bench.engine.rankers["cosine"] = CosineZoneScorer(bench.engine.index, per_zone_idf=per_zone)
        fresh = Bench(bench.engine, bench.queries)
        for name in (PROJECT, "Eşit"):
            values = column(fresh.run(CONFIGS[name]), "NDCG@10")
            ablation.append({"idf": label, "ayar": name, "NDCG@10": values.mean(), "aksesuar NDCG@10": float(
                np.mean([v for v, q in zip(values, bench.queries) if q.type == "Aksesuar"]))})
    bench.engine.rankers["cosine"] = original
    return {"rows": rows, "idf": write_csv("e8_idf_ablasyonu", ablation)}


# ------------------------------------------------------------------------------ E9
def e9_latency(bench: Bench) -> Dict[str, List[dict]]:
    """Yöntemlerin gecikmesi ve katalog büyüdükçe indeksleme / arama süresi."""
    methods = []
    for name, ranker in bench.engine.rankers.items():
        times = [bench.engine.search(q.text, ranker=name).elapsed_ms for _ in range(20) for q in bench.queries]
        methods.append({"yöntem": ranker.label, "ort. ms": statistics.mean(times),
                        "medyan ms": statistics.median(times), "p95 ms": float(np.percentile(times, 95))})
    write_csv("e9_yontem_gecikmesi", methods)

    scaling = []
    for factor in (1, 3, 6, 12, 24):
        generator = CatalogGenerator(listings_per_model=12 * factor, accessories_per_model=4 * factor)
        products = [Product(**row) for row in public_view(generator.generate())]
        start = time.perf_counter()
        engine = ZoneSearchEngine(products)
        build = time.perf_counter() - start
        times = [engine.search(q.text).elapsed_ms for _ in range(3) for q in bench.queries]
        stat = engine.index.stats()
        scaling.append({"ürün": len(products), "indeksleme sn": build, "gönderim": stat["gönderim"],
                        "sözlük": stat["sözlük"], "ort. sorgu ms": statistics.mean(times),
                        "p95 sorgu ms": float(np.percentile(times, 95))})
    return {"methods": methods, "scaling": write_csv("e9_olcekleme", scaling)}


# ----------------------------------------------------------------------------- E10
def e10_quality(bench: Bench) -> List[dict]:
    """Statik kalite skoru ağırlığı λ: alaka kaybı karşılığında ilk sayfanın ortalama puanı."""
    engine, rows = bench.engine, []
    for lam in (0.0, 0.05, 0.1, 0.2, 0.3, 0.5):
        results = [engine.search(q.text, quality_weight=lam).results for q in bench.queries]
        metrics = mean_metrics([evaluate([r.product.product_id for r in rs], q.qrels)
                                for rs, q in zip(results, bench.queries)])
        rows.append({"λ": lam, "NDCG@10": metrics["NDCG@10"], "P@10": metrics["P@10"],
                     "ilk 10 ort. kalite (5 üzerinden)": 5 * statistics.mean(
                         engine.quality[r.product.product_id] for rs in results for r in rs)})
    return write_csv("e10_kalite_skoru", rows)


def noise_audit(bench: Bench) -> List[dict]:
    """İlk 10 sonuçta aksesuar sızması ve yanlış marka oranı (ana ürün aranan markalı sorgular)."""
    rows = []
    chosen = [i for i, q in enumerate(bench.queries)
              if q.intent.get("category") not in (None, *ACCESSORIES) and "brand" in q.intent]
    for name, weights in CONFIGS.items():
        leaked = wrong = shown = 0
        for i in chosen:
            for d in bench.candidates(i).docs[bench.top(i, weights)]:
                product = bench.engine.products[int(d)]
                accessory = product.category in ACCESSORIES
                leaked += accessory
                wrong += not accessory and product.brand not in (bench.queries[i].intent["brand"], "Diğer")
                shown += 1
        rows.append({"ayar": name, "aksesuar sızması %": 100 * leaked / shown, "yanlış marka %": 100 * wrong / shown})
    return write_csv("e3_hata_turleri", rows)
