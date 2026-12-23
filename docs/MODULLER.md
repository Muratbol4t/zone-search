# Ekip Modül Dağılımı (öneri)

Hoca "her ekip üyesinin yaklaşık eşit katkısı" ve "ekip üyelerinin sorumlu olduğu modüller" istiyor.
Kod üç parçaya, satır sayısı ve zorluk olarak yaklaşık eşit bölünmüştür. **Her üye kendi modülünü okuyup anlamalı,
sunumda/soru-cevapta anlatabilmeli ve modülü üzerinde kendi commit'lerini atmalıdır.**

| Üye | Modüller | Anlatabilmesi gereken kavramlar |
|---|---|---|
| **Melik Şahin** | `data/generate_catalog.py`, `zone_search/catalog.py`, `zone_search/preprocessing.py`, `zone_search/zone_index.py` | Zone vs parametrik alan; zone'u postings içine kodlama (IIR şekil 6.3); Türkçe case-folding (I/ı); F5 vs Snowball; zone'a özgü df/idf; sentetik veride alakalılık etiketlerinin metinden bağımsız üretilmesi |
| **Çağan Bartu Dağlıoğlu** | `zone_search/parametric.py`, `zone_search/evaluation.py`, `zone_search/click_model.py`, `zone_search/experiments.py`, `tests/` | Aralık sorgusu (bisect, O(log N)); küçük kümeden kesişim; P@k, MAP, MRR, NDCG; PBM ve Cascade tıklama modelleri, ERR; ızgara arama + çapraz doğrulama; Wilcoxon testi |
| **Murat Bolat (Lider)** | `zone_search/scoring.py`, `zone_search/engine.py`, `zone_search/highlight.py`, `zone_search/cli.py`, `app.py`, `docs/` | Weighted Zone Score formülü; Boole/Kısmi/Kosinüs sᵢ farkı; lnc.ltc; sorgu işleme hattı; λ ile statik kalite; arayüz; raporlar |

## Sunumda her üyenin göstereceği demo
- **Melik:** `python -m zone_search.cli stats` → zone başına sözlük; `Preprocessor()("ISPARTA'dan Telefonlar")` çıktısı.
- **Çağan:** `python -m zone_search.cli evaluate -v` → sorgu bazlı NDCG; E2 ısı haritası ve E7 CTR grafiği.
- **Murat:** `streamlit run app.py` → "iphone 15" sorgusunu "Ağırlık Karşılaştırma" sekmesinde Hoca vs Sadece Başlık
  ile göstermek; "samsung telefon kılıfı" sorgusuna kategori filtresi uygulayıp farkı göstermek.
