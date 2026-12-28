"""
Katalog üreticisinin sözlüğü: kategoriler, markalar, özellikler, yorum kalıpları ve test sorguları.

Marka ve model adları yalnızca gerçekçilik içindir. Fiyat, puan, yorum ve özellikler UYDURMADIR;
gerçek ürünler hakkında bilgi vermez.

Her özelliğin üç metni vardır: açıklama cümlesi (text), özelliği öven yorum (review) ve özelliğin
yokluğundan yakınan yorum (complaint). Sonuncusu bilerek yanıltıcıdır: ürün özelliğe sahip değildir.
"""


def _feature(text: str, review: str, complaint: str) -> dict:
    return {"text": text, "review": review, "complaint": complaint}


CATEGORIES = {
    "Akıllı Telefon": {
        "noun": "telefon",
        "kinds": ["Akıllı Telefon", "Cep Telefonu"],
        "brands": {
            "Samsung": ["Galaxy A15", "Galaxy A35", "Galaxy A55", "Galaxy S24", "Galaxy S24 Ultra"],
            "Apple": ["iPhone 13", "iPhone 14", "iPhone 15", "iPhone 15 Pro", "iPhone 16 Pro"],
            "Xiaomi": ["Redmi 13C", "Redmi Note 13", "Poco X6 Pro", "Xiaomi 14"],
            "Huawei": ["Nova 12", "Mate 60", "P60 Pro"],
            "Oppo": ["A79", "Reno 11", "Find X7"],
        },
        "price": (6000, 85000),
        "sizes": ["128 GB", "256 GB", "512 GB"],
        "colors": ["Siyah", "Beyaz", "Mavi", "Lacivert", "Yeşil"],
        "details": ["6.1 inç ekran", "6.7 inç AMOLED ekran", "8 GB RAM", "12 GB RAM"],
        "model_features": {"Galaxy S24 Ultra": ["kamera"], "iPhone 16 Pro": ["kamera"]},
        "exclusive": [],
        "features": {
            "uzun pil": _feature("5000 mAh batarya ile uzun pil ömrü sunar",
                                 "Pili çok uzun gidiyor, iki günde bir şarj ediyorum.",
                                 "Pil ömrü kısa, akşama kalmadan bitiyor."),
            "hızlı şarj": _feature("hızlı şarj desteği ile kısa sürede dolar",
                                   "Hızlı şarj özelliği harika, yarım saatte doluyor.",
                                   "Keşke hızlı şarj desteği olsaydı."),
            "kamera": _feature("gelişmiş kamerası ile gece bile net fotoğraf çeker",
                               "Kamerası muhteşem, gece fotoğrafları çok net.",
                               "Kamera kalitesini beğenmedim."),
            "suya dayanıklı": _feature("IP68 sertifikalı, suya dayanıklı gövdeye sahiptir",
                                       "Suya düşürdüm, hiçbir şey olmadı.",
                                       "Suya dayanıklı olmaması büyük eksik."),
        },
    },
    "Dizüstü Bilgisayar": {
        "noun": "laptop",
        "kinds": ["Dizüstü Bilgisayar", "Laptop", "Notebook"],
        "brands": {
            "Lenovo": ["IdeaPad Slim 3", "ThinkPad E14", "Yoga 7", "Legion 5"],
            "Asus": ["Vivobook 15", "Zenbook 14", "TUF F15", "ROG Strix G16"],
            "HP": ["Pavilion 15", "EliteBook 840", "Victus 16", "Omen 16"],
            "Apple": ["MacBook Air M2", "MacBook Air M3", "MacBook Pro M3"],
            "Monster": ["Abra A5", "Semruk S4", "Tulpar T7"],
            "Dell": ["Inspiron 15", "Vostro 3520", "XPS 13"],
        },
        "price": (14000, 120000),
        "sizes": ["8 GB RAM 256 GB SSD", "16 GB RAM 512 GB SSD", "32 GB RAM 1 TB SSD"],
        "colors": ["Gri", "Gümüş", "Siyah"],
        "details": ["Intel işlemci", "AMD işlemci", "15.6 inç ekran", "14 inç ekran"],
        "model_features": {m: ["oyun"] for m in
                           ("Legion 5", "TUF F15", "ROG Strix G16", "Victus 16", "Omen 16", "Abra A5", "Tulpar T7")},
        "exclusive": ["oyun"],
        "features": {
            "oyun": _feature("güçlü ekran kartı ile oyuncu bilgisayarı olarak tasarlanmıştır",
                             "Bütün oyunları en yüksek ayarda açıyor.",
                             "Oyun için alınmaz, ekran kartı zayıf."),
            "hafif": _feature("hafif ve ince kasası ile kolay taşınır",
                              "Çok hafif, çantada hissetmiyorum.",
                              "Beklediğim kadar hafif değil, taşıması zor."),
            "uzun pil": _feature("uzun pil ömrü ile prizden uzakta saatlerce çalışır",
                                 "Pil ömrü uzun, bütün gün derste kullanıyorum.",
                                 "Pili çabuk bitiyor."),
            "parmak izi": _feature("parmak izi okuyucusu ile güvenli giriş sağlar",
                                   "Parmak izi okuyucu çok hızlı.",
                                   "Parmak izi okuyucu yok, eksiklik."),
        },
    },
    "Kulaklık": {
        "noun": "kulaklık",
        "kinds": ["Kulaklık", "Bluetooth Kulaklık", "Kulak İçi Kulaklık", "Kulak Üstü Kulaklık"],
        "brands": {
            "Apple": ["AirPods 3", "AirPods Pro 2", "AirPods Max"],
            "Sony": ["WH-CH720N", "WF-1000XM5", "WH-1000XM5"],
            "JBL": ["Tune 520BT", "Wave Beam", "Live Pro 2"],
            "Samsung": ["Galaxy Buds FE", "Galaxy Buds3", "Galaxy Buds2 Pro"],
            "Xiaomi": ["Redmi Buds 5", "Buds 4 Pro"],
            "Anker": ["Soundcore Life Q30", "Soundcore Liberty 4"],
        },
        "price": (600, 22000),
        "sizes": ["Kablosuz", "Kablosuz Şarj Kutulu"],
        "colors": ["Siyah", "Beyaz", "Mavi"],
        "details": ["Bluetooth 5.3", "40 mm sürücü", "USB-C bağlantı"],
        "compatible_with": ["Apple", "Samsung", "Xiaomi", "Huawei"],
        "model_features": {m: ["gürültü engelleme"] for m in
                           ("AirPods Pro 2", "AirPods Max", "WH-1000XM5", "WF-1000XM5", "WH-CH720N")},
        "exclusive": [],
        "features": {
            "gürültü engelleme": _feature("aktif gürültü engelleme ile dış sesleri keser",
                                          "Gürültü engelleme metroda bile işe yarıyor.",
                                          "Gürültü engelleme yok, dışarıyı duyuyorsunuz."),
            "spor": _feature("ter tutmayan yapısıyla spor yaparken kullanılır",
                             "Sporda kulağımdan hiç düşmedi.",
                             "Spor yaparken sürekli düşüyor."),
            "uzun pil": _feature("tek şarjla 30 saat pil ömrü sunar",
                                 "Pil ömrü çok uzun, haftada bir şarj ediyorum.",
                                 "Pil ömrü kısa."),
            "mikrofon": _feature("net mikrofonu ile görüşmelerde sesinizi iletir",
                                 "Mikrofonu çok net, toplantılarda kullanıyorum.",
                                 "Mikrofonu kötü, sesim duyulmuyor."),
        },
    },
    "Akıllı Saat": {
        "noun": "saat",
        "kinds": ["Akıllı Saat"],
        "brands": {
            "Apple": ["Watch SE", "Watch Series 9", "Watch Ultra 2"],
            "Samsung": ["Galaxy Fit3", "Galaxy Watch6", "Galaxy Watch7"],
            "Huawei": ["Band 9", "Watch Fit 3", "Watch GT 4"],
            "Xiaomi": ["Smart Band 8", "Redmi Watch 4", "Watch 2 Pro"],
            "Garmin": ["Forerunner 265", "Venu 3", "Fenix 7"],
        },
        "price": (900, 35000),
        "sizes": ["40 mm", "44 mm", "46 mm"],
        "colors": ["Siyah", "Gümüş", "Pembe"],
        "details": ["AMOLED ekran", "alüminyum kasa", "silikon kordon"],
        "compatible_with": ["Apple", "Samsung", "Xiaomi", "Huawei"],
        "model_features": {"Forerunner 265": ["gps"], "Fenix 7": ["gps"], "Watch Ultra 2": ["gps", "su geçirmez"]},
        "exclusive": [],
        "features": {
            "su geçirmez": _feature("su geçirmez kasası sayesinde yüzerken takılabilir",
                                    "Havuzda kullanıyorum, su geçirmiyor.",
                                    "Su geçirmez değilmiş, denizde bozuldu."),
            "nabız": _feature("nabız ve uyku takibi yapar",
                              "Nabız ölçümü oldukça doğru.",
                              "Nabız ölçmüyor, bilmeden aldım."),
            "gps": _feature("dahili GPS ile koşu rotanızı kaydeder",
                            "GPS çok hassas, telefonsuz koşuyorum.",
                            "GPS yok, telefonu taşımak gerekiyor."),
            "uzun pil": _feature("tek şarjla 14 gün pil ömrü sunar",
                                 "Pili iki hafta gidiyor, çok uzun.",
                                 "Her gün şarj istiyor, pil zayıf."),
        },
    },
    "Spor Ayakkabı": {
        "noun": "ayakkabı",
        "kinds": ["Spor Ayakkabı", "Sneaker", "Günlük Ayakkabı"],
        "brands": {
            "Nike": ["Revolution 7", "Air Force 1", "Air Max 270", "Pegasus 40"],
            "Adidas": ["Runfalcon 3", "Superstar", "Stan Smith", "Ultraboost 22"],
            "Puma": ["Smash v2", "Rebound Joy", "Velocity Nitro 3"],
            "New Balance": ["327", "574", "Fresh Foam 880"],
            "Skechers": ["Uno", "Go Walk 7", "Arch Fit"],
        },
        "price": (900, 9000),
        "sizes": ["40 Numara", "42 Numara", "44 Numara"],
        "colors": ["Siyah", "Beyaz", "Gri", "Lacivert", "Kırmızı"],
        "details": ["kauçuk taban", "bağcıklı", "yıkanabilir iç taban"],
        "model_features": {m: ["koşu"] for m in
                           ("Revolution 7", "Pegasus 40", "Runfalcon 3", "Ultraboost 22", "Velocity Nitro 3",
                            "Fresh Foam 880")},
        "exclusive": ["koşu"],
        "features": {
            "koşu": _feature("koşu için tasarlanmış amortisörlü tabanı vardır",
                             "Koşuda ayağımı hiç yormuyor.",
                             "Koşu için uygun değil, tabanı sert."),
            "ortopedik": _feature("ortopedik tabanı ile gün boyu konfor sağlar",
                                  "Ortopedik tabanı sayesinde ayak ağrım kalmadı.",
                                  "Ortopedik değil, ayağımı ağrıttı."),
            "su geçirmez": _feature("su geçirmez üst yüzeyi yağmurda ayağı kuru tutar",
                                    "Yağmurda giydim, su geçirmedi.",
                                    "Su geçiriyor, yağmurda giyilmez."),
            "deri": _feature("gerçek deri üst yüzeyi ile şık görünür",
                             "Derisi çok kaliteli.",
                             "Deri sanmıştım, suni malzemeymiş."),
        },
    },
    "Kahve Makinesi": {
        "noun": "kahve makinesi",
        "kinds": ["Kahve Makinesi", "Tam Otomatik Kahve Makinesi", "Filtre Kahve Makinesi"],
        "brands": {
            "Philips": ["HD7462", "EP2220", "LatteGo 3200"],
            "De'Longhi": ["Dedica EC685", "Magnifica S", "Dinamica Plus"],
            "Arzum": ["Okka Minio", "Brewtime", "Okka Rich"],
            "Fakir": ["Kaave", "Coffee Gusto"],
            "Tefal": ["Express Compact", "Perfectmix"],
        },
        "price": (1200, 45000),
        "sizes": ["1.2 L", "1.5 L", "1.8 L"],
        "colors": ["Siyah", "Gümüş", "Kırmızı"],
        "details": ["15 bar basınç", "zaman ayarlı", "otomatik kapanma"],
        "model_features": {"Okka Minio": ["türk kahvesi"], "Okka Rich": ["türk kahvesi"], "Kaave": ["türk kahvesi"],
                           "Dedica EC685": ["espresso"], "Magnifica S": ["espresso"],
                           "Dinamica Plus": ["espresso", "süt köpürtücü"], "EP2220": ["espresso"],
                           "LatteGo 3200": ["espresso", "süt köpürtücü"]},
        "exclusive": ["türk kahvesi", "espresso"],
        "features": {
            "türk kahvesi": _feature("bol köpüklü Türk kahvesi pişirir",
                                     "Türk kahvesi cezvede yapılmış gibi köpüklü.",
                                     "Türk kahvesi yapmıyor, dikkat edin."),
            "espresso": _feature("yüksek basınçla yoğun kremalı espresso hazırlar",
                                 "Espresso kafedekinden farksız.",
                                 "Espresso yapamıyor."),
            "süt köpürtücü": _feature("süt köpürtücü ile latte ve cappuccino yapar",
                                      "Süt köpürtücü harika çalışıyor.",
                                      "Süt köpürtücü yok, ayrıca almak gerekiyor."),
            "sessiz": _feature("sessiz çalışma teknolojisine sahiptir",
                               "Çok sessiz, sabah kimseyi uyandırmıyor.",
                               "Çok gürültülü çalışıyor, hiç sessiz değil."),
        },
    },
    "Televizyon": {
        "noun": "televizyon",
        "kinds": ["Televizyon", "Smart TV", "Uydu Alıcılı Televizyon"],
        "brands": {
            "Samsung": ["Crystal CU7000", "QLED Q60D", "Neo QLED QN90D"],
            "LG": ["UR78", "QNED 80", "OLED C3"],
            "Sony": ["Bravia X75", "Bravia X90L", "Bravia A80L"],
            "Philips": ["PUS7608", "Ambilight PUS8508"],
            "Vestel": ["V43", "V50", "V65"],
        },
        "price": (9000, 150000),
        "sizes": ["43 inç", "50 inç", "55 inç", "65 inç"],
        "colors": ["Siyah"],
        "details": ["3 HDMI girişi", "dahili uydu alıcısı", "duvara asılabilir"],
        "model_features": {"OLED C3": ["oled"], "Bravia A80L": ["oled"]},
        "exclusive": ["oled"],
        "features": {
            "4k": _feature("4K Ultra HD çözünürlük ile net görüntü sunar",
                           "4K görüntü kalitesi muhteşem.",
                           "4K değilmiş, görüntü bulanık."),
            "oled": _feature("OLED panel ile derin siyahlar elde edilir",
                             "OLED panelin siyahları inanılmaz.",
                             "OLED ile kıyaslanmaz, siyahlar gri kalıyor."),
            "oyun modu": _feature("120 Hz yenileme hızı ve oyun modu ile konsollar için uygundur",
                                  "Konsolda oyun modu çok akıcı.",
                                  "Oyun modu yok, gecikme yaşıyorum."),
            "sesli kumanda": _feature("sesli kumanda ile kanal ve uygulama açılır",
                                      "Sesli kumanda Türkçeyi çok iyi anlıyor.",
                                      "Kumandada sesli arama yok."),
        },
    },
    "Elektrikli Süpürge": {
        "noun": "süpürge",
        "kinds": ["Elektrikli Süpürge", "Dikey Süpürge", "Toz Torbasız Süpürge"],
        "brands": {
            "Dyson": ["V8", "V12 Detect Slim", "V15 Detect"],
            "Philips": ["PowerPro FC9332", "SpeedPro Max"],
            "Xiaomi": ["Mi Vacuum G10", "Robot Vacuum S10"],
            "Arçelik": ["S 6810", "Imperium Prime"],
            "Fakir": ["Starky", "Veyron Turbo"],
        },
        "price": (1800, 40000),
        "sizes": ["0.5 L", "1.5 L", "2 L"],
        "colors": ["Gri", "Mor", "Siyah"],
        "details": ["HEPA filtre", "850 W motor", "6 metre erişim"],
        "model_features": {"V8": ["kablosuz"], "V12 Detect Slim": ["kablosuz"], "V15 Detect": ["kablosuz"],
                           "Mi Vacuum G10": ["kablosuz"], "SpeedPro Max": ["kablosuz"],
                           "Robot Vacuum S10": ["robot", "kablosuz"]},
        "exclusive": ["kablosuz", "robot"],
        "features": {
            "kablosuz": _feature("kablosuz yapısı ile evin her yerine ulaşır",
                                 "Kablosuz olması büyük rahatlık.",
                                 "Kablosuz sanmıştım, kablosu kısa."),
            "robot": _feature("robot süpürge olarak evi kendi kendine haritalar ve temizler",
                              "Robot süpürge hayatımı kurtardı, evi kendi temizliyor.",
                              "Robot süpürge alsaydım daha iyiydi."),
            "sessiz": _feature("sessiz motoru ile gürültü yapmadan çalışır",
                               "Çok sessiz, bebek uyanmıyor.",
                               "Sessiz değil, çok ses çıkarıyor."),
            "evcil hayvan": _feature("evcil hayvan tüylerini kolayca toplar",
                                     "Kedi tüylerini tek geçişte alıyor, evcil hayvanı olana öneririm.",
                                     "Evcil hayvan tüyünde yetersiz kalıyor."),
        },
    },
}

