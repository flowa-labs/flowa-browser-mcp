"""Language of messages, readings and tool descriptions: English by default, Portuguese or Spanish by FLOWA_BROWSER_LANG.

The Portuguese text stays in the code as the key, inside `_()`. The catalogs `i18n/en.py` and `i18n/es.py` map it to each
language. Only the chosen language is loaded. A text missing in Spanish falls back to English, never to an empty key.
"""
from __future__ import annotations

import importlib
import os
import sys

IDIOMAS = ("en", "pt", "es")
PADRAO = "en"

_pedido = (os.environ.get("FLOWA_BROWSER_LANG") or PADRAO).strip().lower().replace("_", "-").split("-")[0]
IDIOMA = _pedido if _pedido in IDIOMAS else PADRAO
if _pedido not in IDIOMAS:
    print(f"flowa-browser: unknown FLOWA_BROWSER_LANG {_pedido!r}; using English (en, pt or es)", file=sys.stderr)


def _carregar(idioma: str) -> dict[str, str]:
    return importlib.import_module(f"{__package__}.i18n.{idioma}").TEXTOS


_CATALOGOS = [] if IDIOMA == "pt" else [_carregar(IDIOMA)] + ([_carregar("en")] if IDIOMA != "en" else [])


def _(texto: str) -> str:
    """Text in the chosen language. The argument is the Portuguese original; placeholders `{name}` are kept."""
    for catalogo in _CATALOGOS:
        traducao = catalogo.get(texto)
        if traducao:
            return traducao
    return texto
