# Deneysel Karşılaştırma Raporu
**Proje 1.2 — Çok Alanlı (Zone / Parametric) E-Ticaret Ürün Arama Motoru**
Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği · 2026-2027 Güz

**GitHub deposu:** https://github.com/KULLANICI_ADI/zone-search

| Öğrenci No | Ad Soyad |
|---|---|
| 229920308 | Murat Bolat (Ekip lideri) |
| 220911843 | Melik Şahin |
| 220911846 | Çağan Bartu Dağlıoğlu |

Tüm sayılar tek bir komutla yeniden üretilebilir:
```bash
python main.py experiments      # ~1 dk; çıktılar: results/*.csv, docs/figures/*.png
```

---

## 1. Deney düzeneği

| Öğe | Değer |
|---|---|
| Katalog | 1.014 ürün, 12 kategori (8 ana ürün + 4 aksesuar kategorisi), 4 zone: başlık, marka, açıklama, yorum |
| Test sorguları | 46 sorgu, 5 tip: Marka+Kategori (22), Sadece Marka (4), Model Adı (6), Kategori+Özellik (10), Aksesuar (4) |
| Alakalılık | Dereceli: 2 = tam istenen ürün, 1 = kısmen alakalı (doğru kategori/yanlış marka vb.), 0 = alakasız |
| Ön işleme | Türkçe case-folding (I→ı, İ→i), kesme işareti kuralı, durak kelime temizliği, F5 gövdeleme |
| Skorlayıcılar | Boole WZS (IIR klasik), Kısmi WZS, Kosinüs WZS (lnc.ltc, zone'a özgü IDF) |
| Metrikler | P@1, P@5, P@10, R@10, MAP@10, MRR, NDCG@10, tahmini CTR (PBM), CTR@3, ERR, beklenen tıklama |
| Anlamlılık | Eşleştirilmiş t-testi ve Wilcoxon işaretli sıra testi (sorgu başına NDCG@10) |

**Alakalılık etiketleri nasıl üretildi?** Katalog, gizli yapısal niteliklerden (gerçek kategori, marka, model,
özellik etiketleri) üretilmiştir. Etiketler bu gizli niteliklerden hesaplanır, **metinden değil**. Böylece bir
ağırlık setinin "metinde kelime eşleştirerek" etiketleri kopyalaması mümkün değildir. Katalogda bilinçli olarak
gerçek pazaryeri gürültüleri vardır: başlığında başka markanın modeli geçen aksesuarlar
("Apple iPhone 15 Uyumlu Silikon Kılıf", marka: Spigen), başlıkların %35'inde markanın yazmaması,
açıklamalarda uyumluluk ifadeleri ve yorumlarda rakip marka kıyaslamaları
("Daha önce Samsung telefon kullanıyordum").

---

## 2. E1 — Zone ağırlık kombinasyonları

![E1](figures/e1_weight_configs.png)

**Kosinüs WZS (lnc.ltc)** — 46 sorgu ortalaması

| Konfigürasyon | g (Başlık/Marka/Açıklama/Yorum) | NDCG@10 | MAP@10 | P@5 | P@10 | MRR | CTR@3 | ERR |
|---|---|---|---|---|---|---|---|---|
| **Hoca** | 0.40 / 0.30 / 0.20 / 0.10 | 0.873 | 0.826 | 0.870 | 0.837 | 0.900 | 0.872 | 0.779 |
| Eşit | 0.25 / 0.25 / 0.25 / 0.25 | 0.879 | 0.828 | 0.865 | 0.839 | 0.913 | 0.880 | 0.791 |
| Sadece Başlık | 1 / 0 / 0 / 0 | 0.651 | 0.522 | 0.591 | 0.589 | 0.669 | 0.648 | 0.597 |
| Marka Ağırlıklı | 0.30 / 0.50 / 0.15 / 0.05 | 0.871 | 0.825 | 0.870 | 0.833 | 0.900 | 0.873 | 0.780 |
| Açıklama Ağırlıklı | 0.20 / 0.10 / 0.60 / 0.10 | 0.827 | 0.706 | 0.826 | 0.739 | **0.973** | **0.927** | **0.835** |
| Yorum Ağırlıklı | 0.20 / 0.10 / 0.20 / 0.50 | 0.802 | 0.644 | 0.774 | 0.704 | 0.877 | 0.864 | 0.773 |
| Öğrenilmiş (ızgara) | 0.30 / 0.20 / 0.30 / 0.20 | **0.880** | **0.829** | 0.865 | **0.841** | 0.915 | 0.880 | 0.793 |

**Kısmi WZS** — en iyi skorlayıcı-konfigürasyon çifti MAP açısından burada çıkmıştır

| Konfigürasyon | NDCG@10 | MAP@10 | P@5 | P@10 | MRR | CTR@3 |
|---|---|---|---|---|---|---|
| **Hoca** | 0.876 | 0.809 | **0.891** | 0.815 | **0.955** | **0.915** |
| Eşit | 0.834 | 0.709 | 0.817 | 0.750 | 0.934 | 0.903 |
| Sadece Başlık | 0.738 | 0.584 | 0.717 | 0.626 | 0.861 | 0.842 |
| Marka Ağırlıklı | **0.884** | **0.838** | 0.883 | **0.844** | 0.931 | 0.896 |
| Açıklama Ağırlıklı | 0.719 | 0.608 | 0.696 | 0.617 | 0.855 | 0.846 |
| Yorum Ağırlıklı | 0.564 | 0.345 | 0.413 | 0.415 | 0.550 | 0.653 |

**Boole WZS** (IIR'deki klasik tanım): Hoca ağırlıkları NDCG@10 = 0.816, Yorum Ağırlıklı 0.550. Boole tanımı
çok terimli sorgularda zone'un *tüm* terimleri içermesini istediği için ("samsung telefon" → marka zone'unda
"telefon" yok → s_marka = 0) her iki daha esnek skorlayıcının da gerisinde kalmıştır.

**Bulgular**
1. **Tek alan yetersizdir.** "Sadece Başlık" bütün skorlayıcılarda en kötü iki konfigürasyondan biridir
   (kosinüste NDCG 0.651, Hoca'ya göre −0.22). Başlıkların %35'inde marka yoktur; marka zone'u bu bilgiyi telafi eder.
2. **Yorum zone'una yüksek ağırlık vermek zararlıdır.** Yorumlar rakip marka adlarıyla doludur. Yorum Ağırlıklı
   konfigürasyon kısmi skorlayıcıda MAP'i 0.809'dan 0.345'e düşürür.
3. **Hocanın ağırlıkları güçlü ve dengeli bir seçimdir.** Kosinüs skorlayıcıda Eşit ve Öğrenilmiş ağırlıklardan
   farkı istatistiksel olarak anlamsızdır (bkz. E4). Kısmi skorlayıcıda en yüksek P@5, MRR ve CTR@3 değerleri Hoca ağırlıklarına aittir.
4. **Metrikler farklı şeyleri ölçer.** "Açıklama Ağırlıklı" en yüksek MRR ve CTR@3'e sahiptir, ama NDCG ve MAP'te
   geridedir. Bu ayar, aksesuar sorgularında ilk sonucu doğru getirir ama listenin geri kalanında yanlış markaları
   öne çıkarır (E5). İlk sonuca odaklanan metrikler (MRR, CTR@3) ile listenin tamamını ölçen metrikler (NDCG, MAP)
   farklı ağırlıkları ödüllendirebilir.

---

## 3. E2 — Ağırlıkların öğrenilmesi (ızgara arama + çapraz doğrulama)

IIR 6.1.2'de önerildiği gibi zone ağırlıkları etiketli örneklerden öğrenilebilir. 0.1 adımlı simpleks üzerindeki
**286 ağırlık kombinasyonunun tamamı** denenmiştir (g₁+g₂+g₃+g₄ = 1, kosinüs skorlayıcı).

![E2](figures/e2_weight_heatmap.png)

| | Değer |
|---|---|
| Tüm veride en iyi ağırlık | 0.30 / 0.20 / 0.30 / 0.20 → NDCG@10 = 0.8805 |
| Hoca ağırlıklarının sırası | 286 kombinasyon içinde **25.** (NDCG 0.8725, en iyiden yalnızca 0.008 düşük) |

**2-katlı çapraz doğrulama** (sorgular tek/çift olarak ikiye bölündü):

| Kat | Eğitimde öğrenilen | Eğitim NDCG | **Test NDCG (öğrenilen)** | **Test NDCG (Hoca)** |
|---|---|---|---|---|
| 1 | 0.40 / 0.10 / 0.40 / 0.10 | 0.901 | 0.839 | **0.866** |
| 2 | 0.60 / 0.20 / 0.20 / 0.00 | 0.891 | 0.862 | **0.879** |

**Yorum:** Öğrenilen ağırlıklar eğitim kümesinde daha yüksek skor alsa da, görülmemiş sorgularda **her iki katta da**
Hoca'nın sabit ağırlıklarından daha kötüdür. 46 sorgu ile ağırlık öğrenmek aşırı öğrenmeye (overfitting) yol açar.
Isı haritasında Hoca noktasının (★) geniş ve düz bir "yüksek başarım platosunun" içinde olması, bu seçimin küçük
ağırlık değişikliklerine karşı **dayanıklı** olduğunu gösterir. En kötü bölge marka ağırlığının 0 olduğu alt satırdır.

---

## 4. E3 — Sorgu tipine göre başarım (Kosinüs WZS, NDCG@10)

![E3](figures/e3_by_query_type.png)

| Konfigürasyon | Marka+Kategori | Sadece Marka | Model Adı | Kategori+Özellik | Aksesuar |
|---|---|---|---|---|---|
| Hoca | 0.972 | 1.000 | 0.642 | 0.891 | 0.500 |
| Eşit | 0.987 | 1.000 | 0.646 | 0.884 | 0.500 |
| Sadece Başlık | 0.718 | 0.365 | 0.618 | 0.499 | **1.000** |
| Açıklama Ağırlıklı | 0.788 | 0.929 | 0.593 | **0.947** | 0.995 |
| Yorum Ağırlıklı | 0.819 | 0.932 | 0.646 | 0.892 | 0.590 |

- **Marka içeren sorgularda** marka zone'u belirleyicidir. "Sadece Başlık" ile "samsung" sorgusunun NDCG'si 0.365'e düşer.
- **Aksesuar sorguları** ters yönde çalışır. "samsung telefon kılıfı" sorgusunda marka zone'u (Samsung) telefonları
  kılıfların önüne çeker (NDCG 0.50). Hiçbir sabit ağırlık her sorgu tipi için en iyi değildir. Bu, **sorgu niyetine göre
  ağırlık seçimi** ya da **kategori filtresi** ihtiyacını gösterir (bkz. E6).
- **Model adı sorguları** ("iphone 15", "galaxy a55") en zor tiptir (≈0.64). Kısa aksesuar başlıkları
  ("Apple iPhone 15 Uyumlu Silikon Kılıf") sorguyla neredeyse birebir eşleşir ve kosinüs normalizasyonu kısa
  başlıkları ödüllendirir.

---

## 5. E4 — İstatistiksel anlamlılık (Kosinüs WZS, NDCG@10, n = 46 sorgu)

| Karşılaştırma | Ortalama fark | Kazanan / kaybeden sorgu | t-testi p | Wilcoxon p | Anlamlı (α=0.05) |
|---|---|---|---|---|---|
| Eşit − Hoca | +0.006 | 7 / 7 | 0.363 | 0.502 | Hayır |
| Sadece Başlık − Hoca | −0.221 | 6 / 27 | 0.0013 | 0.0003 | **Evet** |
| Marka Ağırlıklı − Hoca | −0.002 | 4 / 4 | 0.381 | 0.711 | Hayır |
| Açıklama Ağırlıklı − Hoca | −0.045 | 13 / 21 | 0.288 | 0.025 | **Evet** (Wilcoxon) |
| Yorum Ağırlıklı − Hoca | −0.070 | 8 / 26 | 0.0008 | 0.0002 | **Evet** |

Hoca ağırlıklarından **anlamlı biçimde daha iyi** bir sabit konfigürasyon bulunamamıştır. Sadece Başlık, Yorum
Ağırlıklı ve (Wilcoxon'a göre) Açıklama Ağırlıklı konfigürasyonları anlamlı biçimde daha kötüdür. NDCG farkları
normal dağılmadığı için parametrik olmayan Wilcoxon testi daha güvenilirdir.

---

## 6. E5 — Gürültü analizi (marka ve model sorguları, ilk 10 sonuç)

![E5](figures/e5_noise.png)

| Konfigürasyon | Aksesuar sızma oranı | Yanlış marka oranı |
|---|---|---|
| Hoca | 6.3% | 7.5% |
| Eşit | 6.3% | 7.2% |
| Sadece Başlık | **27.5%** | **36.9%** |
| Açıklama Ağırlıklı | 13.4% | 26.9% |
| Yorum Ağırlıklı | 6.3% | 29.4% |

Marka zone'u kaldırıldığında ilk 10 sonucun üçte biri yanlış markaya aittir. Yorum ağırlığı arttıkça yanlış marka
oranı 7.5%'ten 29.4%'e çıkar. Bunun nedeni "Daha önce **Samsung** telefon kullanıyordum" gibi yorumlardır. Bu,
yorum zone'una düşük (0.1) ağırlık verilmesini nicel olarak destekler.

---

## 7. E6 — Parametrik filtrelerin etkisi

Kategori niyeti bilinen 36 sorguda, sorgu metnine ek olarak doğru kategori filtresi uygulanmıştır (Hoca ağırlıkları, kosinüs):

| | Filtresiz | Kategori filtreli |
|---|---|---|
| NDCG@10 | 0.897 | **0.970** |
| P@10 | 0.869 | **0.947** |
| Aksesuar sorguları NDCG@10 | 0.500 | **1.000** |

Filtreler, zone ağırlıklarının çözemediği niyet karışıklığını (telefon mu, kılıf mı?) tamamen ortadan kaldırır.

**Filtreli sorgu gecikmesi** (46 sorgu × 20 tekrar):

| Filtre | Ort. aday ürün | Ort. ms | p95 ms |
|---|---|---|---|
| Filtre yok | 197.7 | 0.80 | 1.67 |
| Kategori | 35.0 | 0.18 | 0.51 |
| Fiyat ≤ 20.000 | 133.1 | 0.54 | 1.00 |
| Puan ≥ 4.5 | 55.9 | 0.28 | 0.52 |
| Kategori + Fiyat + Puan | 2.5 | **0.06** | 0.11 |

Parametrik filtreler aday kümesini skorlamadan **önce** daralttığı için sorguyu yavaşlatmaz, tersine 13 kata kadar
hızlandırır. Bu, IIR'deki "önce küçük kümeden kesişim" ilkesinin bir uygulamasıdır.

---

## 8. E7 — Tahmini tıklama oranı (CTR)

Gerçek tıklama logu olmadığından literatürdeki iki standart tıklama modeli kullanılmıştır:

- **Position-Based Model (PBM):** P(tık | i) = θᵢ · α(gᵢ). θᵢ = 1/iᵑ (konum yanlılığı, η = 1),
  α(0)=0.05, α(1)=0.30, α(2)=0.90. CTR@k = 1 − Πᵢ≤ₖ (1 − θᵢ·αᵢ)
- **Cascade Model:** kullanıcı yukarıdan aşağı okur, tıkladığı üründen s(g) olasılıkla tatmin olup çıkar.
  46 sorgu × 500 sanal oturum simüle edilmiştir.

![E7](figures/e7_click_model.png)

| Konfigürasyon | CTR@3 (PBM) | CTR@10 (PBM) | Beklenen tık/oturum | Tatmin oranı (simülasyon) |
|---|---|---|---|---|
| Hoca | 0.872 | 0.918 | 2.30 | 0.955 |
| Eşit | 0.880 | 0.924 | 2.32 | 0.955 |
| Sadece Başlık | **0.648** | 0.775 | 1.71 | 0.905 |
| Açıklama Ağırlıklı | **0.927** | 0.965 | 2.26 | 0.997 |
| Yorum Ağırlıklı | 0.864 | 0.922 | 2.15 | 0.976 |

**η duyarlılığı** (CTR@10): η = 0.5 / 1.0 / 1.5 için Hoca 0.954 / 0.918 / 0.877, Sadece Başlık 0.878 / 0.775 / 0.693.
Konfigürasyonların sıralaması η'dan bağımsızdır, yani sonuç konum yanlılığı varsayımına bağlı değildir.

**Yorum:** "En az bir tıklama" olasılığı (CTR@10) 10 sonuçta tavana yaklaştığı için ayırt edici değildir. Mobil
ekranda görünen ilk 3 ürüne bakan CTR@3 daha bilgilidir. Bu metrikte Sadece Başlık 0.65'e düşerken diğerleri
0.86–0.93 bandındadır. CTR, kullanıcının ilk birkaç sonuca bakması nedeniyle MRR ile yüksek korelasyonludur.

---

## 9. E8 — Gövdeleme karşılaştırması (Hoca ağırlıkları)

| Gövdeleme | Sözlük boyutu | Kısmi WZS NDCG@10 | Kısmi WZS MAP@10 | Kosinüs WZS NDCG@10 |
|---|---|---|---|---|
| Yok | 526 | 0.864 | 0.798 | 0.874 |
| Snowball (Türkçe) | 502 | 0.872 | 0.802 | 0.874 |
| **F5 (ilk 5 harf)** | **490** | **0.876** | **0.809** | 0.873 |

F5, en küçük sözlükle kısmi skorlayıcıda en iyi sonucu vermiştir. Snowball bazı isimlerde tutarsızdır
("Spor Ayakkabı" → *ayakkabı*, "Koşu Ayakkabısı" → *ayakkabıs*). Ürün metinleri kısa ve çekim eki az olduğu için
farklar küçüktür. Haber gibi uzun Türkçe metinlerde bu farkın büyümesi beklenir (Can vd., 2008).

---

## 10. E9 — Gecikme ve indeks

| | Değer |
|---|---|
| İndeks inşa süresi | ≈ 70 ms (1.014 ürün) |
| Sözlük / postings / zone kaydı | 490 terim / 30.326 / 35.102 |
| Sorgu gecikmesi (Kosinüs, 46 sorgu × 30 tekrar) | ort. 0.94 ms, medyan 0.81 ms, p95 2.05 ms (≈1.070 sorgu/sn) |
| Boole / Kısmi | ort. 1.13 ms / 1.01 ms |

Zone bilgisi postings içine kodlandığı için (IIR 6.1, şekil 6.3) üç skorlayıcı da tek bir postings taramasıyla çalışır.

---

## 11. E10 — Statik kalite skoru (ürün puanı)

net_skor = (1 − λ)·WZS + λ·(puan / 5)

| λ | NDCG@10 | P@10 | CTR@10 | İlk 10'un ort. puanı |
|---|---|---|---|---|
| 0.0 | 0.873 | 0.837 | 0.918 | 4.21 |
| 0.1 | 0.868 | 0.828 | 0.913 | 4.31 |
| 0.2 | 0.863 | 0.820 | 0.919 | 4.40 |
| 0.3 | 0.848 | 0.802 | 0.918 | 4.49 |
| 0.5 | 0.756 | 0.691 | 0.894 | 4.67 |

λ ≤ 0.2 aralığında alakalılık kaybı küçüktür (−0.01 NDCG), ilk sayfadaki ortalama ürün puanı ise 4.21'den 4.40'a
çıkar. λ = 0.5'te alakalılık belirgin şekilde bozulur. Gerçek bir sistemde λ ≈ 0.1–0.2 makul bir ödünleşimdir.

---

## 12. Sonuç

1. Zone ağırlıklandırma tek alanlı aramaya göre **anlamlı ölçüde** üstündür (NDCG +0.22, p < 0.001).
2. Hocanın önerdiği **0.4 / 0.3 / 0.2 / 0.1** ağırlıkları 286 kombinasyon içinde ilk %9'dadır. Çapraz doğrulamada
   veriden öğrenilen ağırlıklardan daha iyi genelleşir ve daha iyi olduğu anlamlı biçimde gösterilebilen bir alternatif yoktur.
3. Yorum zone'u gürültülüdür. Yüksek ağırlık yanlış marka oranını 4 kat artırır.
4. Hiçbir sabit ağırlık tüm sorgu tiplerinde en iyi değildir. Aksesuar ve model sorgularındaki hatalar
   **parametrik kategori filtresiyle** giderilir (NDCG 0.90 → 0.97).
5. En dengeli kurulum: **Kısmi WZS veya Kosinüs WZS + Hoca ağırlıkları + kategori filtresi + λ ≈ 0.1**.

## 13. Geçerlilik tehditleri

- Katalog ve alakalılık etiketleri sentetiktir. Gürültü türleri gerçek pazaryerlerinden esinlenmiş olsa da oranlar
  bizim seçimimizdir. Bulgular gerçek kullanıcı verisiyle doğrulanmalıdır.
- CTR, gerçek tıklama logu değil, tıklama modellerinden elde edilen bir **tahmindir**. Model parametreleri (θ, α, s)
  varsayımdır. η duyarlılık analizi sıralamanın değişmediğini gösterse de mutlak değerler yorumlanmamalıdır.
- 46 sorgu küçük bir test kümesidir. İstatistiksel testler bu nedenle ölçülü yorumlanmıştır.
