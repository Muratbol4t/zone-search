"""
Sentetik Türkçe e-ticaret ürün kataloğu ve test sorgusu üreticisi.

Neden sentetik?
  - Gerçek bir ürün kataloğunda "bu ürün bu sorgu için alakalı mı?" bilgisi (qrels) yoktur.
  - Ürünleri yapılandırılmış gizli niteliklerden (kategori, marka, model, özellik etiketleri)
    ürettiğimiz için her sorgunun doğru cevabını METİNDEN BAĞIMSIZ olarak biliyoruz.
    Böylece farklı zone ağırlıklarını adil biçimde karşılaştırabiliyoruz.

Bilinçli olarak eklenen gerçek hayat gürültüleri:
  1. Aksesuarlar başlıklarında başka markaların adını taşır
     ("Samsung Galaxy A55 Uyumlu Silikon Kılıf", marka = Spigen).
  2. Açıklamalarda uyumluluk ifadeleri başka markaları anar
     ("iPhone ve Samsung telefonlarla uyumludur").
  3. Müşteri yorumları rakip markalarla kıyaslama içerir
     ("Daha önce Apple kullanıyordum, bu daha iyi").
  4. Bazı açıklamalar anahtar kelime doldurma (keyword stuffing) içerir.

Kullanım:  python data/generate_catalog.py   (seed sabit -> her çalıştırmada aynı çıktı)
"""
import csv
import json
import os
import random

