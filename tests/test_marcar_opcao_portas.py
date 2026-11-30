"""As três portas de marcar_opcao (função, comando e MCP) têm os mesmos argumentos. Sem navegador."""
from __future__ import annotations

import ast

import ambiente
from flowa_browser import cli, mcp


def _parametros_da_funcao() -> list[str]:
    arvore = ast.parse((ambiente.RAIZ / "flowa_browser" / "api.py").read_text(encoding="utf-8"))
    funcao = next(n for n in arvore.body if isinstance(n, ast.FunctionDef) and n.name == "marcar_opcao")
    return [a.arg for a in funcao.args.args]


def test_ferramenta_mcp_tem_os_argumentos_da_funcao():
    _, propriedades, obrigatorias = mcp.FERRAMENTAS["marcar_opcao"]
    assert list(propriedades) == _parametros_da_funcao() == ["pergunta", "resposta", "confirmado"]
    assert obrigatorias == ["pergunta", "resposta"]


def test_comando_chama_a_funcao_com_os_argumentos():
    assert "marcar_opcao('Do you agree?', 'No', confirmado=False)" in cli.script_do_verbo(["marcar-opcao", "Do you agree?", "No"])
    com_ok = cli.script_do_verbo(["marcar-opcao", "Pay?", "Pay now", "--confirmado"])
    assert "marcar_opcao('Pay?', 'Pay now', confirmado=True)" in com_ok
