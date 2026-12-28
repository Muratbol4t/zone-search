# Teknik Proje Raporu

**Çok Alanlı (Zone / Parametric) E-Ticaret Ürün Arama Motoru (Proje 1.2)**
Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği, 2026-2027 Güz

| Öğrenci No | Ad Soyad |
|---|---|
| 229920308 | Murat Bolat (ekip lideri) |
| 220911843 | Melik Şahin |
| 220911846 | Çağan Bartu Dağlıoğlu |

GitHub: https://github.com/KULLANICI_ADI/zone-search

## Özet

Bir ürünün başlık, marka, açıklama ve müşteri yorumu alanlarını ayrı indeksleyip ağırlıklı olarak birleştiren bir e-ticaret arama motoru geliştirildi. Sistem Türkçe ön işleme, zone kodlu ters dizin, üç Weighted Zone Score türü, BM25F, parametrik filtreler, sorgudan kısıt çıkarma, web arayüzü ve komut satırından oluşur. Projede verilen 0,4 / 0,3 / 0,2 / 0,1 ağırlıkları 1.828 ürün ve 114 etiketli sorguda NDCG@10 = 0,896 verdi; yalnızca başlıkta arama 0,666, düz BM25 0,715 aldı (Holm düzeltmeli p < 0,001). Tahmini CTR@10, yalnızca başlıkta aramadan %32 daha yüksek çıktı. 500 gerçek Amazon sorgusunda aynı ağırlıklar yine en iyi sabit kosinüs ayarı oldu, ancak fark küçük ve anlamsızdı.

## 1. Problem

"samsung telefon" aramasıyla üç farklı ürün eşleşir:

1. Markası Samsung olan, ama başlığında yalnızca "Galaxy A55" yazan telefon
2. Başlığında "Samsung" geçen, Spigen marka kılıf
3. Yorumunda "daha önce Samsung telefon kullanıyordum" yazan Xiaomi telefon

Bütün alanları tek metin sayan bir motor bunları ayırt edemez. Çözüm, terimin **hangi alanda** geçtiğini indekste tutmak ve alanlara farklı güven vermektir (Manning vd., 2008, Bölüm 6.1; bundan sonra IIR).

## 2. Kuramsal temel

### 2.1 Weighted Zone Score

> skor(q, d) = Σ g<sub>z</sub> · s<sub>z</sub>(q, d),  Σ g<sub>z</sub> = 1,  0 ≤ s<sub>z</sub> ≤ 1

g<sub>z</sub> alanın ağırlığı, s<sub>z</sub> sorgunun o alanla eşleşme skorudur. Üç s<sub>z</sub> tanımı kodlandı:

| Tür | s<sub>z</sub>(q, d) |
|---|---|
| Boole (IIR 6.1.1) | Alan sorgunun bütün terimlerini içeriyorsa 1, yoksa 0 |
| Kısmi | Alanda bulunan sorgu terimi sayısı / sorgu terimi sayısı |
| Kosinüs (varsayılan) | cos(q, d<sub>z</sub>), SMART lnc.ltc |

**lnc.ltc.** Doküman alanı (1 + log₁₀ tf) / ‖d<sub>z</sub>‖, sorgu (1 + log₁₀ tf) · log₁₀(N / df) / ‖q‖ ile ağırlıklandırılır. Sorgu normuna, o alanda geçmeyenler dahil bütün terimler girer. Bu ayrıntı önemlidir: terimler normdan düşürülürse marka alanı "samsung telefon kılıfı" sorgusunda tek terimle tam puan alır ve aksesuar sorguları bozulur (NDCG@10 0,99 → 0,58).

**Örnek.** "samsung telefon" sorgusunda ilk ürünün marka alanı yalnızca "Samsung"dır. idf(samsung) = 0,624 ve idf(telefon) = 0,451 olduğundan s<sub>marka</sub> = 0,624 / √(0,624² + 0,451²) = 0,811, katkısı 0,3 · 0,811 = 0,243'tür. Bütün döküm `python main.py explain "samsung telefon"` ile görülür.

