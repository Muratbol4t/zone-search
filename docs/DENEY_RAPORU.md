# Deneysel Karşılaştırma Raporu

**Çok Alanlı (Zone / Parametric) E-Ticaret Ürün Arama Motoru (Proje 1.2)**
Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği, 2026-2027 Güz

| Öğrenci No | Ad Soyad |
|---|---|
| 229920308 | Murat Bolat (ekip lideri) |
| 220911843 | Melik Şahin |
| 220911846 | Çağan Bartu Dağlıoğlu |

GitHub: https://github.com/KULLANICI_ADI/zone-search

Araştırma sorusu: farklı alan (zone) ağırlıkları arama hassasiyetini ve kullanıcı tıklama oranı (CTR) tahminini nasıl etkiler?

## Kısa cevap

- Projede verilen 0,4 / 0,3 / 0,2 / 0,1 ağırlıkları, denenen altı ayar içinde kosinüs yönteminde en iyi sonucu verdi: NDCG@10 = 0,896. Yalnızca başlıkta arama 0,666, alan ayrımı yapmayan BM25 0,715 aldı.
- Tahmini CTR@10, yalnızca başlıkla aramada %24, yorum ağırlıklı aramada %28 daha düşük.
- Sonuç üreticinin rastgeleliğine bağlı değil: rastgele üretilen 20 farklı katalogun 20'sinde de proje ağırlıkları birinci oldu.
- Gerçek Amazon verisinde aynı ağırlıklar denenen sabit kosinüs ayarları içinde yine birinci, ama fark çok küçük: yalnızca başlığa göre +0,002 NDCG, istatistiksel olarak anlamsız. Sentetik katalogdaki büyük fark gerçek veriye aynen taşınmıyor.
- En zayıf nokta model aramaları ("iphone 15"): kılıf ve şarj aletleri telefonun önüne geçiyor. Kullanıcı kategoriyi seçince bu sorgularda NDCG@10 0,66'dan 0,99'a çıkıyor.

## 1. Deney düzeni

**Katalog.** 1.828 Türkçe ürün, 8 ana kategori ve 4 aksesuar kategorisi. Her ürün önce gizli niteliklerle (kategori, marka, model, özellikler) yaratılır, metinler sonra yazılır. Alaka dereceleri metinden değil bu niteliklerden hesaplanır; açıklamasında yazmasa bile OLED panelli bir televizyon "oled televizyon" için alakalıdır.

**Bilerek eklenen sorunlar.** Ana ürünlerin yaklaşık %35'inin başlığında marka yok; %4'ünde marka alanı "Diğer"; özelliklerin %25'i açıklamada geçmiyor; yorumların %30'u rakip markayı anıyor; aksesuar başlıklarında başka markanın modeli yazıyor; açıklamaların %6'sında anahtar kelime tekrarı var.

**Sorgular.** 114 sorgu: marka + kategori (32), marka (10), model (20), özellik + kategori (26), marka + özellik (14), aksesuar (12). Derece 2: istenen ürün; 1: doğru kategori, bir koşul eksik; 0: alakasız.

**Ağırlık ayarları** (başlık / marka / açıklama / yorum):

| Ayar | Ağırlık |
|---|---|
| Proje | 0,40 / 0,30 / 0,20 / 0,10 |
| Eşit | 0,25 / 0,25 / 0,25 / 0,25 |
| Sadece başlık | 1,00 / 0,00 / 0,00 / 0,00 |
| Marka ağırlıklı | 0,30 / 0,50 / 0,15 / 0,05 |
| Açıklama ağırlıklı | 0,20 / 0,10 / 0,60 / 0,10 |
| Yorum ağırlıklı | 0,20 / 0,10 / 0,20 / 0,50 |

**Yöntemler.** Üç Weighted Zone Score türü (kosinüs, kısmi, Boole), BM25F ve alan ayrımı yapmayan iki referans (BM25, TF-IDF). Aksi yazılmadıkça sonuçlar kosinüs yöntemine aittir.

**Ölçüm.** NDCG@10 (kazanç 2^derece − 1), MAP@10, P@5, P@10, MRR ve tahmini CTR. Farklar aynı sorgular üzerinde eşleştirilmiş Wilcoxon testiyle sınandı, p değerleri Holm yöntemiyle düzeltildi. Güven aralıkları sorgular üzerinden 10.000 tekrarlı bootstrap ile bulundu.

