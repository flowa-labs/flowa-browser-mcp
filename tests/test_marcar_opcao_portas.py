"""As três portas de marcar_opcao (função, comando e MCP) têm os mesmos argumentos. Sem navegador."""
from __future__ import annotations

import ast

import ambiente
from flowa_browser import cli, interface


def _parametros_da_funcao() -> list[str]:
    arvore = ast.parse((ambiente.RAIZ / "flowa_browser" / "api.py").read_text(encoding="utf-8"))
    funcao = next(n for n in arvore.body if isinstance(n, ast.FunctionDef) and n.name == "marcar_opcao")
    return [a.arg for a in funcao.args.args]


def test_ferramenta_mcp_tem_os_argumentos_da_funcao():
    funcao, parametros, obrigatorios, _efeito = interface.FERRAMENTAS["choose_option"]
    assert funcao == "marcar_opcao"
    assert [interno for interno, _esquema in parametros.values()] == _parametros_da_funcao() == ["pergunta", "resposta", "confirmado"]
    assert obrigatorios == ["question", "answer"]


def test_comando_chama_a_funcao_com_os_argumentos():
    assert "marcar_opcao(pergunta='Do you agree?', resposta='No'))" in cli.script_do_verbo(["choose-option", "Do you agree?", "No"])
    com_ok = cli.script_do_verbo(["choose-option", "Pay?", "Pay now", "--confirmed"])
    assert "marcar_opcao(pergunta='Pay?', resposta='Pay now', confirmado=True)" in com_ok