### 2.2 BM25F

WZS alan skorlarını doğrusal toplar. BM25F ise önce terim frekanslarını alan ağırlığıyla birleştirir, doygunluğu sonra uygular (Robertson vd., 2004):

> tf′ = Σ w<sub>z</sub> · tf<sub>z</sub> / (1 − b + b · len<sub>z</sub> / avglen<sub>z</sub>)<br>
> skor = Σ idf<sub>t</sub> · tf′ · (k₁ + 1) / (k₁ + tf′)

k₁ = 1,2 ve b = 0,75 alındı. w<sub>z</sub> = 4 · g<sub>z</sub> seçildi; eşit ağırlıkta her alanın katsayısı 1 olur. idf = ln(1 + (N − df + 0,5) / (df + 0,5)).

### 2.3 Parametrik arama

Fiyat ve puan sıralı dizide tutulur; aralık ikili aramayla O(log N + m) sürede bulunur (m: aralıktaki ürün). Kategori ve marka, değerden ürün kümesine eşlemedir. Koşullar VE ile birleşir ve kesişim en küçük kümeden başlar (IIR 1.3).

### 2.4 Ağırlık öğrenme

- **En küçük kareler (IIR 6.1.2):** Σ (r − Σ g<sub>z</sub> s<sub>z</sub>)² hatası g ≥ 0, Σ g = 1 altında en küçüklenir. İki alanlı Boole durumunda kapalı çözüm (n₁₀r + n₀₁n) / (n₁₀r + n₁₀n + n₀₁r + n₀₁n) ile aynı sonucu verdiği testle doğrulandı.
- **Izgara arama:** toplamı 1 olan 286 ağırlık içinden NDCG@10'u en yüksek olan seçilir.

### 2.5 Kategori niyeti ve kalite skoru

Kategori, ürün başlıkları ve kategori adlarıyla eğitilen Multinomial Naive Bayes ile tahmin edilir (IIR 13.2). Statik kalite skoru, yorum sayısına göre düzeltilmiş puandır: q(d) = (n · puan + 50 · ortalama) / (n + 50) / 5. İstenirse net skor (1 − λ) · WZS + λ · q(d) olur (IIR 7.1.4).

### 2.6 Tahmini CTR

Tıklama kaydı olmadığı için iki tıklama modeli kullanıldı: konum tabanlı model, P(tık) = α(derece) / sıra^η (Craswell vd., 2008) ve kullanıcının tatmin olunca durduğu bağımlı tıklama modeli (Guo vd., 2009). İkincisinin üç kullanıcı profili literatürden alındı (Wang, 2024). Karşılaştırma için kaskad modelden türeyen ERR de hesaplandı (Chapelle vd., 2009).

## 3. Sistem mimarisi

```
İNDEKSLEME
  products.csv / .json  -->  load_catalog  -->  Product listesi
    Product listesi  -->  Preprocessor  -->  ZoneIndex     samsu: (202, (1,1,1,0)), ...
    Product listesi  -->  ParametricIndex                  fiyat, puan, kategori, marka
    Product listesi  -->  CategoryClassifier               Naive Bayes

ARAMA     "20.000 tl altı samsung telefon"
  1. parse_query             metin: "samsung telefon"      filtre: fiyat <= 20.000
  2. Preprocessor            terimler: samsu, telef
  3. ParametricIndex.select  izin verilen ürünler
  4. Ranker.score            izin verilen ürünlerde  Σ g·s
  5. heapq                   ilk k sonuç + alan katkıları
```

### 3.1 Modüller

