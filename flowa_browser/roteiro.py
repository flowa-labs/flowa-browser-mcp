"""Script mode: `browser.<tool>(...)` with the same English names, parameters and values as the MCP tools.

    flowa-browser <<'PY'
    page = browser.open("https://example.com", mode="items")
    print(browser.act(3, "fill", "Ana"))
    PY

The internal Portuguese functions (abrir, agir...) stay available for older scripts.
"""
from __future__ import annotations

from . import api, interface


class Navegador:
    """Each attribute is a tool: positional arguments follow the order of its parameters in the MCP schema."""

    def __getattr__(self, nome: str):
        if nome == "screenshot":
            return api.print_de_excecao
        if nome not in interface.FERRAMENTAS or nome == "audit":
            raise AttributeError(f"browser.{nome}: use one of {', '.join(sorted(set(interface.FERRAMENTAS) - {'audit'}))}, screenshot")
        ordem = list(interface.FERRAMENTAS[nome][1])

        def chamar(*args, **kwargs):
            if len(args) > len(ordem):
                raise TypeError(f"browser.{nome}: at most {len(ordem)} positional arguments ({', '.join(ordem)})")
            argumentos = {**dict(zip(ordem, args)), **kwargs}
            desconhecidos = set(argumentos) - set(ordem)
            if desconhecidos:
                raise TypeError(f"browser.{nome}: unknown argument {', '.join(sorted(desconhecidos))}; use {', '.join(ordem)}")
            funcao, internos = interface.para_dentro(nome, argumentos)
            return getattr(api, funcao)(**internos)

        chamar.__name__ = nome
        return chamar

    def __dir__(self):
        return sorted(set(interface.FERRAMENTAS) - {"audit"} | {"screenshot"})


browser = Navegador()