#: Aksesuar başlıklarında BAŞKA markanın modeli geçer; "samsung" araması bunları da eşleştirir.
ACCESSORIES = {
    "Telefon Kılıfı": {
        "target": "Akıllı Telefon", "brands": ["Spigen", "Ttec", "Baseus", "Ugreen"], "price": (150, 900),
        "titles": ["{brand} {model} Uyumlu Silikon Kılıf", "{brand} {model} Telefon Kılıfı Darbe Emici"],
        "details": ["Yumuşak dokuludur, kaymaz.", "Kamera çevresini korur."],
    },
    "Şarj Aleti": {
        "target": "Akıllı Telefon", "brands": ["Anker", "Baseus", "Ttec", "Ugreen"], "price": (200, 1500),
        "titles": ["{brand} {model} Uyumlu Hızlı Şarj Aleti 25W", "{brand} {model} Telefon Şarj Adaptörü 45W"],
        "details": ["Hızlı şarj destekler.", "Aşırı ısınmaya karşı korumalıdır."],
    },
    "Laptop Çantası": {
        "target": "Dizüstü Bilgisayar", "brands": ["Targus", "Classone", "Samsonite"], "price": (300, 3000),
        "titles": ["{brand} {model} Uyumlu Laptop Çantası", "{brand} {model} Notebook Sırt Çantası"],
        "details": ["Su geçirmez kumaştan üretilmiştir.", "Hafif yapısıyla kolay taşınır."],
    },
    "Saat Kordonu": {
        "target": "Akıllı Saat", "brands": ["Ttec", "Spigen", "Baseus"], "price": (100, 800),
        "titles": ["{brand} {model} Uyumlu Silikon Kordon", "{brand} {model} Saat Kordonu Metal"],
        "details": ["Suya dayanıklıdır.", "Kolay takılıp çıkarılır."],
    },
}