| Modül | Görev |
|---|---|
| `catalog.py` | CSV / JSON okur; eksik alan, bozuk sayı, tekrar eden numara için açıklayıcı hata verir |
| `preprocessing.py` | Türkçe küçük harf, kesme işareti, durak kelime, gövdeleme, harf katlama |
| `index.py` | Zone kodlu ters dizin, sıralı liste kesişimi, sıkıştırılmış olarak diske yazma |
| `scoring.py` | `Ranker` soyut sınıfı ve altı yöntem |
| `parametric.py`, `query_parser.py` | Filtreler; "10-20 bin tl", "4 yıldız üstü" gibi ifadeleri filtreye çevirme |
| `intent.py` | Kategori tahmini |
| `engine.py` | Sorgu hattı, ilk k seçimi, skor dökümü |
| `evaluation.py`, `clicks.py`, `learning.py`, `significance.py` | Metrikler, tıklama modelleri, ağırlık öğrenme, istatistik testleri |
| `experiments/`, `app.py`, `main.py` | Deneyler, web arayüzü, ana çalıştırma dosyası |

Yeni bir sıralama yöntemi eklemek için `Ranker` sınıfından türeyip `RANKERS` sözlüğüne yazmak yeterlidir; komut satırı ve arayüz onu kendiliğinden listeler. Arama çekirdeği yalnızca `snowballstemmer` paketine bağlıdır.

### 3.2 İndeks yapısı

IIR iki tasarım önerir: her alana ayrı sözlük veya alanı gönderim listesine kodlamak. İkincisi seçildi. Her terimin listesi (ürün no, dört alanın tf değerleri) çiftlerinden oluşur ve ürün numarasına göre sıralıdır. Sözlük tek kalır (618 terim, 58.636 gönderim), bir terimin bütün alanları tek taramada okunur.

Boole skorlayıcı bu listeleri iki işaretçiyle O(x + y) sürede kesiştirir. Her gönderim, terimin geçtiği alanların bit maskesini taşır; maskelerin VE'si bütün terimleri birlikte içeren alanları verir. Kosinüs, kısmi ve BM25F terim terim (TAAT) toplama yapar.

### 3.3 Türkçe ön işleme

1. Küçük harf: I → ı, İ → i. Python'un `lower()` fonksiyonu bunu yanlış yapar.
2. Kesme işareti: "iPhone'a" → iphone, "De'Longhi" → delonghi.
3. Durak kelime temizliği. Harf katlamadan önce yapılır; yoksa "şu" ile "su geçirmez"deki "su" karışır.
4. F5 gövdeleme: ilk 5 harf. Rakam içeren kodlar (a55, 1000xm5) kırpılmaz.
5. Harf katlama: ı → i, ş → s. "kulaklik" yazan kullanıcıyı destekler. "Inspiron" gibi adların Türkçe kuralla "ınspiron" olup bulunamaması da böyle önlenir.

### 3.4 Karmaşıklık

| İşlem | Zaman |
|---|---|
| İndeks kurma | O(T), T: toplam kelime sayısı |
| Kosinüs / kısmi / BM25F | O(ℓ · Σ df<sub>t</sub>), ℓ = 4 alan |
| Boole kesişimi | O(Σ df<sub>t</sub>) |
| İlk k seçimi | O(n log k), n: eşleşen ürün |

## 4. Metodoloji

### 4.1 Veri

**Sentetik katalog.** 1.828 ürün, 12 kategori, 114 sorgu. Ürün önce gizli niteliklerle yaratılır, metin sonra yazılır; alaka dereceleri niteliklerden hesaplanır. Böylece etiketler metin eşleşmesine bakmaz. Gerçek pazaryeri sorunları (markasız başlık, rakip marka anan yorum, uyumlu aksesuar, anahtar kelime tekrarı) ayarlanabilir oranlarla eklenir.

**Gerçek veri.** Amazon ESCI veri setinden 500 test ve 200 geliştirme sorgusu, 13.956 ürün (Reddy vd., 2022). Etiketler insanlar tarafından verilmiştir. Yorum alanı yoktur ve dili İngilizcedir.

### 4.2 Deney ve ölçüm

