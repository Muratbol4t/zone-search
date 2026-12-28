"""
Metin ön işleme hattı.

Sıra önemlidir; indeksleme, sorgu ve vurgulama aynı nesneyi kullanır:

  1. Küçük harfe çevirme. Türkçede 'I' -> 'ı' ve 'İ' -> 'i' olur (str.lower() bunu yanlış yapar).
  2. Kesme işareti: "iPhone'a" -> iphone (kısa ek atılır), "De'Longhi" -> delonghi (birleştirilir).
  3. Tokenization: harf/rakam dizileri.
  4. Durak kelime temizliği. Harf katlamadan ÖNCE yapılır; yoksa "şu" (durak kelime) ile
     "su" ("su geçirmez") aynı kelimeye dönüşür.
  5. Gövdeleme: ilk n harf (Fn), Snowball veya yok.
  6. Harf katlama (IIR 2.2.3, eşdeğerlik sınıfları): ç->c, ğ->g, ı->i, ö->o, ş->s, ü->u.
     İki sorunu birden çözer:
       - "kulaklik" yazan kullanıcı "kulaklık" ürünlerini bulur.
       - Türkçe kural İngilizce ürün adlarını bozar ("Inspiron" -> "ınspiron"); katlama
         sonrasında hem ürün hem sorgu "inspiron" olur.
"""
from __future__ import annotations

import re
from typing import Dict, List

import snowballstemmer

STOPWORDS = {
    "tr": frozenset("""
        acaba ama ancak artık aslında az bana bazen bazı belki ben beni benim bile bir birkaç birçok
        biri birisi bize bizi bizim bu buna bunda bundan bunlar bunları bunların bunu bunun burada
        çok çünkü da daha dahi de defa diye en gibi göre hem hep hepsi her hiç için ile ilgili ise
        işte kadar ki kim kimi mı mi mu mü nasıl ne neden nerede niye o olan olarak oldu olduğu
        olsa on ona ondan onlar onları onu onun orada öyle sadece sanki şey şu şunu tüm ve veya ya
        yani zaten önce sonra ayrıca tarafından üzere
    """.split()),
    "en": frozenset("""
        a an and are as at be but by for from has have he her his i if in into is it its my no not of
        on or our she so such that the their then there these they this to was we were will with you your
    """.split()),
}

_FOLD = str.maketrans("çğıöşüâîû", "cgiosuaiu")
_TOKEN = re.compile(r"[^\W_]+", re.UNICODE)
_APOSTROPHE = re.compile(r"([^\W_]+)['’]([^\W\d_]+)", re.UNICODE)
_SNOWBALL_LANG = {"tr": "turkish", "en": "english"}
_MAX_SUFFIX = 4  # 'a, 'nin, 'dan, 'ları: Türkçe çekim ekleri en fazla 4 harf


def turkish_lower(text: str) -> str:
    """Türkçe kurallarına uygun küçük harf: I -> ı, İ -> i."""
    return text.replace("I", "ı").replace("İ", "i").lower()


def fold(text: str) -> str:
    """Türkçe karakterleri ASCII karşılıklarına indirger."""
    return text.translate(_FOLD)


def _join_apostrophe(match: re.Match) -> str:
    stem, tail = match.groups()
    return stem if len(tail) <= _MAX_SUFFIX else stem + tail


class Preprocessor:
    """Metni indeks terimlerine çeviren, durumsuz ve çağrılabilir hat.

    stemmer : "f4".."f7" (ilk n harf), "snowball" veya "none"
    language: "tr" veya "en" (ESCI deneyi İngilizce veri kullanır)
    """

    STEMMERS = ("f4", "f5", "f6", "f7", "snowball", "none")

    def __init__(self, stemmer: str = "f5", ascii_fold: bool = True, language: str = "tr"):
        if stemmer not in self.STEMMERS:
            raise ValueError(f"stemmer şunlardan biri olmalı: {', '.join(self.STEMMERS)}")
        if language not in STOPWORDS:
            raise ValueError(f"language şunlardan biri olmalı: {', '.join(STOPWORDS)}")
        self.stemmer = stemmer
        self.ascii_fold = ascii_fold
        self.language = language
        self._stopwords = STOPWORDS[language]
        self._prefix = int(stemmer[1:]) if stemmer[0] == "f" else None
        self._snowball = (snowballstemmer.stemmer(_SNOWBALL_LANG[language])
                          if stemmer == "snowball" else None)
        self._cache: Dict[str, str] = {}

    @property
    def config(self) -> Dict[str, object]:
        """İndeks dosyasına yazılan ayarlar: aynı hat yeniden kurulabilsin."""
        return {"stemmer": self.stemmer, "ascii_fold": self.ascii_fold, "language": self.language}

    def tokenize(self, text: str) -> List[str]:
        text = turkish_lower(text or "") if self.language == "tr" else (text or "").lower()
        return _TOKEN.findall(_APOSTROPHE.sub(_join_apostrophe, text))

    def normalize(self, token: str) -> str:
        """Tek bir token'ı gövdeler ve katlar (sonuç önbelleğe alınır)."""
        term = self._cache.get(token)
        if term is None:
            term = self._cache[token] = self._normalize(token)
        return term

    def _normalize(self, token: str) -> str:
        has_digit = any(c.isdigit() for c in token)  # "a55", "1000xm5" model kodudur, kırpılmaz
        if self._prefix and not has_digit:
            token = token[: self._prefix]
        elif self._snowball and not has_digit:
            token = self._snowball.stemWord(token)
        return fold(token) if self.ascii_fold else token

    def __call__(self, text: str) -> List[str]:
        return [self.normalize(t) for t in self.tokenize(text) if t not in self._stopwords]
