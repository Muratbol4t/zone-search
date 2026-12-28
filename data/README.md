# Veri dosyaları

| Dosya | İçerik | Kaynak |
|---|---|---|
| `products.csv`, `products.json` | 1.828 ürünlük Türkçe katalog (iki dosya aynı içeriktedir) | `generate_catalog.py`, tohum 42 |
| `queries.json` | 114 test sorgusu ve alaka dereceleri (0, 1, 2) | `generate_catalog.py` |
| `vocabulary.py` | Üreticinin markaları, özellikleri, yorum kalıpları ve sorguları | elle yazıldı |
| `esci_sample.json.xz` | 700 gerçek Amazon sorgusu, 13.956 ürün, insan etiketleri | Amazon ESCI örneklemi |

**Sentetik katalog.** Marka ve model adları yalnızca gerçekçilik içindir. Fiyat, puan, yorum ve özellikler uydurmadır,
gerçek ürünler hakkında bilgi vermez.

**ESCI örneklemi.** Reddy vd. (2022), *Shopping Queries Dataset*, https://github.com/amazon-science/esci-data,
Apache License 2.0. Yapılan değişiklikler: ABD pazarının küçük sürümünden 200 eğitim ve 500 test sorgusu rastgele
seçildi (tohum 42), madde imleri ile açıklama tek alanda birleştirildi, dosya sıkıştırıldı.
Yeniden üretmek için: `python -m experiments.esci --prepare` (yaklaşık 1,2 GB indirir).