- **Karşılaştırılanlar:** altı ağırlık ayarı, dört alan ağırlıklı yöntem (kosinüs, kısmi, Boole, BM25F) ve alan ayrımı yapmayan iki referans (BM25, TF-IDF).
- **Metrikler:** NDCG@10 (ana ölçü, kazanç 2^derece − 1), MAP@10, P@k, MRR ve tahmini CTR@10.
- **İstatistik:** aynı sorgular üzerinde eşleştirilmiş Wilcoxon testi, çoklu karşılaştırma için Holm düzeltmesi (Holm, 1979), sorgular üzerinden bootstrap güven aralığı.
- **Öğrenme:** ağırlıklar 5 katlı çapraz doğrulamayla, eğitimde görülmeyen sorgularda ölçüldü.
- **Dayanıklılık:** gürültü oranları tarandı, 20 farklı tohumla yeni katalog üretildi, sonuçlar gerçek veride tekrarlandı.

Bütün tablolar `python main.py experiments` ile yeniden üretilir.

## 5. Bulgular

Bütün tablolar ve yöntem ayrıntıları `docs/DENEY_RAPORU.md` dosyasındadır.

![Ağırlık ayarları](figures/e1_agirlik_ayarlari.png)

| Bulgu | Kanıt |
|---|---|
| Alan ağırlığı işe yarıyor | NDCG@10 0,896; yalnızca başlık 0,666, düz BM25 0,715; p < 0,001 |
| Tahmini CTR da aynı yönde | CTR@10 0,254; yalnızca başlık 0,192, yorum ağırlıklı 0,184 |
| Yoruma yüksek ağırlık zararlı | Yanlış markalı ürün oranı %0,9 → %22,1 |
| Sonuç rastgeleliğe bağlı değil | Üretilen 20 katalogun 20'sinde de proje ağırlıkları birinci |
| Kazancın kaynağı aksesuarlar ve özellikler | Yalnızca başlığa göre fark: varsayılan 0,262, aksesuarsız katalogda 0,114 |
| Kosinüste ağırlık öğrenmek kazandırmıyor | Çapraz doğrulamada +0,003, p = 0,83 |
| Kısmi yöntemde kazandırıyor | +0,029, p = 0,014; ağırlık 0,50 / 0,40 / 0,10 / 0,00 |
| Kategori filtresi niyet karışıklığını çözüyor | NDCG@10 0,886 → 0,980 |
| Gerçek veride etki küçük | ESCI'de yalnızca başlığa göre +0,0023 NDCG, anlamsız |
| Hızlı | Ortalama 1,5 ms; 43.872 üründe 52 ms |

## 6. Tartışma

**Alan ağırlığı ne zaman değerlidir?** Sentetik katalogda kazanç büyük, Amazon verisinde küçük çıktı. Nedenleri tek tek kaldıran deney, kazancın iki kaynağı olduğunu gösterdi: katalogdaki aksesuarlar ve başlıkta yazmayan özellikler. İkisi de yokken yalnızca başlıkta arama proje ağırlıklarına yetişiyor (fark 0,001). ESCI'de adayların yalnızca %3,5'i tamamlayıcı ürün olduğu için kazancın küçük kalması bununla uyumlu. Sonuç: alan ağırlığı, ana ürünle aksesuarın karıştığı ve bilginin alanlara dağıldığı kataloglarda değerlidir.

**Sabit ağırlığın sınırı.** Marka ağırlığını artırmak "iphone 15" gibi model aramalarını düzeltir, "samsung telefon kılıfı" gibi aksesuar aramalarını bozar. Hiçbir sabit ağırlık ikisini birden çözmez. Kategoriyi otomatik tahmin edip uygulamak da güvenilir olmadı; yanlış tahmin doğru sonuçları tamamen siliyor. Arayüz bu yüzden kategoriyi öneri olarak sunar ve kararı kullanıcıya bırakır.

