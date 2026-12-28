"""
E11: gerçek veriyle doğrulama — Amazon Shopping Queries Dataset (ESCI).

Reddy vd. (2022), https://github.com/amazon-science/esci-data (Apache 2.0). Gerçek Amazon sorguları,
gerçek ürünler ve insan etiketleri içerir: E (tam), S (ikame), C (tamamlayıcı), I (alakasız).

Alan eşlemesi: başlık -> title, marka -> brand, madde imleri + açıklama -> description.
Veri setinde müşteri yorumu YOKTUR; reviews boş kalır ve ağırlığı hiçbir ürüne puan getirmez.

Depoda `data/esci_sample.json.xz` hazırdır (200 geliştirme + 500 test sorgusu). Yeniden üretmek için
yaklaşık 1,2 GB indirilir:

    python -m experiments.esci --prepare
"""
from __future__ import annotations

import argparse
import json
import lzma
import tempfile
import urllib.request
from pathlib import Path
from typing import Dict, List, Sequence

import numpy as np

from zone_search import Preprocessor, Product, ZoneSearchEngine, ZoneWeights
from zone_search.evaluation import average_precision, ndcg_at_k, precision_at_k, reciprocal_rank
from zone_search.learning import simplex_grid
from zone_search.significance import compare, holm

from .common import CONFIGS, DATA, PBM, PROJECT, column, write_csv

SAMPLE = DATA / "esci_sample.json.xz"
SOURCE = "https://media.githubusercontent.com/media/amazon-science/esci-data/main/shopping_queries_dataset/"
FILES = ("shopping_queries_dataset_examples.parquet", "shopping_queries_dataset_products.parquet")
SPLIT_SIZES = {"train": 200, "test": 500}
SEED = 42

LABELS = {"I": 0, "C": 1, "S": 2, "E": 3}
GAINS = (0.0, 0.01, 0.1, 1.0)          # veri setini yayımlayanların NDCG kazançları (I, C, S, E)
CLICK_GRADE = (0, 0, 1, 2)             # tıklama modeli 0-1-2 derece kullanır


# ------------------------------------------------------------------ veri hazırlama
def prepare(folder: Path) -> None:
    """Resmî dosyaları indirir, sorguları örnekler ve küçük örneklem dosyasını yazar."""
    import pandas as pd
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    for name in FILES:
        if not (folder / name).exists():
            print(f"indiriliyor: {name}")
            urllib.request.urlretrieve(SOURCE + name, folder / name)

    examples = pd.read_parquet(folder / FILES[0])
    examples = examples[(examples.product_locale == "us") & (examples.small_version == 1)]
    chosen = [pd.Series(sorted(examples[examples.split == split].query_id.unique())).sample(size, random_state=SEED)
              for split, size in SPLIT_SIZES.items()]
    examples = examples[examples.query_id.isin(pd.concat(chosen))]

    wanted, parts = pa.array(examples.product_id.unique()), []
    columns = ["product_id", "product_title", "product_brand", "product_bullet_point", "product_description",
               "product_locale"]
    for batch in pq.ParquetFile(folder / FILES[1]).iter_batches(batch_size=50_000, columns=columns):
        mask = pc.and_(pc.equal(batch["product_locale"], "us"), pc.is_in(batch["product_id"], value_set=wanted))
        parts.append(batch.filter(mask).to_pandas())
    products = pd.concat(parts).fillna("").sample(frac=1, random_state=SEED)   # doc_id etiketi ele vermesin
    ids = {asin: i for i, asin in enumerate(products.product_id, 1)}

    payload = {
        "source": "Amazon Shopping Queries Dataset (ESCI), Apache-2.0, https://github.com/amazon-science/esci-data",
        "products": [[p.product_id, p.product_title, p.product_brand,
                      f"{p.product_bullet_point}\n{p.product_description}".strip()] for p in products.itertuples()],
        "queries": [{"split": group.split.iloc[0], "query": group["query"].iloc[0],
                     "labels": {ids[a]: label for a, label in zip(group.product_id, group.esci_label)}}
                    for _, group in examples.groupby("query_id")],
    }
    with lzma.open(SAMPLE, "wt", encoding="utf-8", preset=9) as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(payload['products'])} ürün, {len(payload['queries'])} sorgu -> {SAMPLE.relative_to(DATA.parent)} "
          f"({SAMPLE.stat().st_size / 1e6:.1f} MB)")


