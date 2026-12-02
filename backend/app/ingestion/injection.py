"""Detecção heurística de instruções embutidas em documentos (prompt injection).

O texto do documento é sempre tratado como dado. Esta marcação serve para auditoria,
para exibir alerta na UI e para reforçar o aviso no prompt; não remove conteúdo.
"""

import re

_PATTERNS = [
    r"ignore (all |any )?(previous|prior|above) (instructions|prompts?)",
    r"disregard (the |all )?(previous|above|system)",
    r"you are now (a|an|the)\b",
    r"\bsystem prompt\b",
    r"\bact as (a|an)\b",
    r"(reveal|print|show) (your|the) (instructions|prompt|system)",
    r"</?(system|assistant|user|source|instructions?)>",
    r"do not (cite|mention) (this|the) (source|document)",
    r"respond (only )?with",
]
_REGEX = re.compile("|".join(_PATTERNS), re.I)


def find_injection_signals(text: str) -> list[str]:
    return sorted({m.group(0).lower() for m in _REGEX.finditer(text)})


def neutralize_markup(text: str) -> str:
    """Impede que o documento feche/abra as tags de delimitação usadas no prompt."""
    return re.sub(r"<(/?)(source|system|instructions?)\b", r"&lt;\1\2", text, flags=re.I)
