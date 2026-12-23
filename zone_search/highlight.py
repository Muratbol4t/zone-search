"""
Sonuç metinlerinde sorgu terimlerini vurgulama (snippet/highlight).

Vurgulama, indekslemedeki ön işleme hattının aynısıyla yapılır; böylece 'telefonu' kelimesi
'telefon' sorgusu için de işaretlenir (gövdeleme sonrası eşleşme).
"""
from __future__ import annotations

import html
import re
from typing import Iterable

from .preprocessing import Preprocessor

_WORD_RE = re.compile(r"\w+(?:['’]\w+)?", re.UNICODE)


def highlight(text: str, query_terms: Iterable[str], pre: Preprocessor,
              start: str = "<mark>", end: str = "</mark>", escape_html: bool = True) -> str:
    terms = set(query_terms)
    out, last = [], 0
    for m in _WORD_RE.finditer(text):
        out.append(html.escape(text[last:m.start()]) if escape_html else text[last:m.start()])
        word = m.group(0)
        shown = html.escape(word) if escape_html else word
        stems = pre(word)
        out.append(f"{start}{shown}{end}" if stems and set(stems) & terms else shown)
        last = m.end()
    out.append(html.escape(text[last:]) if escape_html else text[last:])
    return "".join(out)


def snippet(text: str, query_terms: Iterable[str], pre: Preprocessor, width: int = 160, **kw) -> str:
    """Metin uzunsa ilk eşleşmenin çevresinden kısa bir pencere alır."""
    if len(text) <= width:
        return highlight(text, query_terms, pre, **kw)
    terms = set(query_terms)
    pos = 0
    for m in _WORD_RE.finditer(text):
        if set(pre(m.group(0))) & terms:
            pos = m.start()
            break
    s = max(0, pos - width // 3)
    e = min(len(text), s + width)
    piece = text[s:e]
    return ("…" if s > 0 else "") + highlight(piece, terms, pre, **kw) + ("…" if e < len(text) else "")
