"""
Komut satırı arayüzü (CLI).

Örnekler:
  python -m zone_search.cli search "samsung telefon"
  python -m zone_search.cli search "kulaklık" --category Kulaklık --price-max 3000 --min-rating 4.3
  python -m zone_search.cli search "iphone 15" --weights 0.6 0.3 0.1 0 --scorer fractional --explain
  python -m zone_search.cli compare "galaxy a55" --a 0.4 0.3 0.2 0.1 --b 1 0 0 0
  python -m zone_search.cli evaluate --weights 0.4 0.3 0.2 0.1 --scorer cosine
  python -m zone_search.cli stats
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import Filters, ZoneSearchEngine, ZoneWeights
from .catalog import ZONE_LABELS_TR, ZONES
from .highlight import highlight

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CATALOG = ROOT / "data" / "products.csv"
BOLD, YEL, DIM, RST = "\033[1m", "\033[93m", "\033[2m", "\033[0m"


def _engine(args) -> ZoneSearchEngine:
    return ZoneSearchEngine.from_file(args.catalog)


def _filters(args) -> Filters:
    return Filters(price_min=args.price_min, price_max=args.price_max,
                   categories=tuple(args.category) if args.category else None, min_rating=args.min_rating)


def _print_results(engine, resp, explain, color=True):
    global BOLD, YEL, DIM, RST
    if not color:
        BOLD = YEL = DIM = RST = ""
    hl = (lambda t: highlight(t, resp.terms, engine.pre, start=YEL + BOLD, end=RST, escape_html=False)) \
        if color else (lambda t: t)
    print(f"\n'{resp.query}'  ->  terimler: {resp.terms}  |  {resp.total_matches} eşleşme  |  {resp.elapsed_ms:.2f} ms\n")
    if not resp.results:
        print("Sonuç bulunamadı.")
    for r in resp.results:
        p = r.product
        print(f"{BOLD}{r.rank:2d}. {hl(p.title)}{RST}")
        print(f"    Marka: {hl(p.brand)} | {p.category} | {p.price:,.0f} TL | ★ {p.rating}  {DIM}(id={p.product_id}){RST}")
        print(f"    Skor: {r.score:.4f}")
        if explain:
            parts = "  ".join(f"{ZONE_LABELS_TR[z]}: s={r.zone_scores[z]:.3f} → {r.contributions[z]:.3f}"
                              for z in ZONES)
            print(f"    {DIM}{parts}{RST}")


def cmd_search(args):
    engine = _engine(args)
    w = ZoneWeights(*args.weights)
    resp = engine.search(args.query, weights=w, filters=_filters(args), k=args.k, scorer=args.scorer,
                         quality_weight=args.quality)
    print(f"Ağırlıklar (normalize): {w.normalized().label()}  |  skorlayıcı: {args.scorer}")
    _print_results(engine, resp, args.explain, color=not args.no_color)


def cmd_compare(args):
    engine = _engine(args)
    wa, wb = ZoneWeights(*args.a), ZoneWeights(*args.b)
    ra = engine.search(args.query, weights=wa, k=args.k, scorer=args.scorer).results
    rb = engine.search(args.query, weights=wb, k=args.k, scorer=args.scorer).results
    print(f"\nSorgu: '{args.query}'   A = {wa.normalized().label()}   B = {wb.normalized().label()}\n")
    for i in range(args.k):
        a = ra[i].product if i < len(ra) else None
        b = rb[i].product if i < len(rb) else None
        fa = f"{a.title[:42]:42s} [{a.brand}]" if a else ""
        fb = f"{b.title[:42]:42s} [{b.brand}]" if b else ""
        print(f"{i + 1:2d}. {fa:60s} | {fb}")


def cmd_evaluate(args):
    from .click_model import pbm_expected_ctr
    from .evaluation import evaluate_run, load_queries, mean_metrics
    engine = _engine(args)
    queries = load_queries(args.queries)
    w = ZoneWeights(*args.weights)
    per_q, ctr = [], []
    for q in queries:
        ids = engine.ranked_ids(q["query"], weights=w, scorer=args.scorer)
        per_q.append(evaluate_run(ids, q["qrels"]))
        ctr.append(pbm_expected_ctr([q["qrels"].get(d, 0) for d in ids]))
        if args.verbose:
            m = per_q[-1]
            print(f"{q['qid']} {q['query']:30s} NDCG@10={m['NDCG@10']:.3f} P@10={m['P@10']:.2f} RR={m['RR']:.2f}")
    m = mean_metrics(per_q)
    print(f"\nAğırlıklar: {w.normalized().label()} | skorlayıcı: {args.scorer} | {len(queries)} sorgu")
    for k in ("NDCG@10", "MAP@10", "MRR", "P@1", "P@5", "P@10", "R@10"):
        print(f"  {k:8s} {m[k]:.4f}")
    print(f"  {'CTR(PBM)':8s} {sum(ctr) / len(ctr):.4f}")


def cmd_stats(args):
    engine = _engine(args)
    s = engine.zone_index.stats()
    print(f"Ürün sayısı      : {s['documents']}")
    print(f"Sözlük boyutu    : {s['vocabulary']} terim")
    print(f"Postings sayısı  : {s['postings']} (zone kaydı: {s['zone_entries']})")
    print(f"İndeks inşa süresi: {engine.build_ms:.1f} ms")
    for z in ZONES:
        print(f"  {ZONE_LABELS_TR[z]:9s} sözlük={s['vocabulary_per_zone'][z]:4d}  ort. uzunluk={s['avg_len_per_zone'][z]}")
    print("Kategoriler:", ", ".join(engine.param_index.categories))


def build_parser():
    p = argparse.ArgumentParser(prog="zone_search", description="Çok alanlı e-ticaret ürün arama motoru")
    p.add_argument("--catalog", default=str(DEFAULT_CATALOG), help="Katalog dosyası (.csv veya .json)")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, weights=True):
        if weights:
            sp.add_argument("--weights", nargs=4, type=float, default=[0.4, 0.3, 0.2, 0.1],
                            metavar=("BAŞLIK", "MARKA", "AÇIKLAMA", "YORUM"))
        sp.add_argument("--scorer", choices=["binary", "fractional", "cosine"], default="cosine")
        sp.add_argument("-k", type=int, default=10)

    s = sub.add_parser("search", help="Arama yap")
    s.add_argument("query")
    common(s)
    s.add_argument("--price-min", type=float)
    s.add_argument("--price-max", type=float)
    s.add_argument("--category", action="append", help="Birden çok kez verilebilir")
    s.add_argument("--min-rating", type=float)
    s.add_argument("--quality", type=float, default=0.0, help="Ürün puanı ağırlığı λ (0-1)")
    s.add_argument("--explain", action="store_true", help="Zone skor dökümünü göster")
    s.add_argument("--no-color", action="store_true")
    s.set_defaults(func=cmd_search)

    c = sub.add_parser("compare", help="İki ağırlık setini yan yana karşılaştır")
    c.add_argument("query")
    c.add_argument("--a", nargs=4, type=float, default=[0.4, 0.3, 0.2, 0.1])
    c.add_argument("--b", nargs=4, type=float, default=[0.25, 0.25, 0.25, 0.25])
    common(c, weights=False)
    c.set_defaults(func=cmd_compare)

    e = sub.add_parser("evaluate", help="Test sorgularıyla değerlendir")
    common(e)
    e.add_argument("--queries", default=str(ROOT / "data" / "queries.json"))
    e.add_argument("-v", "--verbose", action="store_true")
    e.set_defaults(func=cmd_evaluate)

    st = sub.add_parser("stats", help="İndeks istatistikleri")
    st.set_defaults(func=cmd_stats)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except (ValueError, FileNotFoundError) as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
