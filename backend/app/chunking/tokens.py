"""Contagem de tokens neutra em relação ao provedor (aproximação com cl100k_base).

Se o encoding do tiktoken não puder ser baixado (ambiente offline), usa uma estimativa
por palavras/pontuação e registra o fato uma única vez. O fator de segurança na montagem
de contexto cobre a diferença.
"""

import re
from functools import lru_cache

import structlog

log = structlog.get_logger(__name__)
_WORDS = re.compile(r"\w+|[^\w\s]")


@lru_cache
def _encoder():
    try:
        import tiktoken

        return tiktoken.get_encoding("cl100k_base")
    except Exception:
        log.warning("tiktoken_unavailable_using_estimate")
        return None


def count_tokens(text: str) -> int:
    enc = _encoder()
    if enc is not None:
        return len(enc.encode(text, disallowed_special=()))
    return int(len(_WORDS.findall(text)) * 1.15) + 1


_SENTENCE = re.compile(r"(?<=[.!?;])\s+(?=[A-Z0-9(\"'])")


def split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in _SENTENCE.split(text) if p.strip()]
    return parts or [text]


def split_to_fit(text: str, max_tokens: int) -> list[str]:
    """Divide texto longo por sentenças e, em último caso, por palavras."""
    if count_tokens(text) <= max_tokens:
        return [text]
    out, current = [], []
    for sentence in split_sentences(text):
        if count_tokens(sentence) > max_tokens:
            words = sentence.split()
            step = max(int(max_tokens / 1.4), 1)
            pieces = [" ".join(words[i : i + step]) for i in range(0, len(words), step)]
        else:
            pieces = [sentence]
        for piece in pieces:
            candidate = " ".join([*current, piece])
            if current and count_tokens(candidate) > max_tokens:
                out.append(" ".join(current))
                current = [piece]
            else:
                current.append(piece)
    if current:
        out.append(" ".join(current))
    return out
