"""
Doğal dilde yazılmış parametrik kısıtları sorgudan ayırır.

    "20.000 tl altı samsung telefon 4 yıldız üstü"
        -> metin   : "samsung telefon"
        -> filtre  : fiyat ≤ 20.000 TL, puan ≥ 4

Para birimi (tl / lira / ₺) veya "yıldız / puan" yazılmayan sayılara dokunulmaz; "iphone 15"
bir model adı olarak kalır.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from .parametric import Filters
from .preprocessing import fold, turkish_lower

_NUM = r"(\d{1,3}(?:\.\d{3})+|\d+(?:,\d+)?)(?:\s*(bin|k)\b)?"
_CUR = r"\s*(?:tl|lira|₺)(?:['’]?(?:ye|ya|den|dan|nin|lik))?(?!\w)"
_BELOW = r"(?:altinda|alti|asagisi|kadar|ucuz)(?!\w)"
_ABOVE = r"(?:ve\s+)?(?:ustunde|ustu|uzerinde|uzeri|yukarisi|pahali)(?!\w)"
_STARS = r"(?<![\d.,])([0-4](?:[.,]\d)?|5(?:[.,]0)?)\s*(?:yildiz|puan)(?:li|in|dan)?(?!\w)"

_RANGE = re.compile(rf"{_NUM}(?:{_CUR})?\s*(?:-|–|ile|ila)\s*{_NUM}{_CUR}(?:\s*(?:arasinda|arasi)(?!\w))?")
_PRICE_MAX = re.compile(rf"(?:(?:en\s+fazla|en\s+cok|maksimum|max)\s+{_NUM}{_CUR}|{_NUM}{_CUR}\s*{_BELOW})")
_PRICE_MIN = re.compile(rf"(?:(?:en\s+az|minimum|min)\s+{_NUM}{_CUR}|{_NUM}{_CUR}\s*{_ABOVE})")
_RATING = re.compile(rf"(?:en\s+az\s+)?{_STARS}(?:\s*{_ABOVE})?")


@dataclass(frozen=True)
class ParsedQuery:
    """Ayrıştırılmış sorgu: aranacak metin ve metinden çıkarılan filtreler."""

    text: str
    filters: Filters = field(default_factory=Filters)


def _amount(number: str, unit: Optional[str]) -> float:
    value = float(number.replace(".", "").replace(",", "."))
    return value * 1000 if unit else value


def parse_query(query: str) -> ParsedQuery:
    """Fiyat ve puan ifadelerini filtreye çevirir, kalan metni olduğu gibi bırakır."""
    text = query
    price_min = price_max = min_rating = None

    def take(pattern: re.Pattern):
        """İlk eşleşmeyi metinden çıkarır ve dolu grupları döndürür."""
        nonlocal text
        # Katlama harf sayısını değiştirmez; eşleşme konumları özgün metin için de geçerlidir.
        match = pattern.search(fold(turkish_lower(text)))
        if match:
            text = text[: match.start()] + " " + text[match.end():]
        return match

    if m := take(_RANGE):
        low_unit = m[2] or m[4]           # "10-20 bin tl": birim iki sayı için de geçerli
        price_min, price_max = sorted((_amount(m[1], low_unit), _amount(m[3], m[4])))
    if m := take(_PRICE_MAX):
        price_max = _amount(m[1] or m[3], m[2] or m[4])
    if m := take(_PRICE_MIN):
        price_min = _amount(m[1] or m[3], m[2] or m[4])
    if m := take(_RATING):
        min_rating = float(m[1].replace(",", "."))

    return ParsedQuery(" ".join(text.split()), Filters(price_min, price_max, min_rating))