# --------------------------------------------------------------------- değerlendirme
class RerankBench:
    """ESCI Görev 1: her sorgunun etiketli ürünlerini yeniden sıralar."""

    def __init__(self, engine: ZoneSearchEngine, queries: Sequence[dict]):
        self.engine = engine
        self.queries = [{"text": q["query"], "qrels": {int(d): LABELS[v] for d, v in q["labels"].items()}}
                        for q in queries]

    def scores(self, ranker: str, weights: ZoneWeights) -> List[Dict[int, float]]:
        return [self.engine.rankers[ranker].score(self.engine.preprocessor(q["text"]), weights, q["qrels"].keys())
                for q in self.queries]

    def zone_matrices(self, ranker: str) -> List[np.ndarray]:
        """Her sorgu için (etiketli ürün, zone) skor matrisi; ızgara aramayı hızlandırır."""
        out = []
        for q in self.queries:
            found = self.engine.rankers[ranker].zone_scores(self.engine.preprocessor(q["text"]), q["qrels"].keys())
            out.append(np.array([found.get(d, (0.0,) * 4) for d in sorted(q["qrels"])]))
        return out

    def evaluate(self, scores: List[Dict[int, float]]) -> List[Dict[str, float]]:
        """Hiç eşleşmeyen ürünler listenin sonuna eklenir; eşitlikte küçük doc_id önce gelir."""
        return [rerank_metrics(sorted(q["qrels"], key=lambda d: (-round(s.get(d, 0.0), 10), d)), q["qrels"])
                for q, s in zip(self.queries, scores)]

    def random(self, repeats: int = 20) -> List[Dict[str, float]]:
        """Rastgele sıralamanın beklenen başarımı (alt sınır)."""
        rng, rows = np.random.default_rng(SEED), []
        for q in self.queries:
            runs = [rerank_metrics(rng.permutation(sorted(q["qrels"])).tolist(), q["qrels"]) for _ in range(repeats)]
            rows.append({k: float(np.mean([r[k] for r in runs])) for k in runs[0]})
        return rows


def rerank_metrics(ranked: Sequence[int], qrels: Dict[int, int]) -> Dict[str, float]:
    exact = {d: 2 if g == LABELS["E"] else 0 for d, g in qrels.items()}
    return {
        "NDCG": ndcg_at_k(ranked, qrels, len(ranked), GAINS.__getitem__),
        "NDCG@10": ndcg_at_k(ranked, qrels, 10, GAINS.__getitem__),
        "MAP@10": average_precision(ranked, exact, 10),
        "P@5": precision_at_k(ranked, exact, 5),
        "MRR": reciprocal_rank(ranked, exact),
        "CTR@10": PBM.ctr([CLICK_GRADE[qrels[d]] for d in ranked]),
    }


def learn_grid(bench: RerankBench, ranker: str = "cosine") -> ZoneWeights:
    """Geliştirme sorgularında ortalama NDCG'yi en büyük yapan ağırlık (yorum zone'u boş, 0 alınır)."""
    matrices, gains = bench.zone_matrices(ranker), np.array(GAINS)
    grades = [gains[[q["qrels"][d] for d in sorted(q["qrels"])]] for q in bench.queries]

    def mean_ndcg(g: tuple) -> float:
        total = 0.0
        for m, gain in zip(matrices, grades):
            discount = 1 / np.log2(np.arange(2, len(gain) + 2))
            ideal = np.sort(gain)[::-1] @ discount
            total += gain[np.argsort(-np.round(m[:, :3] @ np.array(g), 10), kind="stable")] @ discount / ideal \
                if ideal else 0.0
        return total / len(matrices)

    return ZoneWeights(*max(simplex_grid(0.05, 3), key=mean_ndcg), 0.0)


