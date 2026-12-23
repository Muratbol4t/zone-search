"""
Metin ön işleme hattı (Türkçe odaklı).

Adımlar:
  1. Türkçe'ye uygun büyük/küçük harf dönüşümü (case folding):
       'I' -> 'ı', 'İ' -> 'i'  (Python'un str.lower() fonksiyonu 'I' harfini 'i' yapar, Türkçe için yanlıştır)
  2. Kesme işareti (apostrof) kuralı:
       "iPhone'a"  -> "iphone"   (kısa ek atılır)
       "De'Longhi" -> "delonghi" (uzun parça ek değildir, birleştirilir)
  3. Tokenization: harf ve rakam dizileri ([a-zçğıöşü0-9]+)
  4. Durak kelime (stop word) temizliği
  5. Gövdeleme (stemming), üç seçenek:
       "f5"       : İlk 5 karakteri alma (fixed prefix truncation). Can vd. (2008) Türkçe bilgi
                    erişiminde F5'in morfolojik çözümleyicilere yakın sonuç verdiğini göstermiştir.
       "snowball" : Snowball Turkish stemmer (kural tabanlı ek atma)
       "none"     : Gövdeleme yok
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import List

try:
    import snowballstemmer
    _STEMMER = snowballstemmer.stemmer("turkish")
except ImportError:  # pragma: no cover - bağımlılık yoksa sistem yine çalışır
    _STEMMER = None

TURKISH_STOPWORDS = frozenset("""
acaba ama ancak artık aslında az bana bazen bazı belki ben beni benim bile bir birkaç birçok
biri birisi bize bizi bizim bu buna bunda bundan bunlar bunları bunların bunu bunun burada
çok çünkü da daha dahi de defa diye en gibi göre hem hep hepsi her hiç için ile ilgili ise
işte kadar ki kim kimi mı mi mu mü nasıl ne neden nerede niye o olan olarak oldu olduğu
olsa on ona ondan onlar onları onu onun orada öyle sadece sanki şey şu şunu tüm ve veya ya
yani zaten önce sonra ayrıca ile için tarafından üzere
""".split())

_TOKEN_RE = re.compile(r"[a-zçğıöşü0-9]+")
_APOSTROPHE_RE = re.compile(r"([a-zçğıöşü0-9]+)['’]([a-zçğıöşü]+)")


def turkish_lower(text: str) -> str:
    """Türkçe kurallarına uygun küçük harfe dönüştürme."""
    return text.replace("I", "ı").replace("İ", "i").lower()


def _apostrophe_fix(match: re.Match) -> str:
    stem, tail = match.group(1), match.group(2)
    # Türkçe çekim ekleri kısadır ('a, 'nin, 'dan, 'ları ...): ek ise at, değilse birleştir
    return stem if len(tail) <= 4 else stem + tail


class Preprocessor:
    """Sorgu ve dokümanlar için ortak ön işleme hattı.

    Aynı hattın hem indekslemede hem de sorgu işlemede kullanılması zorunludur;
    aksi halde 'telefonlar' (doküman) ile 'telefon' (sorgu) eşleşmez.
    """

    STEMMERS = ("f5", "snowball", "none")

    def __init__(self, stemmer: str = "f5", remove_stopwords: bool = True, prefix_len: int = 5):
        if stemmer not in self.STEMMERS:
            raise ValueError(f"stemmer şunlardan biri olmalı: {self.STEMMERS}")
        if stemmer == "snowball" and _STEMMER is None:
            raise ImportError("snowball için: pip install snowballstemmer")
        self.stemmer = stemmer
        self.prefix_len = prefix_len
        self.remove_stopwords = remove_stopwords

    def tokenize(self, text: str) -> List[str]:
        text = turkish_lower(text or "")
        text = _APOSTROPHE_RE.sub(_apostrophe_fix, text)
        return _TOKEN_RE.findall(text)

    @staticmethod
    @lru_cache(maxsize=200_000)
    def _snowball(token: str) -> str:
        return _STEMMER.stemWord(token)

    def stem(self, token: str) -> str:
        if self.stemmer == "f5":
            # Rakam içeren tokenlar (a55, 128, 15) model/özellik kodudur, kırpılmaz
            return token if any(c.isdigit() for c in token) else token[: self.prefix_len]
        if self.stemmer == "snowball":
            return self._snowball(token)
        return token

    def __call__(self, text: str) -> List[str]:
        tokens = self.tokenize(text)
        if self.remove_stopwords:
            tokens = [t for t in tokens if t not in TURKISH_STOPWORDS]
        if self.stemmer != "none":
            tokens = [self.stem(t) for t in tokens]
        return tokens
