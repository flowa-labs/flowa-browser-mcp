"""Every text marked with _() in the code has a translation in English and in Spanish, with the same placeholders."""
from __future__ import annotations

import ast
import re
import string

import ambiente
from flowa_browser.i18n import en, es

PASTA = ambiente.RAIZ / "flowa_browser"


def textos_marcados() -> dict[str, str]:
    """Portuguese text -> file:line of each _("...") call in the package."""
    achados = {}
    for arquivo in sorted(PASTA.rglob("*.py")):
        if "i18n" in arquivo.parts:
            continue
        for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
            if isinstance(no, ast.Call) and isinstance(no.func, ast.Name) and no.func.id == "_" and no.args \
                    and isinstance(no.args[0], ast.Constant) and isinstance(no.args[0].value, str):
                achados.setdefault(no.args[0].value, f"{arquivo.name}:{no.lineno}")
    return achados


def _campos(texto: str) -> set[str]:
    return {nome for _, nome, _, _ in string.Formatter().parse(texto) if nome}


def test_todo_texto_tem_traducao_com_os_mesmos_campos():
    marcados = textos_marcados()
    assert marcados, "nenhum _() encontrado"
    for catalogo in (en.TEXTOS, es.TEXTOS):
        faltam = [f"{onde}: {texto[:60]!r}" for texto, onde in marcados.items() if not catalogo.get(texto)]
        assert not faltam, f"{catalogo is en.TEXTOS and 'en' or 'es'}: {len(faltam)} sem tradução\n" + "\n".join(faltam[:20])
        diferentes = [texto[:60] for texto in marcados if catalogo.get(texto) and _campos(catalogo[texto]) != _campos(texto)]
        assert not diferentes, f"campos {{...}} diferentes: {diferentes[:10]}"


def test_catalogo_nao_guarda_texto_que_saiu_do_codigo():
    marcados = textos_marcados()
    for catalogo in (en.TEXTOS, es.TEXTOS):
        sobras = [texto[:60] for texto in catalogo if texto not in marcados]
        assert not sobras, f"traduções sem uso: {sobras[:10]}"


def test_idioma_desconhecido_cai_no_ingles_e_avisa():
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-c", "from flowa_browser import idioma; print(idioma.IDIOMA)"], capture_output=True,
                       text=True, encoding="utf-8", cwd=ambiente.RAIZ, env={**__import__("os").environ, "FLOWA_BROWSER_LANG": "xx"})
    assert r.stdout.strip() == "en" and "FLOWA_BROWSER_LANG" in r.stderr
    for pedido, esperado in (("pt-BR", "pt"), ("es_ES", "es"), ("", "en"), ("EN", "en")):
        r = subprocess.run([sys.executable, "-c", "from flowa_browser import idioma; print(idioma.IDIOMA)"], capture_output=True,
                           text=True, encoding="utf-8", cwd=ambiente.RAIZ, env={**__import__("os").environ, "FLOWA_BROWSER_LANG": pedido})
        assert r.stdout.strip() == esperado, (pedido, r.stdout, r.stderr)
    assert re.match(r"^[a-z]{2}$", esperado)


def test_leitura_e_erro_no_idioma_escolhido(flowa, paginas, monkeypatch):
    esperado = {"en": ("PAGE CONTENT", "button", "error:"), "es": ("CONTENIDO DE LA PÁGINA", "botón", "error:"),
                "pt": ("CONTEÚDO DA PÁGINA", "botão", "erro:")}
    for idioma, (marcador, papel, erro) in esperado.items():
        monkeypatch.setitem(flowa._env, "FLOWA_BROWSER_LANG", idioma)
        leitura = flowa("open", paginas.url("formulario.html"), "--mode", "items")
        assert leitura.codigo == 0 and marcador in leitura.texto and papel in leitura.texto, (idioma, leitura.texto[:400])
        falha = flowa("act", "999")
        assert falha.codigo == 3 and falha.texto.startswith(erro), (idioma, falha.texto)


def test_modo_script_com_os_nomes_em_ingles(flowa, paginas, monkeypatch):
    monkeypatch.setitem(flowa._env, "FLOWA_BROWSER_LANG", "en")
    script = f"""
page = browser.open({paginas.url("formulario.html")!r}, mode="items")
number = lambda part: int(next(l for l in page.splitlines() if part in l).split("]")[0].lstrip("#[ "))
browser.act(number('field "Nome"'), "fill", "Script")
print(browser.act(number('button "Salvar"')))
print(sorted(dir(browser))[:3])
"""
    r = flowa(script=script)
    assert r.codigo == 0 and "+ Salvo: Script" in r.texto, r.texto + r.erro
    erro = flowa(script='browser.act(1, "clicar")')
    assert erro.codigo != 0 and "click, fill" in erro.erro, erro.erro


def test_palavras_sensiveis_valem_nos_tres_idiomas_ao_mesmo_tempo(monkeypatch, tmp_path):
    """The page can be in one language and the messages in another: the check never depends on FLOWA_BROWSER_LANG."""
    import importlib
    monkeypatch.setenv("BH_HOME", str(tmp_path))
    monkeypatch.setenv("BH_AGENT_WORKSPACE", str(tmp_path))
    api = importlib.import_module("flowa_browser.api")
    sensiveis = ["Pagar agora", "Excluir conta", "Enviar", "Finalizar compra", "Assinar contrato",
                 "Pay now", "Place order", "Delete account", "Submit", "Checkout",
                 "Pagar ahora", "Realizar pedido", "Eliminar cuenta", "Borrar", "Envía", "Confirmar pedido", "Firmar",
                 "Tramitar pedido", "Darse de baja", "Transfiere", "Pedir ahora", "Suscríbete", "Contratar", "Elimine",
                 "Dar de baja", "Firme aquí"]
    livres = ["Ver detalhes", "Next", "Siguiente", "Buscar", "Search", "Pesquisar", "Ver carrito", "Iniciar sesión", "Cancelar"]
    for nome in sensiveis:
        assert api._nome_sensivel(nome), nome
    for nome in livres:
        assert not api._nome_sensivel(nome), nome