SEED = 42
HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# Kategori tanımları: markalar, model adları, fiyat aralığı, özellik etiketleri
# ---------------------------------------------------------------------------
CATEGORIES = {
    "Akıllı Telefon": {
        "review_word": "telefon",
        "type_words": ["Akıllı Telefon", "Cep Telefonu"],
        "brands": {
            "Samsung": ["Galaxy A15", "Galaxy A35", "Galaxy A55", "Galaxy S24", "Galaxy S24 Ultra", "Galaxy Z Flip6"],
            "Apple": ["iPhone 13", "iPhone 14", "iPhone 15", "iPhone 15 Pro", "iPhone 16 Pro Max"],
            "Xiaomi": ["Redmi Note 13", "Redmi 13C", "Xiaomi 14", "Poco X6 Pro"],
            "Huawei": ["Nova 12", "P60 Pro", "Mate 60"],
            "Oppo": ["Reno 11", "A79", "Find X7"],
        },
        "price": (6000, 85000),
        "specs": ["64 GB", "128 GB", "256 GB", "512 GB"],
        "colors": ["Siyah", "Beyaz", "Mavi", "Lacivert", "Yeşil", "Mor"],
        "features": {
            "uzun pil": "5000 mAh uzun pil ömrü sayesinde gün boyu kullanım sunar",
            "hızlı şarj": "hızlı şarj desteği ile kısa sürede dolar",
            "iyi kamera": "yüksek çözünürlüklü kamerası ile net fotoğraflar çeker",
            "5g": "5G bağlantı desteği ile yüksek internet hızı sağlar",
            "suya dayanıklı": "IP68 suya ve toza dayanıklı gövdeye sahiptir",
        },
    },
    "Dizüstü Bilgisayar": {
        "review_word": "laptop",
        "type_words": ["Dizüstü Bilgisayar", "Laptop", "Notebook"],
        "brands": {
            "Lenovo": ["IdeaPad Slim 3", "ThinkPad E14", "Legion 5", "Yoga 7"],
            "Asus": ["Vivobook 15", "Zenbook 14", "TUF Gaming F15", "ROG Strix G16"],
            "HP": ["Pavilion 15", "Victus 16", "EliteBook 840", "Omen 16"],
            "Apple": ["MacBook Air M2", "MacBook Air M3", "MacBook Pro M3"],
            "Monster": ["Abra A5", "Tulpar T7", "Semruk S4"],
            "Dell": ["Inspiron 15", "Vostro 3520", "XPS 13"],
        },
        "price": (14000, 120000),
        "specs": ["8 GB RAM 256 GB SSD", "16 GB RAM 512 GB SSD", "32 GB RAM 1 TB SSD"],
        "colors": ["Gri", "Gümüş", "Siyah"],
        "features": {
            "oyun": "güçlü ekran kartı ile oyun performansı yüksektir, oyuncu bilgisayarı olarak tasarlanmıştır",
            "hafif": "hafif ve ince kasası ile kolay taşınır",
            "uzun pil": "uzun pil ömrü ile prizden uzakta saatlerce çalışır",
            "iş": "ofis ve iş kullanımı için idealdir",
            "yazılım": "yazılım geliştirme ve programlama için yeterli işlemci gücü sunar",
        },
    },
    "Kulaklık": {
        "review_word": "kulaklık",
        "type_words": ["Kulaklık", "Bluetooth Kulaklık", "Kulak İçi Kulaklık", "Kulak Üstü Kulaklık"],
        "brands": {
            "Apple": ["AirPods 2", "AirPods 3", "AirPods Pro 2", "AirPods Max"],
            "Sony": ["WH-1000XM5", "WF-1000XM5", "WH-CH720N"],
            "JBL": ["Tune 520BT", "Tune 770NC", "Live Pro 2", "Wave Beam"],
            "Samsung": ["Galaxy Buds2 Pro", "Galaxy Buds FE", "Galaxy Buds3"],
            "Xiaomi": ["Redmi Buds 5", "Buds 4 Pro"],
            "Anker": ["Soundcore Life Q30", "Soundcore Liberty 4"],
        },
        "price": (600, 22000),
        "specs": ["Kablosuz", "Mikrofonlu", "ANC"],
        "colors": ["Siyah", "Beyaz", "Mavi"],
        "features": {
            "kablosuz": "tamamen kablosuz bluetooth bağlantı sunar",
            "gürültü engelleme": "aktif gürültü engelleme ile dış sesleri keser",
            "spor": "ter ve suya dayanıklı yapısıyla spor için uygundur",
            "uzun pil": "tek şarjla uzun süre müzik dinleme imkânı verir",
            "mikrofon": "net mikrofonu ile görüşmelerde sesiniz açık duyulur",
        },
        "compat": True,
    },
    "Akıllı Saat": {
        "review_word": "saat",
        "type_words": ["Akıllı Saat", "Akıllı Bileklik"],
        "brands": {
            "Apple": ["Watch SE", "Watch Series 9", "Watch Ultra 2"],
            "Samsung": ["Galaxy Watch6", "Galaxy Watch7", "Galaxy Fit3"],
            "Huawei": ["Watch GT 4", "Band 9", "Watch Fit 3"],
            "Xiaomi": ["Smart Band 8", "Watch 2 Pro", "Redmi Watch 4"],
            "Garmin": ["Forerunner 265", "Venu 3", "Fenix 7"],
        },
        "price": (900, 35000),
        "specs": ["40 mm", "44 mm", "46 mm"],
        "colors": ["Siyah", "Gümüş", "Pembe", "Yeşil"],
        "features": {
            "su geçirmez": "su geçirmez kasası sayesinde yüzerken kullanılabilir",
            "nabız": "nabız ve uyku takibi yapar",
            "gps": "dahili GPS ile koşu rotanızı kaydeder",
            "uzun pil": "tek şarjla günlerce kullanılabilen pil ömrü vardır",
            "spor": "yüzlerce spor modu ile antrenmanları takip eder",
        },
        "compat": True,
    },
    "Spor Ayakkabı": {
        "review_word": "ayakkabı",
        "type_words": ["Spor Ayakkabı", "Koşu Ayakkabısı", "Sneaker"],
        "brands": {
            "Nike": ["Air Max 270", "Air Force 1", "Pegasus 40", "Revolution 7"],
            "Adidas": ["Ultraboost 22", "Superstar", "Runfalcon 3", "Stan Smith"],
            "Puma": ["Smash v2", "Velocity Nitro 3", "Rebound Joy"],
            "New Balance": ["574", "Fresh Foam 880", "327"],
            "Skechers": ["Go Walk 7", "Uno", "Arch Fit"],
        },
        "price": (900, 9000),
        "specs": ["40 Numara", "42 Numara", "44 Numara"],
        "colors": ["Siyah", "Beyaz", "Gri", "Lacivert", "Kırmızı"],
        "features": {
            "koşu": "koşu için tasarlanmış amortisörlü tabanı vardır",
            "rahat": "hafif ve rahat yapısıyla gün boyu konfor sağlar",
            "yürüyüş": "yürüyüş için ideal kaymaz tabana sahiptir",
            "deri": "gerçek deri üst yüzeyi ile şık görünür",
        },
    },
    "Kahve Makinesi": {
        "review_word": "kahve makinesi",
        "type_words": ["Kahve Makinesi", "Espresso Makinesi", "Filtre Kahve Makinesi"],
        "brands": {
            "Philips": ["EP2220", "HD7462", "LatteGo 3200"],
            "De'Longhi": ["Magnifica S", "Dedica EC685", "Dinamica Plus"],
            "Arzum": ["Okka Minio", "Brewtime", "Okka Rich"],
            "Fakir": ["Kaave", "Coffee Gusto"],
            "Tefal": ["Express Compact", "Perfectmix"],
        },
        "price": (1200, 45000),
        "specs": ["1.2 L", "1.5 L", "1.8 L"],
        "colors": ["Siyah", "Gümüş", "Kırmızı"],
        "features": {
            "türk kahvesi": "Türk kahvesi pişirme özelliği vardır",
            "espresso": "15 bar basınç ile espresso hazırlar",
            "süt köpürtücü": "süt köpürtücü ile latte ve cappuccino yapar",
            "kolay temizlik": "çıkarılabilir parçaları sayesinde kolay temizlenir",
        },
    },
    "Televizyon": {
        "review_word": "televizyon",
        "type_words": ["Televizyon", "Smart TV", "LED TV"],
        "brands": {
            "Samsung": ["Crystal UHD CU7000", "QLED Q60D", "Neo QLED QN90D"],
            "LG": ["UR78 4K", "OLED C3", "QNED 80"],
            "Sony": ["Bravia X75", "Bravia X90L", "Bravia A80L"],
            "Philips": ["PUS7608", "Ambilight PUS8508"],
            "Vestel": ["V50 4K", "V43 Full HD", "V65 QLED"],
        },
        "price": (9000, 150000),
        "specs": ["43 inç", "50 inç", "55 inç", "65 inç"],
        "colors": ["Siyah"],
        "features": {
            "4k": "4K Ultra HD çözünürlük ile net görüntü sunar",
            "oled": "OLED panel ile derin siyahlar elde edilir",
            "akıllı": "akıllı TV uygulamaları ile Netflix ve YouTube izlenir",
            "oyun": "120 Hz yenileme hızı ile oyun konsolları için uygundur",
        },
    },
    "Elektrikli Süpürge": {
        "review_word": "süpürge",
        "type_words": ["Elektrikli Süpürge", "Dikey Süpürge", "Robot Süpürge"],
        "brands": {
            "Dyson": ["V8", "V12 Detect Slim", "V15 Detect"],
            "Philips": ["PowerPro FC9332", "SpeedPro Max"],
            "Xiaomi": ["Robot Vacuum S10", "Mi Vacuum G10"],
            "Arçelik": ["S 6810", "Imperium Prime"],
            "Fakir": ["Veyron Turbo", "Starky"],
        },
        "price": (1800, 40000),
        "specs": ["Kablosuz", "Torbasız", "Islak Kuru"],
        "colors": ["Gri", "Mor", "Siyah"],
        "features": {
            "kablosuz": "kablosuz yapısı ile her yere kolayca ulaşır",
            "güçlü emiş": "güçlü emiş gücü ile halıları derinlemesine temizler",
            "sessiz": "sessiz motoru ile gürültü yapmadan çalışır",
            "evcil hayvan": "evcil hayvan tüylerini kolayca toplar",
        },
    },
}

