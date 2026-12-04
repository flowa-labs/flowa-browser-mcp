"""The public interface in English, mapped to the internal functions (which keep their Portuguese names).

One table serves the MCP server, the command and script mode, so a tool, a parameter or a value has the same English
name everywhere and in every message language.
"""
from __future__ import annotations

TEXTO = {"type": "string"}
NUMERO = {"type": "integer"}
SIM_NAO = {"type": "boolean"}

# Accepted English values -> internal value.
ACOES = {"click": "clicar", "fill": "preencher", "type": "digitar", "clear": "limpar", "select": "escolher", "check": "marcar",
         "uncheck": "desmarcar", "hover": "passar", "focus": "focar", "upload": "arquivo", "password": "senha"}
MODOS = {"full": "completo", "items": "itens", "text": "texto"}
DISPOSITIVOS = {"phone": "celular", "tablet": "tablet"}
REDES = {"slow-3g": "3g-lento", "3g": "3g", "4g": "4g", "offline": "offline"}
TECLAS = ("Enter", "Tab", "Escape", "Space", "Backspace", "Delete", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight",
          "Home", "End", "PageUp", "PageDown")

VALORES = {"mode": MODOS, "action": ACOES, "device": DISPOSITIVOS, "network": REDES}


def _enum(tabela) -> dict:
    return {"type": "string", "enum": list(tabela)}


_PASSO = {"type": "object",
          "properties": {"number": NUMERO, "action": _enum(ACOES), "value": TEXTO, "confirmed": SIM_NAO},
          "required": ["number"], "additionalProperties": False}

# English tool -> (internal function, {English parameter: (internal parameter, JSON schema)}, required, effect).
# Effect: "le" only reads; "muda" changes the browser without sending or deleting data, or returns data the client should
# not fetch without consent (request bodies, the user's tabs); "apaga" may send, delete or close something.
FERRAMENTAS = {
    "open": ("abrir", {"url": ("url", TEXTO), "new_tab": ("nova", SIM_NAO), "search": ("busca", TEXTO),
                       "mode": ("modo", _enum(MODOS))}, ["url"], "muda"),
    "read": ("ler", {"search": ("busca", TEXTO), "mode": ("modo", _enum(MODOS)), "page": ("pagina", NUMERO),
                     "changes": ("mudancas", SIM_NAO)}, [], "le"),
    "act": ("agir", {"number": ("numero", NUMERO), "action": ("acao", _enum(ACOES)), "value": ("valor", TEXTO),
                     "confirmed": ("confirmado", SIM_NAO)}, ["number"], "apaga"),
    "press_key": ("tecla", {"key": ("nome", {"type": "string", "enum": list(TECLAS)}), "number": ("numero", NUMERO),
                            "confirmed": ("confirmado", SIM_NAO)}, ["key"], "apaga"),
    "network": ("rede", {"filter": ("filtro", TEXTO), "all": ("todos", SIM_NAO), "body": ("corpo", TEXTO),
                         "request_body": ("envio", TEXTO), "history": ("historico", SIM_NAO)}, [], "muda"),
    "console": ("console", {"all": ("todos", SIM_NAO)}, [], "le"),
    "emulate": ("emular", {"device": ("dispositivo", _enum(DISPOSITIVOS)), "network": ("rede_lenta", _enum(REDES)),
                           "cpu": ("cpu", {"type": "number", "minimum": 1, "maximum": 20})}, [], "muda"),
    "batch": ("lote", {"actions": ("acoes", {"type": "array", "items": _PASSO, "minItems": 1})}, ["actions"], "apaga"),
    "performance": ("desempenho", {}, [], "le"),
    "audit": ("auditar", {"url": ("url", TEXTO), "mobile": ("celular", SIM_NAO)}, ["url"], "apaga"),
    "styles": ("estilos", {"number": ("numero", NUMERO), "properties": ("propriedades", {"type": "array", "items": TEXTO})},
               ["number"], "le"),
    "drag": ("arrastar", {"from": ("de", NUMERO), "to": ("para", NUMERO), "confirmed": ("confirmado", SIM_NAO)},
             ["from", "to"], "apaga"),
    "click_text": ("clicar_texto", {"text": ("texto", TEXTO), "confirmed": ("confirmado", SIM_NAO)}, ["text"], "apaga"),
    "choose_option": ("marcar_opcao", {"question": ("pergunta", TEXTO), "answer": ("resposta", TEXTO),
                                       "confirmed": ("confirmado", SIM_NAO)}, ["question", "answer"], "apaga"),
    "tabs": ("abas", {}, [], "muda"),
    "use_tab": ("usar_aba", {"tab": ("prefixo", TEXTO)}, ["tab"], "muda"),
    "close_tab": ("fechar_aba", {"tab": ("prefixo", TEXTO)}, [], "apaga"),
    "back": ("voltar", {}, [], "muda"),
    "reload": ("recarregar", {}, [], "apaga"),
    "dialog": ("dialogo", {"accept": ("aceitar", SIM_NAO), "prompt_text": ("texto_da_resposta", TEXTO),
                           "confirmed": ("confirmado", SIM_NAO)}, [], "apaga"),
    "release": ("soltar", {}, [], "apaga"),
}


class ValorInvalido(ValueError):
    """An English value that the interface does not accept (the message names the accepted ones)."""


def _valor(parametro: str, valor):
    tabela = VALORES.get(parametro)
    if tabela is None or valor is None:
        return valor
    if valor not in tabela:
        raise ValorInvalido(f"{parametro}={valor!r}: use {', '.join(tabela)}")
    return tabela[valor]


def para_dentro(ferramenta: str, argumentos: dict) -> tuple[str, dict]:
    """(internal function, internal keyword arguments) for a call made with English names and values."""
    funcao, parametros, _, _ = FERRAMENTAS[ferramenta]
    internos = {}
    for nome, valor in argumentos.items():
        interno, _esquema = parametros[nome]
        if nome == "actions":
            valor = [{"numero": passo.get("number"), "acao": _valor("action", passo.get("action", "click")),
                      "valor": passo.get("value"), "confirmado": passo.get("confirmed") is True} for passo in valor]
        else:
            valor = _valor(nome, valor)
        internos[interno] = valor
    return funcao, internos
