"""Sonuç metinlerinde sorgu terimlerini vurgulama ve kısa alıntı (snippet) üretme."""
from __future__ import annotations

import html
import re
from typing import Collection

from .preprocessing import Preprocessor

_WORD = re.compile(r"[^\W_]+(?:['’][^\W\d_]+)?", re.UNICODE)


def highlight(text: str, terms: Collection[str], pre: Preprocessor,
              start: str = "<mark>", end: str = "</mark>", escape: bool = True) -> str:
    """Eşleşen kelimeleri işaretler. İndeksle aynı ön işleme kullanıldığı için "telefonu" da bulunur."""
    clean = html.escape if escape else str
    out, last = [], 0
    for m in _WORD.finditer(text):
        out.append(clean(text[last:m.start()]))
        word = clean(m.group())
        out.append(f"{start}{word}{end}" if set(pre(m.group())) & set(terms) else word)
        last = m.end()
    out.append(clean(text[last:]))
    return "".join(out)


def snippet(text: str, terms: Collection[str], pre: Preprocessor, width: int = 160, **kwargs) -> str:
    """En çok farklı sorgu terimini içeren `width` karakterlik pencereyi seçip vurgular."""
    if len(text) <= width:
        return highlight(text, terms, pre, **kwargs)
    hits = [(m.start(), t) for m in _WORD.finditer(text) for t in set(pre(m.group())) & set(terms)]
    start = max((s for s, _ in hits), default=0,
                key=lambda s: (len({t for p, t in hits if s <= p < s + width}), -s))
    start = min(start, len(text) - width)
    if start:   # kelimenin ortasından başlama
        start = text.rfind(" ", 0, start + 1) + 1
    stop = start + width
    if stop < len(text):
        stop = max(text.rfind(" ", start, stop), start + 1)
    body = highlight(text[start:stop], terms, pre, **kwargs)
    return ("… " if start else "") + body + (" …" if stop < len(text) else "")
