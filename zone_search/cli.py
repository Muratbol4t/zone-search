"""Komut satırı arayüzü: search, compare, explain, evaluate, stats, index."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional, Sequence

from .catalog import ZONE_LABELS, ZONES
from .engine import SearchResponse, ZoneSearchEngine
from .evaluation import evaluate, load_queries, mean_metrics
from .index import ZoneIndex
from .parametric import Filters
from .scoring import RANKERS, ZoneWeights

DATA = Path(__file__).resolve().parent.parent / "data"
_WEIGHT_NAMES = ("BAŞLIK", "MARKA", "AÇIKLAMA", "YORUM")


def print_response(response: SearchResponse, explain: bool = False) -> None:
    """Sonuç listesini yazdırır."""
    note = f" (otomatik kategori: {response.predicted_category})" if response.predicted_category else ""
    print(f"'{response.query}'  →  terimler: {' '.join(response.terms) or '-'}")
    print(f"filtre: {response.filters.describe()}{note}  |  {response.total} ürün, {response.elapsed_ms:.1f} ms\n")
    if not response.results:
        print("  Sonuç yok. Filtreleri gevşetin veya sorguyu kısaltın.")
    for r in response.results:
        p = r.product
        price = f"{p.price:,.0f}".replace(",", ".")
        print(f"{r.rank:3d}. {p.title}\n     {p.brand} · {p.category} · {price} TL · ★ {p.rating} "
              f"({p.review_count} yorum) · skor {r.score:.4f}")
        if explain and r.contributions:
            print("     " + "  ".join(f"{ZONE_LABELS[z]} {r.zone_scores[z]:.2f}→{r.contributions[z]:.3f}" for z in ZONES))


def cmd_search(engine: ZoneSearchEngine, args) -> None:
    filters = Filters(args.price_min, args.price_max, args.min_rating, tuple(args.category or ()),
                      tuple(args.brand or ()))
    for value, known, label in ((filters.categories, engine.parametric.categories, "kategori"),
                                (filters.brands, engine.parametric.brands, "marka")):
        for unknown in set(value) - set(known):
            raise ValueError(f"Bilinmeyen {label}: {unknown!r}. Seçenekler: {', '.join(known)}")
    print_response(engine.search(args.query, ZoneWeights(*args.weights), filters, args.k, args.ranker,
                                 args.quality, args.auto_category), args.explain)


def cmd_compare(engine: ZoneSearchEngine, args) -> None:
    a, b = (engine.search(args.query, ZoneWeights(*w), k=args.k, ranker=args.ranker) for w in (args.a, args.b))
    for name, weights, response in (("A", args.a, a), ("B", args.b, b)):
        print(f"[{name}] ağırlıklar {ZoneWeights(*weights)}")
        for r in response.results:
            print(f"  {r.rank:2d}. {r.product.title}  [{r.product.brand}]  {r.score:.4f}")
        print()
    common = {r.product.product_id for r in a.results} & {r.product.product_id for r in b.results}
    print(f"Ortak sonuç: {len(common)} / {args.k}")


def cmd_explain(engine: ZoneSearchEngine, args) -> None:
    weights = ZoneWeights(*args.weights)
    product_id = args.product or next((r.product.product_id for r in engine.search(args.query, weights, k=1).results), None)
    if product_id is None:
        raise ValueError("Sorguyla eşleşen ürün yok.")
    if product_id not in engine.products:
        raise ValueError(f"Ürün bulunamadı: {product_id}")
    rows = engine.explain(args.query, product_id, weights)
    print(f"{engine.products[product_id].title}  (ürün {product_id})\n")
    print(f"{'zone':<10}{'terim':<12}{'tf':>3}{'idf':>8}{'q':>8}{'d':>8}{'g':>7}{'g·q·d':>9}")
    for r in rows:
        print(f"{ZONE_LABELS[r['zone']]:<10}{r['terim']:<12}{r['tf']:>3}{r['idf']:>8.3f}{r['q']:>8.3f}{r['d']:>8.3f}"
              f"{r['g']:>7.2f}{r['katkı']:>9.4f}")
    print(f"\nskor = Σ g·q·d = {sum(r['katkı'] for r in rows):.4f}")


def cmd_evaluate(engine: ZoneSearchEngine, args) -> None:
    queries, weights = load_queries(args.queries), ZoneWeights(*args.weights)
    rows = [evaluate(engine.ranked_ids(q.text, weights=weights, ranker=args.ranker), q.qrels) for q in queries]
    print(f"{RANKERS[args.ranker].label}, ağırlıklar {weights}, {len(queries)} test sorgusu")
    if args.verbose:
        for q, row in zip(queries, rows):
            print(f"  {q.qid} {q.text:<34}{q.type:<20} NDCG@10={row['NDCG@10']:.3f}  P@10={row['P@10']:.2f}")
    print("  " + "   ".join(f"{name} {value:.4f}" for name, value in mean_metrics(rows).items()))


def cmd_stats(engine: ZoneSearchEngine, args) -> None:
    for key, value in engine.index.stats().items():
        print(f"{key:<18}{value}")
    low, high = engine.parametric.price_bounds
    print(f"{'fiyat aralığı':<18}{low:,.0f} - {high:,.0f} TL".replace(",", "."))
    print(f"{'kategoriler':<18}{', '.join(engine.parametric.categories)}")


def cmd_index(engine: ZoneSearchEngine, args) -> None:
    engine.index.save(args.out)
    print(f"İndeks yazıldı: {args.out} ({Path(args.out).stat().st_size / 1024:.0f} KB). Kullanmak için: --index {args.out}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python main.py", description="Çok alanlı e-ticaret ürün araması")
    parser.add_argument("--catalog", default=DATA / "products.csv", help="ürün kataloğu (.csv veya .json)")
    parser.add_argument("--index", help="önceden kaydedilmiş indeks dosyası")
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name: str, handler, text: str, query: bool = False, weights: bool = False, ranker: bool = False):
        cmd = sub.add_parser(name, help=text, description=text)
        cmd.set_defaults(handler=handler)
        if query:
            cmd.add_argument("query", help='ör. "20.000 tl altı samsung telefon"')
        if weights:
            cmd.add_argument("--weights", type=float, nargs=4, default=(0.4, 0.3, 0.2, 0.1), metavar=_WEIGHT_NAMES)
        if ranker:
            cmd.add_argument("--ranker", choices=list(RANKERS), default="cosine", help="skorlama yöntemi")
        return cmd

    cmd = add("search", cmd_search, "ürün arar", query=True, weights=True, ranker=True)
    cmd.add_argument("--price-min", type=float)
    cmd.add_argument("--price-max", type=float)
    cmd.add_argument("--min-rating", type=float)
    cmd.add_argument("--category", action="append", help="birden çok kez verilebilir")
    cmd.add_argument("--brand", action="append", help="birden çok kez verilebilir")
    cmd.add_argument("--auto-category", action="store_true", help="kategoriyi sorgudan tahmin edip uygular")
    cmd.add_argument("--quality", type=float, default=0.0, metavar="λ", help="ürün kalite skorunun ağırlığı (0-1)")
    cmd.add_argument("-k", type=int, default=10, help="sonuç sayısı")
    cmd.add_argument("--explain", action="store_true", help="zone skorlarını göster")

    cmd = add("compare", cmd_compare, "iki ağırlık setini karşılaştırır", query=True, ranker=True)
    cmd.add_argument("--a", type=float, nargs=4, default=(0.4, 0.3, 0.2, 0.1), metavar=_WEIGHT_NAMES)
    cmd.add_argument("--b", type=float, nargs=4, required=True, metavar=_WEIGHT_NAMES)
    cmd.add_argument("-k", type=int, default=5)

    cmd = add("explain", cmd_explain, "bir ürünün skorunu adım adım döker", query=True, weights=True)
    cmd.add_argument("--product", type=int, help="ürün numarası (verilmezse ilk sonuç)")

    cmd = add("evaluate", cmd_evaluate, "test sorgularıyla başarımı ölçer", weights=True, ranker=True)
    cmd.add_argument("--queries", default=DATA / "queries.json")
    cmd.add_argument("-v", "--verbose", action="store_true", help="sorgu sorgu göster")

    add("stats", cmd_stats, "indeks istatistikleri")
    add("index", cmd_index, "indeksi diske yazar").add_argument("--out", default="index.json.gz")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Komutu çalıştırır; kullanıcı hatalarında kısa mesaj ve çıkış kodu 2 döner."""
    args = build_parser().parse_args(argv)
    try:
        index = ZoneIndex.load(args.index) if args.index else None
        args.handler(ZoneSearchEngine.from_file(args.catalog, index=index), args)
    except (ValueError, OSError) as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 2
    return 0


__all__: List[str] = ["main", "print_response", "build_parser"]
