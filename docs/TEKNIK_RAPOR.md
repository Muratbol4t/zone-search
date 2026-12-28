# Teknik Proje Raporu
## Çok Alanlı (Zone / Parametric) E-Ticaret Ürün Arama Motoru
**Ders:** Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği (MTH016) · 2026-2027 Güz · Proje 1.2

**GitHub deposu:** https://github.com/KULLANICI_ADI/zone-search

| Öğrenci No | Ad Soyad | Sorumlu modüller |
|---|---|---|
| 229920308 | Murat Bolat (Ekip lideri) | Skorlama (WZS), arama motoru, web arayüzü, rapor |
| 220911843 | Melik Şahin | Veri seti, ön işleme, zone indeks |
| 220911846 | Çağan Bartu Dağlıoğlu | Parametrik filtreler, değerlendirme, CTR modeli, deneyler |

---

## Özet
Bu projede, bir ürünün başlık, marka, açıklama ve müşteri yorumu alanlarına farklı önem dereceleri veren
çok alanlı bir e-ticaret arama motoru geliştirilmiştir. Sistem; Türkçe ön işleme, zone bilgisinin postings
listelerine kodlandığı bölgesel ters dizin, üç farklı zone eşleşme fonksiyonuyla Weighted Zone Score sıralaması,
fiyat/kategori/puan için parametrik indeks ve hem web (Streamlit) hem de komut satırı arayüzü içerir.
1.014 ürün ve 46 etiketli test sorgusu üzerinde 7 ağırlık konfigürasyonu × 3 skorlayıcı karşılaştırılmış,
ağırlıklar ızgara arama ve çapraz doğrulamayla öğrenilmeye çalışılmış ve tahmini tıklama oranı iki tıklama
modeliyle hesaplanmıştır. Önerilen 0.4/0.3/0.2/0.1 ağırlıkları tek alanlı aramaya göre NDCG@10'u 0.65'ten
0.87'ye çıkarmış (p < 0.001), 286 kombinasyon içinde ilk %9'a girmiş ve görülmemiş sorgularda veriden öğrenilen
ağırlıklardan daha iyi genelleşmiştir. Kategori filtresi, ağırlıkların çözemediği niyet karışıklıklarını
giderip NDCG@10'u 0.97'ye taşımıştır. Ortalama sorgu süresi 1 ms'nin altındadır.

---

## 1. Giriş ve problem tanımı
E-ticaret aramasında bir ürün tek bir metin değildir. Kullanıcı "samsung telefon" yazdığında:
- **başlıkta** "Samsung" geçen bir **kılıf** (marka: Spigen),
- **yorumunda** "daha önce Samsung telefon kullanıyordum" yazan bir **Xiaomi** telefon,
- ve markası Samsung olduğu halde başlığında "Samsung" geçmeyen bir **Galaxy A55**

aynı anda eşleşir. Tüm alanları tek bir metin gibi indekslemek bu üç durumu ayırt edemez. Çözüm, belgeyi
**zone**'lara (bölgelere) ayırıp her bölgeye farklı güven düzeyi vermektir (Manning vd., IIR Bölüm 6.1).

**Hedefler:** (1) JSON/CSV kataloğu bölgesel indekse dönüştürmek, (2) Weighted Zone Score ile sıralamak,
(3) fiyat, kategori ve puan filtreleriyle sorguyu birleştirmek, (4) farklı ağırlık kombinasyonlarının arama
hassasiyetine ve tahmini tıklama oranına etkisini ölçmek.

---

## 2. Teorik arka plan

### 2.1 Zone ve parametrik indeks
**Parametrik alanlar** (fiyat, puan, kategori) sıralanabilir veya ayrık değerlerdir ve aralık/eşitlik sorgularıyla
aranır. **Zone'lar** ise serbest metin içeren alanlardır. IIR iki zone indeks tasarımı önerir:
(a) her zone için ayrı sözlük (`title.samsung`, `brand.samsung`), (b) zone'u postings içine kodlamak
(`samsung → 1:{title, brand}`). Bu projede (b) seçilmiştir: sözlük tek kalır ve bir terimin tüm zone'lardaki
eşleşmeleri tek taramada okunur.

### 2.2 Weighted Zone Score
ℓ zone için ağırlıklar g₁…g_ℓ ∈ [0,1], Σgᵢ = 1 ve sᵢ(q,d) ∈ [0,1] sorgunun i. zone ile eşleşme skoru olmak üzere:

  **score(q, d) = Σᵢ gᵢ · sᵢ(q, d)**

Bu projede gᵢ = (Başlık 0.4, Marka 0.3, Açıklama 0.2, Yorum 0.1). sᵢ için üç tanım uygulanmıştır:

