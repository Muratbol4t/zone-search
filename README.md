# 🔎 Zone Search — Çok Alanlı E-Ticaret Ürün Arama Motoru

**Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği — Proje 1.2**
Murat Bolat (Lider, 229920308) · Melik Şahin (220911843) · Çağan Bartu Dağlıoğlu (220911846)

Ürün başlığı, marka, açıklama ve müşteri yorumlarını ayrı **zone**'lar olarak indeksleyen, her zone'a farklı ağırlık
veren (**Weighted Zone Score**) ve fiyat/kategori/puan filtreleriyle çalışan bir arama motoru.

```
score(q, d) = 0.4·s_başlık + 0.3·s_marka + 0.2·s_açıklama + 0.1·s_yorum
```

![Demo](docs/figures/demo_arama.png)

## Özellikler
- JSON veya CSV ürün kataloğu (`data/products.csv`, `data/products.json`, 1.014 ürün)
- Türkçe ön işleme: I/ı–İ/i dönüşümü, kesme işareti kuralı, durak kelimeler, F5 veya Snowball gövdeleme
- **Bölgesel indeks:** zone bilgisi postings içine kodlu, zone'a özgü IDF
- **3 zone skorlayıcı:** Boole (IIR klasik), Kısmi, Kosinüs (lnc.ltc)
- **Parametrik filtreler:** fiyat aralığı, kategori, minimum puan (sıralı dizi + ikili arama)
- Statik kalite skoru (ürün puanı, λ)
- **Deneyler:** 7 ağırlık seti × 3 skorlayıcı, ızgara arama + çapraz doğrulama, anlamlılık testleri, gürültü analizi,
  filtre etkisi, **tahmini CTR** (Position-Based ve Cascade tıklama modelleri), gövdeleme ve gecikme
- **Arayüz:** Streamlit web demo ve CLI
- 38 birim/entegrasyon testi

## Kurulum
```bash
pip install -r requirements.txt
```

## Kullanım
```bash
# Web demo
streamlit run app.py

# Komut satırı
python -m zone_search.cli search "samsung telefon" --explain
python -m zone_search.cli search "kulaklık" --category Kulaklık --price-max 3000 --min-rating 4.3
python -m zone_search.cli compare "iphone 15" --a 0.4 0.3 0.2 0.1 --b 1 0 0 0
python -m zone_search.cli evaluate --weights 0.4 0.3 0.2 0.1 --scorer fractional -v
python -m zone_search.cli stats

# Deneyler (tüm tablo ve grafikleri yeniden üretir, ~45 sn)
python -m zone_search.experiments

# Testler
pytest -q
```

### Python'dan kullanım
```python
from zone_search import ZoneSearchEngine, ZoneWeights, Filters

engine = ZoneSearchEngine.from_file("data/products.csv")
resp = engine.search("kablosuz kulaklık",
                     weights=ZoneWeights(0.4, 0.3, 0.2, 0.1),
                     filters=Filters(price_max=5000, min_rating=4.0),
                     scorer="cosine", k=10)
for r in resp.results:
    print(r.rank, r.product.title, r.score, r.contributions)
```

## Temel sonuçlar (46 test sorgusu)

| Konfigürasyon (Kosinüs WZS) | NDCG@10 | MAP@10 | P@5 | CTR@3 |
|---|---|---|---|---|
| **Hoca 0.4/0.3/0.2/0.1** | **0.873** | **0.826** | **0.870** | 0.872 |
| Sadece Başlık | 0.651 | 0.522 | 0.591 | 0.648 |
| Yorum Ağırlıklı | 0.802 | 0.644 | 0.774 | 0.864 |
| Hoca + kategori filtresi (36 sorgu) | 0.970 | – | – | – |

- Hoca ağırlıkları 286 ağırlık kombinasyonunun ilk %9'unda. Çapraz doğrulamada veriden öğrenilen ağırlıklardan iyi genelleşiyor.
- Yorum zone'una yüksek ağırlık vermek yanlış marka oranını %7.5'ten %29.4'e çıkarıyor.
- Ortalama sorgu süresi < 1 ms.

Ayrıntılar: [Deney Raporu](docs/DENEY_RAPORU.md) ([PDF](docs/Deneysel_Karsilastirma_Raporu.pdf)) · [Teknik Rapor](docs/TEKNIK_RAPOR.md) ([PDF](docs/Teknik_Proje_Raporu.pdf)) · [Modül Dağılımı](docs/MODULLER.md)

## Proje yapısı
```
zone-search/
├── app.py                     # Streamlit web demo
├── zone_search/
│   ├── catalog.py             # CSV/JSON katalog okuma
│   ├── preprocessing.py       # Türkçe ön işleme
│   ├── zone_index.py          # Bölgesel ters dizin
│   ├── parametric.py          # Fiyat / kategori / puan filtreleri
│   ├── scoring.py             # Weighted Zone Score (Boole, Kısmi, Kosinüs)
│   ├── engine.py              # Arama motoru
│   ├── evaluation.py          # P@k, MAP, MRR, NDCG
│   ├── click_model.py         # Tahmini CTR (PBM, Cascade, ERR)
│   ├── highlight.py           # Sonuç vurgulama
│   ├── experiments.py         # E1–E10 deneyleri
│   └── cli.py                 # Komut satırı arayüzü
├── data/
│   ├── generate_catalog.py    # Katalog + test sorgusu üreticisi (seed=42)
│   ├── products.csv / .json   # 1.014 ürün
│   └── queries.json           # 46 sorgu + alakalılık etiketleri
├── results/                   # Deney çıktıları (CSV, JSON)
├── docs/                      # Raporlar ve grafikler
└── tests/                     # pytest
```
