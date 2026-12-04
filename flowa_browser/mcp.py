"""MCP server of Flowa Browser (stdio). One process that stays up and serves the tools without starting a process per call.
It is one more door to the same engine: the tools call the functions in flowa_browser.api through flowa_browser.interface.

Register in Claude Code:
    claude mcp add --scope user flowa-browser -- flowa-browser-mcp
FLOWA_BROWSER_LANG=pt or es changes the language of descriptions and messages (tool names stay in English).
FLOWA_BROWSER_REAL=1 uses the everyday browser instead of the dedicated Flowa browser.
"""
from __future__ import annotations

import contextlib
import importlib
import io
import json
import os
import sys

from . import cli, config, interface
from .idioma import IDIOMA, _

VERSOES_DO_PROTOCOLO = ("2025-06-18", "2025-03-26", "2024-11-05")  # the first is the newest the server speaks


def _textos() -> tuple[dict, dict]:
    """Descriptions in the chosen language, falling back to English key by key."""
    ingles = importlib.import_module(f"{__package__}.i18n.ferramentas_en").TOOLS
    if IDIOMA == "en":
        return ingles, ingles
    return importlib.import_module(f"{__package__}.i18n.ferramentas_{IDIOMA}").TOOLS, ingles


def _texto(textos: tuple[dict, dict], ferramenta: str, *caminho: str) -> str:
    for fonte in textos:
        valor = fonte.get(ferramenta, {})
        for parte in caminho:
            valor = valor.get(parte, {}) if isinstance(valor, dict) else {}
        if isinstance(valor, str) and valor:
            return valor
    return ""


def _lista_de_ferramentas() -> list[dict]:
    textos = _textos()
    lista = []
    for nome, (_funcao, parametros, obrigatorios, efeito) in interface.FERRAMENTAS.items():
        propriedades = {}
        for parametro, (_interno, esquema) in parametros.items():
            esquema = {**esquema, "description": _texto(textos, nome, "params", parametro)}
            if parametro == "actions":
                itens = esquema["items"]
                esquema["items"] = {**itens, "properties": {chave: {**valor, "description": _texto(textos, nome, "params", f"actions.{chave}")}
                                                            for chave, valor in itens["properties"].items()}}
            propriedades[parametro] = esquema
        titulo = _texto(textos, nome, "title")
        lista.append({
            "name": nome,
            "title": titulo,
            "description": _texto(textos, nome, "description"),
            "annotations": {"title": titulo, "readOnlyHint": efeito == "le", "destructiveHint": efeito == "apaga",
                            "idempotentHint": efeito == "le", "openWorldHint": True},
            "inputSchema": {"type": "object", "properties": propriedades, "required": obrigatorios, "additionalProperties": False},
            "outputSchema": {"type": "object", "required": ["text"],
                             "properties": {"text": {"type": "string", "description": _texto(textos, nome, "returns")}}},
        })
    return lista


_api = None


def _motor():
    """On the first call: build the locked environment (and open the Flowa browser), only then import the engine."""
    global _api
    real = os.environ.get("FLOWA_BROWSER_REAL") == "1"
    if _api is None:
        novo = cli.ambiente(real)
        for chave in [k for k in os.environ if k.startswith(config.PREFIXOS_DO_MOTOR)]:
            del os.environ[chave]  # an inherited variable could point the engine to another browser
        os.environ.update(novo)
        from . import api
        _api = api
        _garantir_daemon(real)
    return _api


def _garantir_daemon(real: bool) -> None:
    if not real and not os.environ.get("FLOWA_BROWSER_CDP_URL"):
        os.environ["BU_CDP_URL"] = cli.garantir_navegador_dedicado()  # reopened, it may be on another port
    from browser_harness import admin
    admin.ensure_daemon(wait=60)


_TIPOS = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "array": list, "object": dict}


def _tipo_errado(valor, esquema: dict) -> bool:
    esperado = _TIPOS.get(esquema.get("type"))
    return valor is not None and esperado is not None and (
        not isinstance(valor, esperado) or (esquema.get("type") in ("integer", "number") and isinstance(valor, bool)))


def _argumento_invalido(nome: str, argumentos) -> str | None:
    _funcao, parametros, obrigatorios, _efeito = interface.FERRAMENTAS[nome]
    if not isinstance(argumentos, dict):
        return _("os argumentos devem ser um objeto")
    for chave in obrigatorios:
        if chave not in argumentos:
            return _("falta o argumento {nome}").format(nome=chave)
    for chave, valor in argumentos.items():
        if chave not in parametros:
            return _("argumento desconhecido: {nome}").format(nome=chave)
        esquema = parametros[chave][1]
        if _tipo_errado(valor, esquema):
            return _("tipo errado no argumento {nome}: esperado {tipo}").format(nome=chave, tipo=esquema["type"])
        if valor is None and chave in obrigatorios:
            return _("falta o argumento {nome}").format(nome=chave)
        if valor is not None and "enum" in esquema and valor not in esquema["enum"]:
            return _("valor inválido em {nome}: use {valores}").format(nome=chave, valores=", ".join(esquema["enum"]))
        if chave == "actions":
            passo = esquema["items"]
            for i, item in enumerate(valor, 1):
                if not isinstance(item, dict) or not isinstance(item.get("number"), int) or isinstance(item.get("number"), bool):
                    return _("passo {n} de actions: precisa de number").format(n=i)
                for campo, dado in item.items():
                    if campo not in passo["properties"]:
                        return _("argumento desconhecido: {nome}").format(nome=f"actions[{i}].{campo}")
                    sub = passo["properties"][campo]
                    if _tipo_errado(dado, sub) or (dado is not None and "enum" in sub and dado not in sub["enum"]):
                        return _("valor inválido em {nome}: use {valores}").format(
                            nome=f"actions[{i}].{campo}", valores=", ".join(sub.get("enum", [sub["type"]])))
    return None