| Skorlayıcı | sᵢ(q, d) | Özellik |
|---|---|---|
| **Boole** (IIR klasik) | 1, sorgunun **tüm** terimleri zone'da varsa; değilse 0 | Kitaptaki tanım; çok terimli sorguda katı |
| **Kısmi** | (zone'da bulunan sorgu terimi sayısı) / (sorgu terimi sayısı) | Kısmi eşleşmeyi ödüllendirir |
| **Kosinüs** (lnc.ltc) | cos(q⃗, z⃗ᵢ(d)) | TF ve zone'a özgü IDF'i hesaba katar |

Kosinüs skorlayıcıda belge zone'u **lnc** (1 + log₁₀ tf, idf yok, L2 normalize), sorgu **ltc**
((1 + log₁₀ tf) · log₁₀(N / df_z), L2 normalize) ile ağırlıklandırılır. IDF **zone'a özgü** hesaplanır:
"telefon" başlıkta yaygın (düşük idf), marka zone'unda hiç geçmez. Böylece "samsung telefon" sorgusu marka
zone'unda yalnızca "samsung" ile temsil edilir ve s_marka = 1 olur. Her üç tanımda da sᵢ ∈ [0,1] olduğundan toplam
skor [0,1] aralığındadır ve zone katkıları doğrudan yorumlanabilir.

### 2.3 Statik kalite skoru
IIR 7.1.4'teki net skor fikriyle sorguya bağlı skor ve ürün puanı birleştirilebilir:
net_skor = (1 − λ)·WZS + λ·(puan/5). λ = 0 varsayılandır.

### 2.4 Ağırlık öğrenme
IIR 6.1.2, gᵢ'nin etiketli (sorgu, belge, alakalılık) örneklerinden öğrenilebileceğini gösterir. 4 zone için
0.1 adımlı simpleks 286 noktadır. Tamamı denenip 2-katlı çapraz doğrulamayla değerlendirilmiştir.

### 2.5 Değerlendirme ve tıklama modelleri
Dereceli alakalılıkla (0/1/2) P@k, R@k, MAP, MRR ve NDCG@k = DCG/IDCG (DCG = Σ (2^g − 1)/log₂(i+1)) kullanılmıştır.
Tahmini CTR için **Position-Based Model** (P(tık | i) = θᵢ·α(gᵢ), θᵢ = 1/iᵑ) ve **Cascade Model** kullanılmış,
Cascade modelden **ERR** (Chapelle vd., 2009) türetilmiştir.

---

## 3. Sistem mimarisi

```
           ┌────────────── İNDEKSLEME (çevrimdışı) ──────────────┐
products.csv / .json ──► catalog.load_catalog ──► Product nesneleri
                                   │
                ┌──────────────────┴───────────────────┐
                ▼                                      ▼
     Preprocessor (Türkçe)                    ParametricIndex
     case-fold → kesme işareti →              fiyat: sıralı dizi (bisect)
     token → stopword → F5                    puan : sıralı dizi (bisect)
                │                             kategori: hash → küme
                ▼
     ZoneIndex: term → {doc → {zone → tf}}
                zone_df[z][t], zone_norm[z][d]
           └─────────────────────────────────────────────────────┘

           ┌────────────── SORGU (çevrimiçi) ────────────────────┐
 sorgu ─► Preprocessor ─► terimler ─► aday = ⋃ postings(t)
 filtreler ─► ParametricIndex.allowed() ─────────► aday ∩ izinli
                                   │
                                   ▼
               ZoneScorer (Boole / Kısmi / Kosinüs) → sᵢ(q,d)
                                   │
                    score = Σ gᵢ·sᵢ  (+ λ·puan)  → heap top-k
                                   │
                    SearchResponse (sonuç, zone katkıları, süre)
                                   │
               ┌───────────────────┼─────────────────────┐
               ▼                   ▼                     ▼
          Streamlit (app.py)   CLI (cli.py)       experiments.py
```

### 3.1 Modüller (`zone_search/`)

| Modül | Sınıf / fonksiyon | Görev |
|---|---|---|
| `catalog.py` | `Product`, `load_catalog` | CSV/JSON okuma, doğrulama (tekrar eden id, eksik dosya) |
| `preprocessing.py` | `Preprocessor` | Türkçe case-folding, kesme işareti, tokenization, durak kelime, F5/Snowball |
| `zone_index.py` | `ZoneIndex` | Zone kodlu postings, zone'a özgü df ve idf, lnc normları |
| `parametric.py` | `ParametricIndex`, `Filters` | Fiyat/puan aralık sorguları (O(log N)), kategori kümesi, kesişim |
| `scoring.py` | `ZoneWeights`, `Binary/Fractional/CosineZoneScorer` | sᵢ hesaplama ve Σgᵢsᵢ |
| `engine.py` | `ZoneSearchEngine` | Sorgu hattı, top-k seçimi, skor dökümü |
| `evaluation.py` | `evaluate_run`, `ndcg_at_k`, … | IR metrikleri |
| `click_model.py` | `pbm_expected_ctr`, `err`, `simulate_cascade` | Tahmini CTR |
| `highlight.py` | `highlight`, `snippet` | Sorgu terimi vurgulama (gövdelenmiş eşleşme) |
| `experiments.py` | `main` | E1–E10 deneyleri, CSV ve grafik üretimi |
| `cli.py` | `search / compare / evaluate / stats` | Komut satırı demo |
| `app.py` | Streamlit | Web demo: arama, ağırlık karşılaştırma, test sorguları, deney sonuçları |

### 3.2 Tasarım kararları
- **Ortak ön işleme hattı:** Aynı `Preprocessor` nesnesi indeksleme, sorgu ve vurgulamada kullanılır. Böylece
  "Telefonları" ile "telefon" tutarlı biçimde eşleşir.
- **Türkçe'ye özgü kurallar:** Python'un `lower()` fonksiyonu "I" harfini "i" yapar. Türkçede doğrusu "ı" olduğu için
  özel dönüşüm yazılmıştır. Kesme işaretinde kısa parça ek sayılıp atılır ("iPhone'a" → iphone), uzun parça
  birleştirilir ("De'Longhi" → delonghi).
- **F5 gövdeleme:** Rakam içeren tokenlar (a55, 128) model kodu olduğu için kırpılmaz.
- **Önce filtre, sonra skor:** Parametrik filtre kümesi aday kümeyle skorlamadan önce kesiştirilir. Kesişimler
  en küçük kümeden başlar (IIR: işlem sırası optimizasyonu).
- **Açıklanabilirlik:** Her sonuç zone başına sᵢ ve gᵢ·sᵢ katkısını taşır. Arayüzde renkli çubukla gösterilir.
- **Hata yönetimi:** Negatif/sıfır ağırlık, ters fiyat aralığı, 0–5 dışı puan, bilinmeyen skorlayıcı ve geçersiz
  katalog satırları anlamlı `ValueError` mesajlarıyla reddedilir. CLI bunları çıkış kodu 2 ile raporlar.

### 3.3 Karmaşıklık

| İşlem | Zaman |
|---|---|
| İndeks inşası | O(Σ_d Σ_z \|z(d)\|), yani toplam token sayısında doğrusal |
| Aday kümesi | O(Σ_{t∈q} df_t) |
| Parametrik aralık | O(log N + m), m = aralıktaki ürün sayısı |
| Zone skorlama | O(\|aday\| · \|q\| · ℓ), ℓ = 4 zone |
| Top-k seçimi | O(\|aday\| · log k) (heap) |

---

## 4. Veri seti
Gerçek ürün kataloglarında sorgu bazlı alakalılık etiketi bulunmadığından, katalog `data/generate_catalog.py`
ile sabit tohumla (seed = 42) üretilmiştir: **1.014 ürün, 12 kategori**, 8 ana ürün kategorisinde 37 marka
ve 4 aksesuar kategorisi. Her ürünün gizli niteliklerinden (gerçek kategori, marka, model, özellik etiketleri)
**46 test sorgusu** için dereceli alakalılık etiketleri hesaplanır. Etiketler metinden değil bu nitelikten türetildiği
için ağırlık karşılaştırması adildir. Gerçekçi gürültü kaynakları bilinçli olarak eklenmiştir: markasız başlıklar
(%35), aksesuar başlıklarında başka markaların model adları, açıklamalarda uyumluluk ifadeleri, yorumlarda rakip
marka kıyaslamaları ve az sayıda anahtar kelime doldurma (keyword stuffing) örneği. Katalog CSV ve JSON olarak
sunulur. İki formattan kurulan indeksler aynı sıralamayı verir (entegrasyon testiyle doğrulanmıştır).

---

## 5. Bulgular (özet)
Ayrıntılar ve tüm tablolar: `docs/DENEY_RAPORU.md`.

| Bulgu | Kanıt |
|---|---|
| Zone ağırlıklandırma tek alana göre anlamlı ölçüde üstün | NDCG@10 0.873 vs 0.651, Wilcoxon p = 0.0003 |
| Hoca ağırlıkları dayanıklı ve iyi genelleşiyor | 286 kombinasyonda 25. sıra; çapraz doğrulamada iki katta da öğrenilen ağırlıklardan iyi |
| Yorum zone'u gürültülü | Yorum ağırlığı 0.5'e çıkınca yanlış marka oranı %7.5 → %29.4, MAP 0.809 → 0.345 (kısmi) |
| Boole tanımı çok terimli sorguda katı | Boole 0.816 vs Kısmi 0.876 vs Kosinüs 0.873 NDCG@10 |
| Kategori filtresi niyet karışıklığını çözer | NDCG@10 0.897 → 0.970; aksesuar sorguları 0.50 → 1.00 |
| Filtreler sorguyu hızlandırır | 0.80 ms → 0.06 ms (kategori + fiyat + puan) |
| Ürün puanı (λ) küçük dozda faydalı | λ = 0.2: NDCG −0.01, ilk 10'un ort. puanı 4.21 → 4.40 |
| Sistem hızlı | Ort. 0.94 ms/sorgu (≈1.070 sorgu/sn), indeks 70 ms |

---

## 6. Kullanıcı arayüzleri
- **Web (Streamlit, `streamlit run app.py`):** Kenar çubuğunda skorlayıcı seçimi, hazır veya elle ağırlık girişi,
  λ, k ve parametrik filtreler bulunur. 4 sekme vardır: *Arama* (vurgulu sonuçlar ve zone katkı çubuğu),
  *Ağırlık Karşılaştırma* (iki ağırlık seti yan yana ve ortak sonuç sayısı), *Test Sorguları* (her sonucun
  alakalılık derecesi ve metrikler), *Deney Sonuçları* (tablolar ve grafikler).
- **CLI:** `search` (filtreler, `--explain` ile zone dökümü), `compare`, `evaluate`, `stats`.

![Arama ekranı](figures/demo_arama.png)

---

## 7. Sınırlılıklar ve gelecek çalışmalar
1. **Sabit ağırlıkların sorgu tipine göre yetersizliği:** Aksesuar ve model sorguları en zor tiplerdir. Sorgu
   niyeti sınıflandırıcısıyla (ör. sorgudan kategori tahmini) **sorguya göre dinamik ağırlık** veya otomatik
   kategori filtresi uygulanabilir.
2. **Zone uzunluk normalizasyonu:** Kosinüs normalizasyonu kısa aksesuar başlıklarını ödüllendirir. BM25F gibi
   zone başına uzunluk parametreli bir modelle karşılaştırılabilir.
3. **Gerçek veri ve gerçek tıklamalar:** Bulgular gerçek bir pazaryeri kataloğu ve tıklama logu ile doğrulanmalı,
   tıklama modeli parametreleri logdan kestirilmelidir.
4. **Ölçek:** Bellek içi Python sözlükleri 10⁵–10⁶ ürüne kadar yeterlidir. Daha büyük kataloglar için disk tabanlı
   indeks ve postings sıkıştırma gerekir.
5. **Yazım hatası toleransı:** "samsng" gibi hatalı sorgular için k-gram/edit distance tabanlı düzeltme eklenebilir.

---

## 8. Kurulum ve yeniden üretilebilirlik
Python 3.10+ gerekir; ortam değişkeni veya API anahtarı yoktur. Ayrıntılı adımlar README.md'dedir.
```bash
git clone https://github.com/KULLANICI_ADI/zone-search.git && cd zone-search
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py                 # demo + değerlendirme
python main.py web             # web arayüzü
python main.py experiments     # tüm deneyler, tablolar, grafikler
python -m pytest -q            # 38 test
```

## Kaynaklar
1. Manning, C. D., Raghavan, P., Schütze, H. (2008). *Introduction to Information Retrieval*. Cambridge University
   Press. Bölüm 6.1 (Parametric and zone indexes, Weighted zone scoring, Learning weights), 6.3–6.4, 7.1.4, 8.
2. Craswell, N., Zoeter, O., Taylor, M., Ramsey, B. (2008). An experimental comparison of click position-bias models. *WSDM*.
3. Chapelle, O., Metzler, D., Zhang, Y., Grinspan, P. (2009). Expected reciprocal rank for graded relevance. *CIKM*.
4. Chuklin, A., Markov, I., de Rijke, M. (2015). *Click Models for Web Search*. Morgan & Claypool.
5. Can, F., Kocberber, S., Balcik, E., Kaynak, C., Ocalan, H. C., Vursavas, O. M. (2008). Information retrieval on
   Turkish texts. *JASIST*, 59(3), 407–421.
6. Robertson, S., Zaragoza, H., Taylor, M. (2004). Simple BM25 extension to multiple weighted fields. *CIKM*.