Gecikme dışındaki bütün sayılar `python main.py experiments` komutuyla aynen yeniden üretilir.

## 2. Ağırlık ayarları ve yöntemler (E1)

![E1](figures/e1_agirlik_ayarlari.png)

Kosinüs yöntemi:

| Ayar | NDCG@10 | MAP@10 | P@5 | P@10 | MRR |
|---|---:|---:|---:|---:|---:|
| Proje | 0,896 | 0,854 | 0,904 | 0,875 | 0,939 |
| Eşit | 0,872 | 0,826 | 0,863 | 0,860 | 0,911 |
| Sadece başlık | 0,666 | 0,557 | 0,596 | 0,639 | 0,670 |
| Marka ağırlıklı | 0,875 | 0,847 | 0,875 | 0,865 | 0,895 |
| Açıklama ağırlıklı | 0,730 | 0,649 | 0,693 | 0,702 | 0,756 |
| Yorum ağırlıklı | 0,625 | 0,482 | 0,551 | 0,586 | 0,594 |

- **Tek alan yetmiyor.** Yalnızca başlıkta aramada kısa aksesuar başlıkları öne geçiyor, "gürültü engelleyen" gibi özellikler ise başlıkta hiç yazmıyor (nedenler Bölüm 8'de ayrıştırıldı).
- **Yoruma yüksek ağırlık vermek zararlı.** "Daha önce Samsung telefon kullanıyordum" yazan bir yorum, başka marka bir ürünü "samsung telefon" aramasına sokuyor.
- **Tek bir "en iyi" ağırlık yok, yönteme bağlı.** Kısmi yöntemde marka ağırlıklı ayar (0,919) proje ağırlıklarını (0,901) geçiyor.
- **Kitaptaki Boole tanımı katı kalıyor** (0,734). Bir alanın sorgudaki bütün terimleri içermesini istiyor; "samsung telefon" için marka alanı hiçbir zaman 1 alamıyor.
- **BM25F de alan ağırlığından kazanıyor:** düz BM25 0,715, proje ağırlıklı BM25F 0,784.

## 3. İstatistiksel anlamlılık (E4)

![E4](figures/e4_anlamlilik.png)

| Proje ağırlıklarına göre | NDCG@10 farkı | %95 GA | Kazanan / kaybeden sorgu | Wilcoxon p | Holm p | Anlamlı |
|---|---:|---:|---:|---:|---:|---:|
| Eşit | −0,023 | [−0,050; −0,000] | 9 / 28 | 0,004 | 0,008 | evet |
| Sadece başlık | −0,230 | [−0,291; −0,171] | 5 / 57 | < 0,001 | < 0,001 | evet |
| Marka ağırlıklı | −0,021 | [−0,065; +0,017] | 18 / 8 | 0,341 | 0,341 | hayır |
| Açıklama ağırlıklı | −0,166 | [−0,219; −0,115] | 11 / 51 | < 0,001 | < 0,001 | evet |
| Yorum ağırlıklı | −0,271 | [−0,333; −0,208] | 4 / 75 | < 0,001 | < 0,001 | evet |
| BM25F | −0,112 | [−0,165; −0,062] | 12 / 30 | < 0,001 | < 0,001 | evet |
| Düz BM25 | −0,181 | [−0,240; −0,124] | 8 / 53 | < 0,001 | < 0,001 | evet |
| Düz TF-IDF | −0,194 | [−0,255; −0,137] | 7 / 60 | < 0,001 | < 0,001 | evet |

Marka ağırlıklı ayar dışındaki bütün farklar düzeltmeden sonra da anlamlı. Eşit ağırlıkla fark küçük ve t-testi sınırda (p = 0,067); bu sonucu kesin saymamak gerekir.

## 4. Sorgu tipleri ve hata türleri (E3)

![E3](figures/e3_sorgu_tipi.png)

- **Model sorguları** en zor tip (0,66). "Apple iPhone 15 Uyumlu Silikon Kılıf" kısa bir başlık olduğu için uzunluk normu küçük kalıyor ve kılıf, telefonun kendisinden yüksek skor alıyor.
- **Marka ağırlığını artırmanın bedeli var.** Model sorgularını düzeltiyor (0,66 → 0,76), aksesuar sorgularını bozuyor (0,99 → 0,58): "samsung telefon kılıfı" yazınca kılıf yerine Samsung telefon geliyor.

Ana ürün aranan markalı sorguların ilk 10 sonucundaki hatalar:

| Ayar | Araya giren aksesuar | Yanlış markalı ürün |
|---|---:|---:|
| Proje | %12,1 | %0,9 |
| Eşit | %14,5 | %1,4 |
| Sadece başlık | %23,6 | %3,5 |
| Marka ağırlıklı | %6,4 | %0,0 |
| Açıklama ağırlıklı | %25,5 | %13,2 |
| Yorum ağırlıklı | %29,7 | %22,1 |

## 5. Tahmini tıklama oranı (E5)

Gerçek tıklama kaydı olmadığı için CTR modelle tahmin edildi. Ana ölçü konum tabanlı modeldir (PBM): P(tık) = α(derece) / sıra. α değerleri 0,05 / 0,50 / 0,95.

![E5](figures/e5_ctr.png)

| Ayar | CTR@10 | Projeye göre | Farkın %95 GA'sı | CTR@1 | İlk 3'te en az bir tık |
|---|---:|---:|---:|---:|---:|
| Proje | 0,254 | — | — | 0,887 | 0,921 |
| Eşit | 0,246 | −%3,0 | [−0,015; −0,002] | 0,855 | 0,894 |
| Sadece başlık | 0,192 | −%24,4 | [−0,079; −0,046] | 0,642 | 0,696 |
| Marka ağırlıklı | 0,246 | −%2,9 | [−0,019; +0,002] | 0,847 | 0,882 |
| Açıklama ağırlıklı | 0,210 | −%17,3 | [−0,058; −0,030] | 0,721 | 0,766 |
| Yorum ağırlıklı | 0,184 | −%27,6 | [−0,087; −0,054] | 0,591 | 0,692 |

- CTR sıralaması NDCG sıralamasıyla aynı (Kendall τ = 1,00).
- Sonuç, konum etkisinin gücüne bağlı değil: η 0 ile 2 arasında değiştirildiğinde proje ağırlıkları hep birinci (`results/e5_eta_duyarliligi.csv`).
- **CTR tek başına yanıltabilir.** İkinci model (bağımlı tıklama modeli, DCM) kullanıcının aradığını bulunca durduğunu varsayar. Hiç durmayan "kusursuz" kullanıcıda sıralama aynı (τ = 1,00); "hedef odaklı" kullanıcıda τ = −0,47, "keşfeden" kullanıcıda τ = −1,00, yani sıralama tersine dönüyor. Kötü listede kullanıcı aradığını bulamayıp daha çok ürüne tıklıyor. Bu yüzden CTR, NDCG gibi bir alaka ölçüsüyle birlikte okunmalı.

## 6. Ağırlıklar veriden öğrenilebilir mi? (E2)

0,1 adımla toplamı 1 olan 286 ağırlığın hepsi denendi. Ayrıca IIR 6.1.2'deki en küçük kareler yöntemi uygulandı. Öğrenilen ağırlıklar 5 katlı çapraz doğrulamayla, eğitimde görülmeyen sorgularda ölçüldü.

![E2](figures/e2_agirlik_yuzeyi.png)

| Yöntem | Ağırlık kaynağı | Test NDCG@10 | Fark | Holm p |
|---|---|---:|---:|---:|
| Kosinüs WZS | Proje (sabit) | 0,896 | — | — |
| Kosinüs WZS | ızgara | 0,899 | +0,003 | 0,828 |
| Kosinüs WZS | en küçük kareler | 0,791 | −0,105 | 0,002 |
| Kısmi WZS | Proje (sabit) | 0,901 | — | — |
| Kısmi WZS | ızgara | 0,930 | +0,029 | 0,014 |
| Kısmi WZS | en küçük kareler | 0,910 | +0,010 | 0,125 |

- **Kosinüste öğrenmek kazandırmadı.** Proje ağırlıkları 286 nokta içinde 7. sırada ve ızgara aramayla fark anlamsız.
- **Kısmi yöntemde kazandırdı.** Beş katın beşinde de 0,50 / 0,40 / 0,10 / 0,00 seçildi; +0,029 NDCG, p = 0,014. Proje ağırlıkları burada 19. sırada.
- **En küçük kareler kosinüste kötü** (0,791). Yöntem skoru 0/1 etiketine yaklaştırmaya çalışır, sıralamayı düzeltmeye değil; kosinüs skorları ise 1'den çok uzaktır.
- Yüzey geniş ve düz: marka 0,3-0,4 ve başlık 0,2-0,4 aralığında sonuç az değişiyor. Marka ağırlığı 0 olunca başarım belirgin düşüyor.

## 7. Parametrik filtreler (E6)

Kategori niyeti belli olan 104 sorguda kategori filtresi:

| Kategori filtresi | NDCG@10 | Yalnız model sorguları | P@10 | MRR | Uygulanan sorgu | Yanlış kategori |
|---|---:|---:|---:|---:|---:|---:|
| filtre yok | 0,886 | 0,664 | 0,863 | 0,933 | 0 | 0 |
| kullanıcı seçer | 0,980 | 0,993 | 0,960 | 1,000 | 104 | 0 |
| otomatik (eşik 0,5) | 0,905 | 0,943 | 0,887 | 0,923 | 104 | 8 |
| otomatik (eşik 0,8) | 0,870 | 0,664 | 0,850 | 0,911 | 75 | 3 |
| otomatik (eşik 0,95) | 0,882 | 0,664 | 0,862 | 0,924 | 69 | 1 |

Kategoriyi Naive Bayes ile tahmin edip **otomatik** uygulamak güvenilir bir kazanç sağlamadı: tek bir yanlış tahmin o sorgunun bütün doğru sonuçlarını siliyor ("hızlı şarjlı telefon" → Şarj Aleti). Bu nedenle arayüz kategoriyi kendiliğinden uygulamaz, düğme olarak önerir.

| Filtre | Ort. eşleşen ürün | Ort. ms | p95 ms |
|---|---:|---:|---:|
| filtre yok | 336 | 1,00 | 2,37 |
| puan ≥ 4,5 | 93 | 0,74 | 1,75 |
| fiyat ≤ 20.000 | 220 | 0,83 | 1,65 |
| kategori | 57 | 0,26 | 0,85 |
| kategori + fiyat + puan | 3 | 0,14 | 0,26 |

Filtre, skorlamadan önce uygulandığı için aramayı yavaşlatmıyor, hızlandırıyor.

## 8. Sonuç bizim seçimlerimize mi bağlı? (E7)

Sentetik veride en ciddi itiraz, gürültü oranlarını bizim seçmiş olmamızdır. İki kontrol yapıldı.

**Oranları değiştirmek.** Rakip marka anan yorum oranı 0-0,6, markasız başlık oranı 0-0,7 arasında tarandı (her nokta 5 katalog):

![E7](figures/e7_gurultu_taramasi.png)

Proje ağırlıkları on noktanın hepsinde önde. Yorumlarda hiç rakip marka olmasa bile yorum ağırlıklı ayar geride kalıyor; yani sonuç yalnızca eklediğimiz gürültüden doğmuyor.

**Rastgeleliği değiştirmek.** 20 yeni katalog:

| Ayar | Ort. NDCG@10 | Std. sapma | En az | En çok | Birincilik |
|---|---:|---:|---:|---:|---:|
| Proje | 0,898 | 0,005 | 0,890 | 0,907 | 20 / 20 |
| Eşit | 0,870 | 0,006 | 0,857 | 0,882 | 0 / 20 |
| Sadece başlık | 0,655 | 0,005 | 0,646 | 0,662 | 0 / 20 |
| Marka ağırlıklı | 0,875 | 0,004 | 0,863 | 0,880 | 0 / 20 |
| Açıklama ağırlıklı | 0,734 | 0,007 | 0,721 | 0,744 | 0 / 20 |
| Yorum ağırlıklı | 0,626 | 0,010 | 0,612 | 0,647 | 0 / 20 |

**Yalnızca başlık neden geride?** Olası nedenler tek tek kaldırıldı (aksesuar sorguları hariç, 5 katalog ortalaması):

| Katalog | Proje | Sadece başlık | Fark | Fark: özellik içermeyen sorgu | Fark: özellik içeren sorgu |
|---|---:|---:|---:|---:|---:|
| varsayılan katalog | 0,887 | 0,626 | 0,262 | 0,198 | 0,360 |
| her başlıkta marka var | 0,898 | 0,623 | 0,275 | 0,199 | 0,394 |
| aksesuar yok | 0,976 | 0,862 | 0,114 | 0,016 | 0,265 |
| ikisi birden | 0,983 | 0,872 | 0,111 | 0,001 | 0,282 |

Farkın iki kaynağı var: katalogdaki **aksesuarlar** ve **başlıkta yazmayan özellikler**. İkisi de olmayınca fark 0,001'e iniyor. Markanın başlıkta yazmaması ise tek başına etkili değil: bütün başlıklara marka eklenince fark kapanmıyor.

## 9. Gerçek veriyle doğrulama: Amazon ESCI (E11)

Sentetik sonucu sınamak için gerçek Amazon sorguları, gerçek ürünler ve insan etiketleri kullanıldı (Reddy vd., 2022): 13.956 ürün, 500 test sorgusu, 10.125 etiket. Görev, her sorgunun etiketli ürünlerini yeniden sıralamak. Veri İngilizce ve **müşteri yorumu içermiyor**; yorum alanı boş kaldı. Öğrenilmiş ağırlık (0,55 / 0,20 / 0,25 / 0,00) ayrı 200 sorguda seçildi. NDCG kazançları veri setinin resmî değerleridir (1 / 0,1 / 0,01 / 0).

![E11](figures/e11_esci.png)

| Sistem | NDCG | MRR | CTR@10 | Fark (NDCG) | Holm p |
|---|---:|---:|---:|---:|---:|
| Rastgele | 0,7381 | 0,599 | 0,174 | −0,0823 | < 0,001 |
| Kosinüs WZS, Proje | 0,8205 | 0,751 | 0,197 | — | — |
| Kosinüs WZS, Eşit | 0,8195 | 0,751 | 0,197 | −0,0010 | 0,850 |
| Kosinüs WZS, Sadece başlık | 0,8182 | 0,749 | 0,197 | −0,0023 | 0,850 |
| Kosinüs WZS, Marka ağırlıklı | 0,8174 | 0,741 | 0,196 | −0,0031 | 0,015 |
| Kosinüs WZS, Açıklama ağırlıklı | 0,8133 | 0,734 | 0,195 | −0,0072 | 0,582 |
| Kosinüs WZS, Öğrenilmiş | 0,8243 | 0,759 | 0,198 | +0,0038 | 0,139 |
| Kısmi WZS, Proje | 0,8163 | 0,751 | 0,197 | −0,0041 | 1,000 |
| Boole WZS, Proje | 0,7976 | 0,731 | 0,189 | −0,0229 | 0,006 |
| BM25F, Proje | 0,8291 | 0,764 | 0,199 | +0,0086 | 0,594 |
| Düz BM25 | 0,8254 | 0,755 | 0,199 | +0,0049 | 1,000 |
| Düz TF-IDF | 0,8175 | 0,748 | 0,196 | −0,0030 | 1,000 |

- **Sıralama korunuyor, fark küçülüyor.** Proje ağırlıkları sabit kosinüs ayarları içinde yine birinci, ama yalnızca başlığa göre kazancı +0,0023 ve anlamsız.
- **Olası neden:** Bölüm 8'e göre alan ağırlığının en büyük kazancı aksesuarları ayıklamak. ESCI'de sıralanan adayların yalnızca %3,5'i tamamlayıcı ürün (C); bizim katalogda aksesuar oranı %16,6. Ayıklanacak ürün az olunca kazanç da küçülüyor. Bu açıklama iki deneyle uyumlu, ama ESCI üzerinde ayrıca sınanmadı.
- Marka ağırlığını 0,5'e çıkarmak gerçek veride küçük ama anlamlı bir kayba yol açıyor (p = 0,015).
- **En yüksek ortalama BM25F'te** (0,8291), ancak fark düzeltmeden sonra anlamlı değil (p = 0,59). Uzun Amazon açıklamalarında BM25'in terim doygunluğu işe yarıyor olabilir; bizim kısa metinlerimizde kosinüs öndeydi.
- Boole yöntemi burada da anlamlı biçimde kötü.

## 10. Ön işleme (E8)

| Gövdeleme | Sözlük | NDCG@10 | katlamasız | Türkçe karaktersiz sorgu | katlamasız |
|---|---:|---:|---:|---:|---:|
| yok | 684 | 0,877 | 0,873 | 0,877 | 0,772 |
| F4 (ilk 4 harf) | 570 | 0,882 | 0,879 | 0,882 | 0,806 |
| F5 (ilk 5 harf) | 618 | 0,896 | 0,892 | 0,896 | 0,817 |
| F6 (ilk 6 harf) | 649 | 0,890 | 0,886 | 0,890 | 0,814 |
| F7 (ilk 7 harf) | 666 | 0,893 | 0,889 | 0,893 | 0,806 |
| Snowball | 637 | 0,895 | 0,891 | 0,871 | 0,768 |

- **Harf katlama** (ı→i, ş→s ...) kullanıcının "kulaklik" yazdığı durumda F5 ile NDCG@10'u 0,817 yerine 0,896 yapıyor. "Inspiron" gibi İngilizce adların Türkçe küçük harf kuralıyla bozulmasını da önlüyor.
- **F5** hem en yüksek değeri veriyor hem de Türkçe için literatürde önerilen basit yöntem (Can vd., 2008). Farklar küçük. Zayıf yanı: "kablosuz" ile "kablolu" aynı gövdeye ("kablo") iniyor.

**Sorgu normu.** Kosinüste sorgu vektörünün normuna bütün terimler girmeli. Her alan kendi idf'ini kullanır ve alanda geçmeyen terimler normdan düşerse, marka alanı "samsung telefon kılıfı" için tek terimle tam puan alıyor ve aksesuar sorgularının NDCG@10'u 0,99'dan 0,58'e düşüyor.

## 11. Hız ve ölçek (E9)

| Yöntem | Ort. ms | p95 ms |
|---|---:|---:|
| Kosinüs WZS | 1,53 | 3,63 |
| Kısmi WZS | 1,60 | 3,86 |
| Boole WZS | 0,91 | 2,24 |
| BM25F | 0,75 | 1,82 |
| Düz BM25 | 0,49 | 1,18 |
| Düz TF-IDF | 0,41 | 0,95 |

![E9](figures/e9_olcekleme.png)

Süreler katalogla kabaca doğrusal artıyor: 43.872 üründe indeksleme 5,9 sn, ortalama sorgu 52 ms. Süreler saf Python ve tek çekirdek içindir, bilgisayara göre değişir.

## 12. Ürün puanının etkisi (E10)

net skor = (1 − λ)·WZS + λ·kalite. Kalite, yorum sayısına göre düzeltilmiş puandır; tek yorumla 5,0 alan ürün öne geçemez.

| λ | NDCG@10 | P@10 | İlk 10'un ortalama kalitesi (5 üzerinden) |
|---:|---:|---:|---:|
| 0,00 | 0,896 | 0,875 | 4,20 |
| 0,05 | 0,895 | 0,875 | 4,24 |
| 0,10 | 0,895 | 0,875 | 4,27 |
| 0,20 | 0,891 | 0,874 | 4,33 |
| 0,30 | 0,882 | 0,859 | 4,39 |
| 0,50 | 0,825 | 0,775 | 4,53 |

λ = 0,2'ye kadar alaka kaybı küçük (−0,005), listedeki ürünlerin puanı yükseliyor. λ = 0,5'te alaka belirgin bozuluyor.

## 13. Sınırlılıklar

- Katalog ve sorgular sentetik. Sorguları da kataloğu da biz yazdık; mutlak değerler gerçek bir sitedeki başarımı göstermez.
- CTR bir tahmindir. Karşılaştırmalar anlamlı, "%25 CTR" gibi mutlak değerler değildir.
- ESCI'de yorum alanı olmadığı için yorum ağırlığı gerçek veriyle sınanamadı. Veri İngilizcedir.
- ESCI'de yalnızca etiketli ürünler yeniden sıralandı; bütün katalogda arama ölçülmedi.