def _chamar(nome, argumentos) -> tuple[str, bool]:
    if not isinstance(nome, str) or nome not in interface.FERRAMENTAS:
        return _("ferramenta desconhecida: {nome}").format(nome=nome), True
    saida = io.StringIO()
    try:
        problema = _argumento_invalido(nome, argumentos)
        if problema:
            return cli.PREFIXO_DE_ERRO + problema, True
        funcao, internos = interface.para_dentro(nome, argumentos)
        if nome == "audit" and os.environ.get("FLOWA_BROWSER_REAL") == "1":  # before starting the engine on the everyday browser
            return cli.PREFIXO_DE_ERRO + _("audit só funciona com o navegador Flowa, não com FLOWA_BROWSER_REAL=1."), True
        with contextlib.redirect_stdout(saida):  # the engine prints notices: stdout belongs to the protocol
            api = _motor()
            if nome == "audit":
                from . import auditoria
                relato = api._sem_segredos(auditoria.auditar(internos["url"], os.environ["BU_CDP_URL"], internos.get("celular", True)))
                return relato, relato.startswith(cli.PREFIXO_DE_ERRO.strip())
            try:
                resultado = getattr(api, funcao)(**internos)
            except (ConnectionError, FileNotFoundError):
                # the daemon fell (browser closed, for example): start it again and try once more
                _garantir_daemon(os.environ.get("FLOWA_BROWSER_REAL") == "1")
                resultado = getattr(api, funcao)(**internos)
        return api._sem_segredos(str(resultado)), False
    except (Exception, SystemExit) as erro:  # the message goes to the agent; SystemExit is how the command fails
        detalhe = str(erro).removeprefix(cli.PREFIXO_DE_ERRO)  # SystemExit from the command already has the prefix
        mensagem = cli.PREFIXO_DE_ERRO + (f"{config.PRAZO_ESTOURADO} ({detalhe})" if isinstance(erro, TimeoutError) else detalhe)
        return (_api._sem_segredos(mensagem) if _api else mensagem), True


def _responder(ident, resultado=None, erro=None) -> None:
    mensagem = {"jsonrpc": "2.0", "id": ident, **({"error": erro} if erro else {"result": resultado})}
    try:
        linha = json.dumps(mensagem, ensure_ascii=False).encode("utf-8", "replace").decode("utf-8")  # half a character does not crash the server
    except (ValueError, RecursionError):  # an id the client nested too deep to send back
        linha = json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}})
    sys.__stdout__.write(linha + "\n")
    sys.__stdout__.flush()


def main() -> int:
    # MCP is UTF-8 with one message per line; Windows would read and write in the local code page and with \r\n
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")  # an invalid byte from the client becomes a JSON error, not a crash
    if hasattr(sys.__stdout__, "reconfigure"):
        sys.__stdout__.reconfigure(encoding="utf-8", newline="\n")
    for linha in sys.stdin:
        if not linha.strip():
            continue
        try:
            pedido = json.loads(linha)
        except (ValueError, RecursionError):  # invalid JSON, a huge number or endless nesting
            _responder(None, erro={"code": -32700, "message": "parse error"})
            continue
        if not isinstance(pedido, dict):
            continue
        metodo, ident = pedido.get("method"), pedido.get("id")
        if ident is None:
            continue  # notification
        parametros = pedido.get("params") or {}
        if not isinstance(parametros, dict):
            _responder(ident, erro={"code": -32602, "message": "params must be an object"})
            continue
        if metodo == "initialize":
            pedida = parametros.get("protocolVersion")
            versao = pedida if pedida in VERSOES_DO_PROTOCOLO else VERSOES_DO_PROTOCOLO[0]
            _responder(ident, {"protocolVersion": versao, "capabilities": {"tools": {}},
                               "serverInfo": {"name": "flowa-browser", "title": "Flowa Browser", "version": config.VERSAO}})
        elif metodo == "tools/list":
            _responder(ident, {"tools": _lista_de_ferramentas()})
        elif metodo == "tools/call":
            texto, falhou = _chamar(parametros.get("name"), parametros.get("arguments") or {})
            _responder(ident, {"content": [{"type": "text", "text": texto}], "structuredContent": {"text": texto},
                               "isError": falhou})
        elif metodo == "ping":
            _responder(ident, {})
        else:
            _responder(ident, erro={"code": -32601, "message": f"method not found: {metodo}"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
