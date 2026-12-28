# Çok Alanlı (Zone / Parametric) E-Ticaret Ürün Arama Motoru

Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği, Proje 1.2

Bir ürünün başlığı, markası, açıklaması ve müşteri yorumları aynı derecede güvenilir değildir. Bu arama motoru her
alanı ayrı indeksler ve **Weighted Zone Score** ile birleştirir:

> skor(q, d) = 0,4 · Başlık + 0,3 · Marka + 0,2 · Açıklama + 0,1 · Yorumlar

Fiyat, puan, kategori ve marka parametrik filtredir. "10.000 tl altı kablosuz kulaklık 4 yıldız üstü" gibi kısıtlar
sorgu metninden de okunur.

![Arama ekranı](docs/figures/demo_arama.png)

## Ekip

| Öğrenci No | Ad Soyad |
|---|---|
| 229920308 | Murat Bolat (ekip lideri) |
| 220911843 | Melik Şahin |
| 220911846 | Çağan Bartu Dağlıoğlu |

GitHub: https://github.com/KULLANICI_ADI/zone-search

## Gereksinimler

- Python 3.10 veya üzeri
- Windows, macOS veya Linux
- Harici sistem kütüphanesi, API anahtarı veya ortam değişkeni gerekmez (bu yüzden `.env.example` yoktur)
- İnternet yalnızca kurulum sırasında gerekir

## Kurulum

```bash
git clone https://github.com/KULLANICI_ADI/zone-search.git
cd zone-search
python -m venv .venv
```

Sanal ortamı etkinleştirin:

```bash
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS / Linux
```

> PowerShell "running scripts is disabled" hatası verirse Komut İstemi'ni (cmd) kullanın.

Bağımlılıkları kurun:

```bash
pip install -r requirements.txt
```

**Veri hazırlama:** ek adım yoktur, veri depoda hazırdır. Kataloğu yeniden üretmek isterseniz
`python data/generate_catalog.py` birebir aynı dosyaları yazar.

## Çalıştırma

```bash
python main.py
```

Bu komut örnek aramaları, skor dökümünü, iki ağırlık ayarının karşılaştırmasını ve 114 test sorgusundaki başarımı
terminalde gösterir. Diğer komutlar:

| Komut | Ne yapar |
|---|---|
| `python main.py web` | Web arayüzünü açar (http://localhost:8501) |
| `python main.py experiments` | Bütün deneyleri çalıştırır, `results/` ve `docs/figures/` dosyalarını yeniler (yaklaşık 2 dk) |
| `python main.py search "20.000 tl altı samsung telefon" --explain` | Arar, alan skorlarını gösterir |
| `python main.py search "kulaklık" --category Kulaklık --price-max 5000 --min-rating 4` | Filtreleri seçenek olarak alır |
| `python main.py compare "samsung" --b 1 0 0 0` | Proje ağırlıklarını başka bir ağırlık setiyle karşılaştırır |
| `python main.py explain "samsung telefon"` | İlk sonucun skorunu tf, idf ve normlarla döker |
| `python main.py evaluate --ranker bm25f -v` | Test sorgularında başarım ölçer |
| `python main.py stats` | İndeks istatistikleri |
| `python main.py index --out index.json.gz` | İndeksi diske yazar; `--index index.json.gz` ile geri okunur |
| `python -m pytest` | 112 testi çalıştırır |

Kendi kataloğunuz için `python main.py --catalog dosya.csv search "..."` kullanın. Zorunlu sütunlar `product_id` ve
`title`; isteğe bağlı sütunlar `brand, description, reviews, category, price, rating, review_count`.

## Kütüphane olarak kullanım

```python
from zone_search import Filters, ZoneSearchEngine, ZoneWeights

engine = ZoneSearchEngine.from_file("data/products.csv")
response = engine.search(
    "kablosuz kulaklık",
    weights=ZoneWeights(title=0.4, brand=0.3, description=0.2, reviews=0.1),
    filters=Filters(price_max=5000, min_rating=4),
)
for r in response.results:
    print(r.rank, r.product.title, round(r.score, 3), r.contributions)
```

## Klasör yapısı

```
main.py                 ana çalıştırma dosyası
app.py                  web arayüzü (Streamlit)
zone_search/            arama kütüphanesi
  catalog.py            CSV / JSON okuma ve doğrulama
  preprocessing.py      Türkçe ön işleme
  index.py              zone kodlu ters dizin, kesişim, diske yazma
  scoring.py            WZS (kosinüs, kısmi, Boole), BM25F ve düz referanslar
  parametric.py         fiyat / puan / kategori / marka filtreleri
  query_parser.py       sorgudan fiyat ve puan kısıtı çıkarma
  intent.py             Naive Bayes ile kategori tahmini
  engine.py             arama motoru
  evaluation.py         P@k, R@k, MAP, MRR, NDCG
  clicks.py             tıklama modelleri ve tahmini CTR
  learning.py           ağırlık öğrenme
  significance.py       Wilcoxon, bootstrap, Holm
  highlight.py, cli.py
experiments/            E1-E11 deneyleri ve grafikler
data/                   katalog, test sorguları, üretici (bkz. data/README.md)
results/                deney tabloları (CSV)
docs/                   teknik rapor ve deneysel karşılaştırma raporu (Markdown + PDF)
tests/                  birim ve uçtan uca testler
```

## Raporlar

- [Teknik proje raporu](docs/TEKNIK_RAPOR.md)
- [Deneysel karşılaştırma raporu](docs/DENEY_RAPORU.md)