# Aksesuarlar: başlıkta BAŞKA bir markanın modeli geçer (bilinçli gürültü)
ACCESSORY = {
    "Telefon Kılıfı": {
        "brands": ["Spigen", "Ttec", "Baseus", "Ugreen"],
        "target_category": "Akıllı Telefon",
        "templates": ["{tb} {tm} Uyumlu Silikon Kılıf", "{tb} {tm} Uyumlu Darbe Emici Kılıf"],
        "price": (150, 900),
    },
    "Şarj Aleti": {
        "brands": ["Anker", "Baseus", "Ttec", "Ugreen"],
        "target_category": "Akıllı Telefon",
        "templates": ["{tb} {tm} Uyumlu Hızlı Şarj Aleti 25W", "{tb} Telefonlar İçin Hızlı Şarj Adaptörü"],
        "price": (200, 1500),
    },
    "Laptop Çantası": {
        "brands": ["Targus", "Classone", "Samsonite"],
        "target_category": "Dizüstü Bilgisayar",
        "templates": ["{tb} {tm} Uyumlu 15.6 inç Laptop Çantası", "{tb} Uyumlu Notebook Sırt Çantası"],
        "price": (300, 3000),
    },
    "Saat Kordonu": {
        "brands": ["Ttec", "Spigen", "Baseus"],
        "target_category": "Akıllı Saat",
        "templates": ["{tb} {tm} Uyumlu Silikon Kordon", "{tb} {tm} Uyumlu Metal Kordon"],
        "price": (100, 800),
    },
}

