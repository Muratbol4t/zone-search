"""
Ana çalıştırma dosyası.

    python main.py                 kısa demo: örnek aramalar, skor dökümü, test sorgularıyla başarım
    python main.py web             web arayüzü (Streamlit)
    python main.py experiments     bütün deneyler, tablolar ve grafikler (2-3 dk)
    python main.py search "20.000 tl altı samsung telefon" --explain
    python main.py --help          bütün komutlar
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def demo() -> int:
    """Projenin dört özelliğini sırayla gösterir."""
    from zone_search import ZoneSearchEngine
    from zone_search.cli import main as cli
    from zone_search.cli import print_response

    def title(text: str) -> None:
        print(f"\n{'─' * 78}\n{text}\n{'─' * 78}")

    engine = ZoneSearchEngine.from_file(ROOT / "data" / "products.csv")
    print(f"Çok Alanlı E-Ticaret Ürün Arama Motoru: {engine.index.size} ürün {engine.build_ms:.0f} ms'de indekslendi.")
    title("1) Weighted Zone Score: 0.4·Başlık + 0.3·Marka + 0.2·Açıklama + 0.1·Yorum")
    print_response(engine.search("samsung telefon", k=3), explain=True)
    title("2) Metin + parametrik filtre: kısıtlar sorgudan okunur")
    print_response(engine.search("10.000 tl altı kablosuz kulaklık 4 yıldız üstü", k=3))
    title("3) Aynı sorgu, farklı ağırlıklar: proje ağırlıkları (A) ve sadece başlık (B)")
    cli(["compare", "samsung", "--b", "1", "0", "0", "0", "-k", "4"])
    title("4) 114 etiketli test sorgusunda başarım")
    cli(["evaluate"])
    print("\nWeb arayüzü: python main.py web      Deneyler: python main.py experiments")
    return 0


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):       # Windows konsolunda Türkçe karakterler
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    if not argv:
        return demo()
    if argv[0] == "web":
        # cwd: Streamlit tema ayarlarını (.streamlit/config.toml) çalışma klasöründe arar
        return subprocess.call([sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"), *argv[1:]], cwd=ROOT)
    if argv[0] == "experiments":
        from experiments.run_all import main as run_experiments
        run_experiments()
        return 0
    from zone_search.cli import main as cli
    return cli(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