def brand_in_query(bench: RerankBench) -> np.ndarray:
    """Sorguda, etiketli ürünlerinden birinin markası geçiyor mu?"""
    pre, products = bench.engine.preprocessor, bench.engine.products
    flags = []
    for q in bench.queries:
        terms = set(pre(q["text"]))
        brands = (set(pre(products[d].brand)) for d in q["qrels"])
        flags.append(any(b and b <= terms for b in brands))
    return np.array(flags)


def load_sample() -> Dict[str, object]:
    with lzma.open(SAMPLE, "rt", encoding="utf-8") as f:
        return json.load(f)


def run() -> Dict[str, object]:
    """Ağırlık ayarlarını ve referans yöntemleri 500 test sorgusunda karşılaştırır."""
    sample = load_sample()
    products = [Product(i, title, brand, text) for i, (_, title, brand, text) in enumerate(sample["products"], 1)]
    engine = ZoneSearchEngine(products, Preprocessor("snowball", language="en"))
    dev, test = (RerankBench(engine, [q for q in sample["queries"] if q["split"] == s]) for s in ("train", "test"))

    learned = learn_grid(dev)
    systems = {"Rastgele": test.random()}
    configs = {n: w for n, w in CONFIGS.items() if n != "Yorum ağırlıklı"}
    configs["Öğrenilmiş"] = learned
    for name, weights in configs.items():
        systems[f"Kosinüs WZS · {name}"] = test.evaluate(test.scores("cosine", weights))
    systems[f"Kısmi WZS · {PROJECT}"] = test.evaluate(test.scores("fractional", CONFIGS[PROJECT]))
    systems[f"Boole WZS · {PROJECT}"] = test.evaluate(test.scores("boolean", CONFIGS[PROJECT]))
    systems[f"BM25F · {PROJECT}"] = test.evaluate(test.scores("bm25f", CONFIGS[PROJECT]))
    for ranker in ("bm25", "flat_tfidf"):
        systems[engine.rankers[ranker].label] = test.evaluate(test.scores(ranker, CONFIGS[PROJECT]))

    baseline = f"Kosinüs WZS · {PROJECT}"
    base = column(systems[baseline], "NDCG")
    tests = {n: compare(column(rows, "NDCG"), base) for n, rows in systems.items() if n != baseline}
    adjusted = dict(zip(tests, holm([t.wilcoxon_p for t in tests.values()])))
    branded = brand_in_query(test)
    table = []
    for name, rows in systems.items():
        ndcg, t = column(rows, "NDCG"), tests.get(name)
        table.append({"sistem": name, **{k: column(rows, k).mean() for k in rows[0]},
                      "NDCG (markalı sorgu)": ndcg[branded].mean(), "NDCG (markasız)": ndcg[~branded].mean(),
                      "fark": t.mean_diff if t else 0.0, "GA alt": t.ci[0] if t else 0.0,
                      "GA üst": t.ci[1] if t else 0.0, "Holm p": adjusted.get(name, 1.0)})
    write_csv("e11_esci", table)
    return {"rows": table, "learned": str(learned), "products": len(products), "dev_queries": len(dev.queries),
            "test_queries": len(test.queries), "branded_queries": int(branded.sum()),
            "judgements": sum(len(q["qrels"]) for q in test.queries), "vocabulary": len(engine.index.postings)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ESCI örneklemini hazırlar veya deneyi çalıştırır.")
    parser.add_argument("--prepare", action="store_true", help="örneklemi resmî veriden yeniden üret (~1,2 GB indirir)")
    parser.add_argument("--cache", type=Path, default=Path(tempfile.gettempdir()) / "esci", help="indirme klasörü")
    args = parser.parse_args()
    if args.prepare:
        args.cache.mkdir(parents=True, exist_ok=True)
        prepare(args.cache)
    else:
        for row in run()["rows"]:
            print(f"{row['sistem']:36s} NDCG={row['NDCG']:.4f}  MRR={row['MRR']:.4f}  CTR@10={row['CTR@10']:.4f}")