REVIEW_POS = [
    "Ürün çok kaliteli, tavsiye ederim.",
    "Kargo hızlıydı, paketleme özenliydi.",
    "Fiyatına göre gayet başarılı.",
    "Beklentimin üzerinde çıktı, çok memnunum.",
    "Kullanımı çok kolay, herkese öneririm.",
]
REVIEW_NEG = [
    "Ürün beklediğim gibi çıkmadı.",
    "Kargo geç geldi ama ürün sağlam.",
    "Fiyatı biraz yüksek.",
    "İade ettim, memnun kalmadım.",
]
# Yorumlarda rakip marka gürültüsü
REVIEW_COMPARE = [
    "Daha önce {other} kullanıyordum, bu ondan daha iyi.",
    "{other} ile karşılaştırınca fiyat performans olarak daha mantıklı.",
    "Eşim {other} kullanıyor, onunkinden daha çok beğendim.",
    "{other} almayı düşünüyordum ama bunu aldım, pişman değilim.",
]


def _choice_n(rng, seq, k):
    seq = list(seq)
    rng.shuffle(seq)
    return seq[:k]


def generate(n_per_model=6, seed=SEED):
    rng = random.Random(seed)
    products = []
    all_brands = sorted({b for c in CATEGORIES.values() for b in c["brands"]})
    pid = 1

    for cat_name, cat in CATEGORIES.items():
        for brand, models in cat["brands"].items():
            for model in models:
                for _ in range(n_per_model):
                    spec = rng.choice(cat["specs"])
                    color = rng.choice(cat["colors"])
                    type_word = rng.choice(cat["type_words"])
                    feats = _choice_n(rng, cat["features"].keys(), rng.randint(1, 3))
                    # Pazaryerlerinde marka çoğu zaman ayrı alanda gösterilir; başlıkların ~%35'inde marka yoktur
                    if rng.random() < 0.35:
                        title = f"{model} {spec} {type_word} {color}"
                    else:
                        title = f"{brand} {model} {spec} {type_word} {color}"

                    r_desc = rng.random()
                    if r_desc < 0.35:
                        first = f"{brand} {model} {cat['features'][feats[0]]}."
                    elif r_desc < 0.70:
                        first = f"Bu {type_word.lower()} {cat['features'][feats[0]]}."
                    else:
                        first = f"{model} modeli {cat['features'][feats[0]]}."
                    sentences = [first]
                    for f in feats[1:]:
                        sentences.append(f"Ayrıca {cat['features'][f]}.")
                    if cat.get("compat") and rng.random() < 0.6:
                        o1, o2 = _choice_n(rng, [b for b in ["Apple iPhone", "Samsung", "Xiaomi", "Huawei"] if not b.startswith(brand)], 2)
                        sentences.append(f"{o1} ve {o2} telefonlarla uyumludur.")
                    if rng.random() < 0.08:   # keyword stuffing
                        sentences.append(" ".join([type_word.lower()] * 5) + " en ucuz en iyi.")
                    description = " ".join(sentences)

                    reviews = []
                    for _ in range(rng.randint(2, 4)):
                        r = rng.random()
                        if r < 0.40:
                            # rakip marka kıyaslaması; çoğunlukla aynı kategorideki başka bir marka
                            same_cat = [b for b in cat["brands"] if b != brand]
                            other = rng.choice(same_cat if rng.random() < 0.7 else [b for b in all_brands if b != brand])
                            reviews.append(rng.choice(REVIEW_COMPARE).format(other=f"{other} {cat['review_word']}"))
                        elif r < 0.80:
                            reviews.append(rng.choice(REVIEW_POS))
                        else:
                            reviews.append(rng.choice(REVIEW_NEG))

                    lo, hi = cat["price"]
                    tier = cat["brands"][brand].index(model) / max(1, len(cat["brands"][brand]) - 1)
                    base = lo + (hi - lo) * (0.03 + 0.8 * tier) * rng.uniform(0.6, 1.25)
                    price = round(min(max(base, lo), hi), -1)
                    rating = round(min(5.0, max(2.5, rng.gauss(4.2, 0.45))), 1)

                    products.append({
                        "product_id": pid,
                        "title": title,
                        "brand": brand,
                        "description": description,
                        "reviews": " | ".join(reviews),
                        "category": cat_name,
                        "price": price,
                        "rating": rating,
                        "review_count": rng.randint(3, 4000),
                        # gizli (ground truth) alanlar -> sadece değerlendirmede kullanılır
                        "_model": model,
                        "_features": ";".join(feats),
                        "_target_brand": "",
                    })
                    pid += 1

    for acc_name, acc in ACCESSORY.items():
        tcat = CATEGORIES[acc["target_category"]]
        for tb, tmodels in tcat["brands"].items():
            for tm in tmodels:
                for _ in range(3):
                    brand = rng.choice(acc["brands"])
                    title = rng.choice(acc["templates"]).format(tb=tb, tm=tm)
                    description = (f"{brand} markalı {acc_name.lower()}, {tb} {tm} modeli ile tam uyumludur. "
                                   f"Dayanıklı malzemeden üretilmiştir.")
                    reviews = [rng.choice(REVIEW_POS), rng.choice(REVIEW_POS + REVIEW_NEG)]
                    lo, hi = acc["price"]
                    products.append({
                        "product_id": pid,
                        "title": title,
                        "brand": brand,
                        "description": description,
                        "reviews": " | ".join(reviews),
                        "category": acc_name,
                        "price": round(rng.uniform(lo, hi), -1),
                        "rating": round(min(5.0, max(2.5, rng.gauss(4.1, 0.5))), 1),
                        "review_count": rng.randint(3, 2500),
                        "_model": tm,
                        "_features": "",
                        "_target_brand": tb,
                    })
                    pid += 1
    return products