**CTR bir kalite ölçüsü müdür?** Konum tabanlı modelde evet. Kullanıcının tatmin olunca durduğu modelde kötü listeler daha çok tıklama alabiliyor. CTR'ı alaka ölçüleriyle birlikte okumak gerekir.

## 7. Arayüz

![Arama ekranı](figures/demo_arama.png)

- **Arama:** vurgulu sonuçlar, alan katkı çubuğu, kategori ve marka dağılımı, kategori önerileri, skorun adım adım hesabı.
- **Ağırlık karşılaştırma:** aynı sorgu iki ağırlıkla yan yana; test sorgularında NDCG ve tahmini CTR.
- **Test sorguları** ve **Deney sonuçları:** etiketli sorgularda metrikler, bütün tablo ve grafikler.

![Karşılaştırma ekranı](figures/demo_karsilastirma.png)

Komut satırı aynı işlevleri sunar (`search`, `compare`, `explain`, `evaluate`, `stats`, `index`).

## 8. Doğrulama

112 otomatik test vardır. Skor formülleri, metrikler ve tıklama modelleri elle hesaplanmış değerlerle karşılaştırılır. Ayrıca deneylerde kullanılan hızlı hesap yolunun gerçek motorla aynı sıralamayı verdiği, depodaki verinin üreticiyle birebir aynı olduğu ve web arayüzünün hatasız açıldığı denetlenir.

## 9. Sınırlılıklar ve gelecek çalışma

- Katalog ve sorgular sentetiktir, CTR tahmindir. Gerçek tıklama kaydıyla doğrulama gerekir.
- Yorum alanının ağırlığı gerçek veriyle sınanamadı.
- F5 gövdeleme "kablosuz" ile "kablolu"yu ayıramaz; morfolojik çözümleyici denenebilir.
- Eş anlamlılar bağlanmaz: "laptop" araması, başlığında yalnızca "dizüstü bilgisayar" yazan ürünü kaçırabilir.
- Ağırlıklar sorgudan bağımsızdır. Sorgu tipine göre ağırlık seçmek model ve aksesuar aramalarını birlikte iyileştirebilir.

## 10. Modül sorumluları

| Üye | Modüller |
|---|---|
| Murat Bolat | `scoring.py`, `engine.py`, `query_parser.py`, `app.py`, `main.py` |
| Melik Şahin | `data/`, `catalog.py`, `preprocessing.py`, `index.py` |
| Çağan Bartu Dağlıoğlu | `parametric.py`, `intent.py`, `evaluation.py`, `clicks.py`, `experiments/` |

## Kaynaklar

1. Manning, C. D., Raghavan, P., Schütze, H. (2008). *Introduction to Information Retrieval*. Cambridge University Press.
2. Robertson, S., Zaragoza, H., Taylor, M. (2004). Simple BM25 extension to multiple weighted fields. *CIKM*, 42-49.
3. Can, F., Kocberber, S., Balcik, E., Kaynak, C., Ocalan, H. C., Vursavas, O. M. (2008). Information retrieval on Turkish texts. *JASIST*, 59(3), 407-421.
4. Craswell, N., Zoeter, O., Taylor, M., Ramsey, B. (2008). An experimental comparison of click position-bias models. *WSDM*.
5. Guo, F., Liu, C., Wang, Y. M. (2009). Efficient multiple-click models in web search. *WSDM*.
6. Chapelle, O., Metzler, D., Zhang, Y., Grinspan, P. (2009). Expected reciprocal rank for graded relevance. *CIKM*.
7. Wang, S. (2024). *Effective and secure federated online learning to rank*. arXiv:2412.19069.
8. Reddy, C. K., vd. (2022). Shopping Queries Dataset: A large-scale ESCI benchmark for improving product search. arXiv:2206.06588.
9. Holm, S. (1979). A simple sequentially rejective multiple test procedure. *Scandinavian Journal of Statistics*, 6(2), 65-70.
