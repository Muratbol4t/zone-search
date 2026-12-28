"""
Ana çalıştırma dosyası.

  python main.py                  -> Kısa demo: örnek aramalar + test sorgularıyla değerlendirme
  python main.py web              -> Streamlit web arayüzünü başlatır
  python main.py experiments      -> Tüm deneyleri çalıştırır (results/ ve docs/figures/ yeniden üretilir)
  python main.py search "samsung telefon" --explain   -> CLI komutları (search / compare / evaluate / stats)
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def demo() -> None:
    from zone_search import Filters, ZoneSearchEngine, ZoneWeights
    from zone_search.cli import main as cli_main

    print("=" * 72)
    print(" Zone Search — Çok Alanlı E-Ticaret Ürün Arama Motoru (Proje 1.2)")
    print(" score(q,d) = 0.4·Başlık + 0.3·Marka + 0.2·Açıklama + 0.1·Yorum")
    print("=" * 72)
    engine = ZoneSearchEngine.from_file(ROOT / "data" / "products.csv")
    print(f"İndeks: {engine.zone_index.N} ürün, {engine.build_ms:.0f} ms\n")

    examples = [
        ("samsung telefon", None),
        ("kablosuz kulaklık", Filters(price_max=5000, min_rating=4.0)),
        ("samsung telefon kılıfı", Filters(categories=("Telefon Kılıfı",))),
    ]
    for query, filt in examples:
        resp = engine.search(query, weights=ZoneWeights(0.4, 0.3, 0.2, 0.1), filters=filt, k=3)
        print(f"> '{query}'  filtre: {filt if filt else '-'}  ({resp.total_matches} eşleşme, {resp.elapsed_ms:.2f} ms)")
        for r in resp.results:
            p = r.product
            print(f"   {r.rank}. {p.title}  [{p.brand}]  {p.price:,.0f} TL  ★{p.rating}  skor={r.score:.3f}")
        print()

    print("Test sorgularıyla değerlendirme (46 sorgu, Hoca ağırlıkları):")
    cli_main(["evaluate", "--weights", "0.4", "0.3", "0.2", "0.1", "--scorer", "cosine"])
    print("\nWeb arayüzü için:  python main.py web")
    print("Tüm deneyler için: python main.py experiments")


def main(argv: list[str]) -> None:
    if not argv:
        demo()
    elif argv[0] == "web":
        subprocess.run([sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py")] + argv[1:], check=False)
    elif argv[0] == "experiments":
        from zone_search.experiments import main as exp_main
        exp_main()
    else:
        from zone_search.cli import main as cli_main
        cli_main(argv)


if __name__ == "__main__":
    main(sys.argv[1:])