# ---------------------------------------------------------------------------
# Test sorguları ve alakalılık etiketleri (qrels)
#   grade 2 = tam istenen ürün, 1 = kısmen alakalı, 0 = alakasız
# ---------------------------------------------------------------------------
QUERY_SPECS = [
    # (sorgu, tip, parametreler)
    ("samsung telefon", "brand_cat", {"brand": "Samsung", "cat": "Akıllı Telefon"}),
    ("apple telefon", "brand_cat", {"brand": "Apple", "cat": "Akıllı Telefon"}),
    ("xiaomi telefon", "brand_cat", {"brand": "Xiaomi", "cat": "Akıllı Telefon"}),
    ("huawei telefon", "brand_cat", {"brand": "Huawei", "cat": "Akıllı Telefon"}),
    ("lenovo laptop", "brand_cat", {"brand": "Lenovo", "cat": "Dizüstü Bilgisayar"}),
    ("asus dizüstü bilgisayar", "brand_cat", {"brand": "Asus", "cat": "Dizüstü Bilgisayar"}),
    ("apple bilgisayar", "brand_cat", {"brand": "Apple", "cat": "Dizüstü Bilgisayar"}),
    ("monster notebook", "brand_cat", {"brand": "Monster", "cat": "Dizüstü Bilgisayar"}),
    ("sony kulaklık", "brand_cat", {"brand": "Sony", "cat": "Kulaklık"}),
    ("jbl kulaklık", "brand_cat", {"brand": "JBL", "cat": "Kulaklık"}),
    ("samsung kulaklık", "brand_cat", {"brand": "Samsung", "cat": "Kulaklık"}),
    ("apple saat", "brand_cat", {"brand": "Apple", "cat": "Akıllı Saat"}),
    ("garmin akıllı saat", "brand_cat", {"brand": "Garmin", "cat": "Akıllı Saat"}),
    ("huawei saat", "brand_cat", {"brand": "Huawei", "cat": "Akıllı Saat"}),
    ("nike ayakkabı", "brand_cat", {"brand": "Nike", "cat": "Spor Ayakkabı"}),
    ("adidas spor ayakkabı", "brand_cat", {"brand": "Adidas", "cat": "Spor Ayakkabı"}),
    ("philips kahve makinesi", "brand_cat", {"brand": "Philips", "cat": "Kahve Makinesi"}),
    ("arzum kahve makinesi", "brand_cat", {"brand": "Arzum", "cat": "Kahve Makinesi"}),
    ("lg televizyon", "brand_cat", {"brand": "LG", "cat": "Televizyon"}),
    ("samsung televizyon", "brand_cat", {"brand": "Samsung", "cat": "Televizyon"}),
    ("dyson süpürge", "brand_cat", {"brand": "Dyson", "cat": "Elektrikli Süpürge"}),
    ("xiaomi süpürge", "brand_cat", {"brand": "Xiaomi", "cat": "Elektrikli Süpürge"}),
    # sadece marka
    ("samsung", "brand", {"brand": "Samsung"}),
    ("apple", "brand", {"brand": "Apple"}),
    ("sony", "brand", {"brand": "Sony"}),
    ("xiaomi", "brand", {"brand": "Xiaomi"}),
    # marka + model
    ("galaxy a55", "model", {"brand": "Samsung", "model": "Galaxy A55"}),
    ("iphone 15", "model", {"brand": "Apple", "model": "iPhone 15"}),
    ("airpods pro", "model", {"brand": "Apple", "model": "AirPods Pro 2"}),
    ("macbook air", "model", {"brand": "Apple", "model": "MacBook Air"}),
    ("redmi note 13", "model", {"brand": "Xiaomi", "model": "Redmi Note 13"}),
    ("air max", "model", {"brand": "Nike", "model": "Air Max 270"}),
    # kategori + özellik
    ("gürültü engelleme kulaklık", "cat_feat", {"cat": "Kulaklık", "feat": "gürültü engelleme"}),
    ("kablosuz kulaklık", "cat_feat", {"cat": "Kulaklık", "feat": "kablosuz"}),
    ("oyuncu bilgisayarı", "cat_feat", {"cat": "Dizüstü Bilgisayar", "feat": "oyun"}),
    ("hafif laptop", "cat_feat", {"cat": "Dizüstü Bilgisayar", "feat": "hafif"}),
    ("su geçirmez akıllı saat", "cat_feat", {"cat": "Akıllı Saat", "feat": "su geçirmez"}),
    ("uzun pil ömrü telefon", "cat_feat", {"cat": "Akıllı Telefon", "feat": "uzun pil"}),
    ("koşu ayakkabısı", "cat_feat", {"cat": "Spor Ayakkabı", "feat": "koşu"}),
    ("türk kahvesi makinesi", "cat_feat", {"cat": "Kahve Makinesi", "feat": "türk kahvesi"}),
    ("oled televizyon", "cat_feat", {"cat": "Televizyon", "feat": "oled"}),
    ("kablosuz süpürge", "cat_feat", {"cat": "Elektrikli Süpürge", "feat": "kablosuz"}),
    # aksesuar niyeti (burada aksesuar alakalıdır)
    ("samsung telefon kılıfı", "accessory", {"cat": "Telefon Kılıfı", "target": "Samsung"}),
    ("iphone kılıf", "accessory", {"cat": "Telefon Kılıfı", "target": "Apple"}),
    ("hızlı şarj aleti", "accessory", {"cat": "Şarj Aleti", "target": None}),
    ("apple watch kordon", "accessory", {"cat": "Saat Kordonu", "target": "Apple"}),
]