POSITIVE_REVIEWS = [
    "Ürün çok kaliteli, tavsiye ederim.", "Kargo hızlıydı, paketleme özenliydi.",
    "Fiyatına göre gayet başarılı.", "Beklentimin üzerinde çıktı, çok memnunum.",
    "Kullanımı kolay, herkese öneririm.",
]
NEGATIVE_REVIEWS = [
    "Ürün beklediğim gibi çıkmadı.", "Kargo geç geldi.", "Fiyatı biraz yüksek.", "İade ettim, memnun kalmadım.",
]
COMPARISONS = [   # {} yerine rakip marka + ürün adı gelir ("Samsung telefon")
    "Daha önce {} kullanıyordum, bu ondan daha iyi.", "{} ile karşılaştırınca fiyatı daha mantıklı.",
    "Eşimin {} modelinden daha çok beğendim.", "{} almayı düşünüyordum, bunu aldım.",
]


# ------------------------------------------------------------------ test sorguları
def _brand_category() -> list:
    words = {"Akıllı Telefon": ["telefon", "akıllı telefon", "cep telefonu"],
             "Dizüstü Bilgisayar": ["laptop", "dizüstü bilgisayar", "notebook"],
             "Kulaklık": ["kulaklık", "bluetooth kulaklık"], "Akıllı Saat": ["saat", "akıllı saat"],
             "Spor Ayakkabı": ["ayakkabı", "spor ayakkabı"], "Kahve Makinesi": ["kahve makinesi"],
             "Televizyon": ["televizyon", "smart tv"], "Elektrikli Süpürge": ["süpürge", "elektrikli süpürge"]}
    out = []
    for category, spec in CATEGORIES.items():
        for i, brand in enumerate(list(spec["brands"])[:4]):
            word = words[category][i % len(words[category])]
            out.append((f"{brand.lower()} {word}", {"category": category, "brand": brand}))
    return out