def grade(p, qtype, params):
    cat, brand = p["category"], p["brand"]
    feats = set(filter(None, p["_features"].split(";")))
    if qtype == "brand_cat":
        if cat == params["cat"] and brand == params["brand"]:
            return 2
        if cat == params["cat"]:
            return 1
        return 0
    if qtype == "brand":
        return 2 if brand == params["brand"] else 0
    if qtype == "model":
        if brand == params["brand"] and p["_model"].startswith(params["model"]) and not p["_target_brand"]:
            return 2
        if brand == params["brand"] and not p["_target_brand"]:
            return 1
        return 0
    if qtype == "cat_feat":
        if cat == params["cat"] and params["feat"] in feats:
            return 2
        if cat == params["cat"]:
            return 1
        return 0
    if qtype == "accessory":
        if cat == params["cat"] and (params["target"] is None or p["_target_brand"] == params["target"]):
            return 2
        if cat == params["cat"]:
            return 1
        return 0
    raise ValueError(qtype)


def build_queries(products):
    out = []
    for i, (q, qtype, params) in enumerate(QUERY_SPECS, 1):
        rels = {}
        for p in products:
            g = grade(p, qtype, params)
            if g > 0:
                rels[str(p["product_id"])] = g
        out.append({"qid": f"Q{i:02d}", "query": q, "type": qtype, "qrels": rels})
    return out


def main():
    products = generate()
    public_cols = ["product_id", "title", "brand", "description", "reviews",
                   "category", "price", "rating", "review_count"]
    with open(os.path.join(HERE, "products.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=public_cols)
        w.writeheader()
        for p in products:
            w.writerow({k: p[k] for k in public_cols})
    with open(os.path.join(HERE, "products.json"), "w", encoding="utf-8") as f:
        json.dump([{k: p[k] for k in public_cols} for p in products], f, ensure_ascii=False, indent=1)
    queries = build_queries(products)
    with open(os.path.join(HERE, "queries.json"), "w", encoding="utf-8") as f:
        json.dump(queries, f, ensure_ascii=False, indent=1)
    cats = {}
    for p in products:
        cats[p["category"]] = cats.get(p["category"], 0) + 1
    print(f"{len(products)} ürün, {len(queries)} sorgu üretildi.")
    for c, n in sorted(cats.items()):
        print(f"  {c:20s} {n}")


if __name__ == "__main__":
    main()