def _model(text: str, category: str, brand: str, model: str, family: bool = False) -> tuple:
    return text, {"category": category, "brand": brand, "model": model, **({"family": True} if family else {})}


def _feature_query(text: str, category: str, feature: str, brand: str = "") -> tuple:
    return text, {"category": category, "feature": feature, **({"brand": brand} if brand else {})}


def _accessory(text: str, category: str, brand: str = "") -> tuple:
    return text, {"category": category, **({"brand": brand} if brand else {})}


_PHONE, _LAPTOP, _EAR, _WATCH = "Akıllı Telefon", "Dizüstü Bilgisayar", "Kulaklık", "Akıllı Saat"
_SHOE, _COFFEE, _TV, _VACUUM = "Spor Ayakkabı", "Kahve Makinesi", "Televizyon", "Elektrikli Süpürge"

QUERIES = {
    "Marka + kategori": _brand_category(),
    "Marka": [(b.lower(), {"brand": b}) for b in
              ("Samsung", "Apple", "Xiaomi", "Sony", "Philips", "Huawei", "Lenovo", "Nike", "Dyson", "Fakir")],
    "Model": [
        _model("galaxy a55", _PHONE, "Samsung", "Galaxy A55"),
        _model("iphone 15", _PHONE, "Apple", "iPhone 15"),
        _model("redmi note 13", _PHONE, "Xiaomi", "Redmi Note 13"),
        _model("samsung galaxy s24 ultra", _PHONE, "Samsung", "Galaxy S24 Ultra"),
        _model("huawei p60 pro", _PHONE, "Huawei", "P60 Pro"),
        _model("macbook air", _LAPTOP, "Apple", "MacBook Air", family=True),
        _model("lenovo legion 5", _LAPTOP, "Lenovo", "Legion 5"),
        _model("inspiron 15", _LAPTOP, "Dell", "Inspiron 15"),
        _model("asus zenbook", _LAPTOP, "Asus", "Zenbook 14"),
        _model("airpods pro", _EAR, "Apple", "AirPods Pro 2"),
        _model("sony wh-1000xm5", _EAR, "Sony", "WH-1000XM5"),
        _model("galaxy buds fe", _EAR, "Samsung", "Galaxy Buds FE"),
        _model("apple watch se", _WATCH, "Apple", "Watch SE"),
        _model("galaxy watch7", _WATCH, "Samsung", "Galaxy Watch7"),
        _model("garmin fenix 7", _WATCH, "Garmin", "Fenix 7"),
        _model("air max 270", _SHOE, "Nike", "Air Max 270"),
        _model("adidas superstar", _SHOE, "Adidas", "Superstar"),
        _model("okka minio", _COFFEE, "Arzum", "Okka Minio"),
        _model("delonghi magnifica", _COFFEE, "De'Longhi", "Magnifica S"),
        _model("dyson v15", _VACUUM, "Dyson", "V15 Detect"),
    ],
    "Özellik + kategori": [
        _feature_query("uzun pil ömrü telefon", _PHONE, "uzun pil"),
        _feature_query("hızlı şarjlı telefon", _PHONE, "hızlı şarj"),
        _feature_query("kamerası iyi telefon", _PHONE, "kamera"),
        _feature_query("suya dayanıklı telefon", _PHONE, "suya dayanıklı"),
        _feature_query("oyuncu bilgisayarı", _LAPTOP, "oyun"),
        _feature_query("hafif laptop", _LAPTOP, "hafif"),
        _feature_query("uzun pil ömürlü notebook", _LAPTOP, "uzun pil"),
        _feature_query("gürültü engelleyen kulaklık", _EAR, "gürültü engelleme"),
        _feature_query("spor kulaklığı", _EAR, "spor"),
        _feature_query("mikrofonlu kulaklık", _EAR, "mikrofon"),
        _feature_query("su geçirmez akıllı saat", _WATCH, "su geçirmez"),
        _feature_query("gps li saat", _WATCH, "gps"),
        _feature_query("nabız ölçen saat", _WATCH, "nabız"),
        _feature_query("koşu ayakkabısı", _SHOE, "koşu"),
        _feature_query("ortopedik ayakkabı", _SHOE, "ortopedik"),
        _feature_query("su geçirmez ayakkabı", _SHOE, "su geçirmez"),
        _feature_query("deri ayakkabı", _SHOE, "deri"),
        _feature_query("türk kahvesi makinesi", _COFFEE, "türk kahvesi"),
        _feature_query("espresso makinesi", _COFFEE, "espresso"),
        _feature_query("süt köpürtücülü kahve makinesi", _COFFEE, "süt köpürtücü"),
        _feature_query("oled televizyon", _TV, "oled"),
        _feature_query("4k televizyon", _TV, "4k"),
        _feature_query("oyun modlu televizyon", _TV, "oyun modu"),
        _feature_query("kablosuz süpürge", _VACUUM, "kablosuz"),
        _feature_query("robot süpürge", _VACUUM, "robot"),
        _feature_query("evcil hayvan süpürgesi", _VACUUM, "evcil hayvan"),
    ],
    "Marka + özellik": [
        _feature_query("samsung hızlı şarj telefon", _PHONE, "hızlı şarj", "Samsung"),
        _feature_query("xiaomi uzun pil telefon", _PHONE, "uzun pil", "Xiaomi"),
        _feature_query("apple suya dayanıklı telefon", _PHONE, "suya dayanıklı", "Apple"),
        _feature_query("asus oyuncu bilgisayarı", _LAPTOP, "oyun", "Asus"),
        _feature_query("hp hafif laptop", _LAPTOP, "hafif", "HP"),
        _feature_query("sony gürültü engelleyen kulaklık", _EAR, "gürültü engelleme", "Sony"),
        _feature_query("jbl spor kulaklık", _EAR, "spor", "JBL"),
        _feature_query("huawei su geçirmez saat", _WATCH, "su geçirmez", "Huawei"),
        _feature_query("nike koşu ayakkabısı", _SHOE, "koşu", "Nike"),
        _feature_query("skechers ortopedik ayakkabı", _SHOE, "ortopedik", "Skechers"),
        _feature_query("philips espresso makinesi", _COFFEE, "espresso", "Philips"),
        _feature_query("lg oled televizyon", _TV, "oled", "LG"),
        _feature_query("samsung 4k televizyon", _TV, "4k", "Samsung"),
        _feature_query("xiaomi robot süpürge", _VACUUM, "robot", "Xiaomi"),
    ],
    "Aksesuar": [
        _accessory("samsung telefon kılıfı", "Telefon Kılıfı", "Samsung"),
        _accessory("iphone kılıf", "Telefon Kılıfı", "Apple"),
        _accessory("xiaomi kılıf", "Telefon Kılıfı", "Xiaomi"),
        _accessory("silikon telefon kılıfı", "Telefon Kılıfı"),
        _accessory("hızlı şarj aleti", "Şarj Aleti"),
        _accessory("iphone şarj aleti", "Şarj Aleti", "Apple"),
        _accessory("samsung şarj adaptörü", "Şarj Aleti", "Samsung"),
        _accessory("laptop çantası", "Laptop Çantası"),
        _accessory("macbook çantası", "Laptop Çantası", "Apple"),
        _accessory("notebook sırt çantası", "Laptop Çantası"),
        _accessory("apple watch kordon", "Saat Kordonu", "Apple"),
        _accessory("samsung saat kordonu", "Saat Kordonu", "Samsung"),
    ],
}
