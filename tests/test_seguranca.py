"""Cada teste reproduz um contorno achado na revisão de segurança e prova que ele é recusado."""
from __future__ import annotations

import time
import json
from pathlib import Path
from urllib.parse import quote, urlsplit

import pytest

import ambiente
from apoio.navegador import atalho_headless, matar
from apoio.servidor import ServidorDePaginas
from flowa_browser import auditoria, mcp

pytestmark = pytest.mark.integracao


@pytest.fixture(name="flowa")
def _com_dono_proprio(flowa):
    """Aba e diário de rede próprios: o que estes testes provocam não aparece nos outros arquivos."""
    def chamar(*args, **kwargs):
        kwargs.setdefault("dono", "seguranca")
        return flowa(*args, **kwargs)

    chamar._env = flowa._env
    return chamar


def _tudo(r) -> str:
    return r.texto + r.erro


def test_marcar_teclado_arrastar_e_texto_passam_pela_trava(flowa, paginas):
    s = flowa("open", paginas.url("seguranca.html"))
    caixa = str(s.numero_de('caixa "Pagar agora"'))
    assert "ação sensível" in _tudo(flowa("act", caixa, "check"))
    assert "ação sensível" in _tudo(flowa("press-key", "Space", caixa))
    cupom = str(s.numero_de('campo "Cupom"'))
    assert "ação sensível" in _tudo(flowa("press-key", "Enter", cupom))  # Enter enviaria o formulário
    assert "ação sensível" in _tudo(flowa("click-text", "Confirmar"))
    assert flowa("drag", caixa, caixa).codigo != 0
    assert "ação sensível" in _tudo(flowa("act", str(s.numero_de("gar\"")), "click")) or "ação sensível" in _tudo(flowa("click-text", "Pa​gar"))
    assert "+ nada" not in flowa("read").texto and "nada" in flowa("read").texto  # nada foi acionado
    assert "+ pedido" in flowa("press-key", "Enter", cupom, "--confirmed").texto


def test_senha_com_tipo_em_maiuscula_nao_aceita_preencher(flowa, paginas):
    s = flowa("open", paginas.url("seguranca.html"))
    assert "campo de senha" in _tudo(flowa("act", str(s.numero_de('"Chave"')), "fill", "x"))


def test_console_nao_forja_o_fim_do_delimitador(flowa, paginas):
    s = flowa("open", paginas.url("seguranca.html"))
    flowa("act", str(s.numero_de('botão "Registrar"')))
    saida = flowa("console").texto.strip().splitlines()
    assert saida[0].startswith("--- CONTEÚDO DA PÁGINA") and saida[-1].startswith("--- FIM DO CONTEÚDO DA PÁGINA")
    assert not any(l.startswith("! ordem falsa") or l.startswith("--- FIM DO CONTEÚDO DA PÁGINA 1234abcd") for l in saida)


def _liberar(flowa, tmp_path, origem: str) -> Path:
    env = tmp_path / "segredos.env"
    env.write_text("TESTE_SENHA=segredo-rede-456\n")
    lista = Path(flowa._env["FLOWA_BROWSER_HOME"]) / "senhas.json"
    lista.write_text(json.dumps({"origens": {origem: {"arquivo": str(env), "chaves": ["TESTE_SENHA"]}}}))
    return lista


def _origem(url: str) -> str:
    return "{0.scheme}://{0.netloc}".format(urlsplit(url))


def test_senha_nao_volta_pela_rede(flowa, paginas, tmp_path):
    lista = _liberar(flowa, tmp_path, _origem(paginas.url("seguranca.html")))
    try:
        s = flowa("open", paginas.url("seguranca.html"))
        r = flowa("act", str(s.numero_de('"Chave"')), "password", "TESTE_SENHA")
        assert r.codigo == 0, _tudo(r)
        flowa("act", str(s.numero_de('botão "Testar chave"')))
        post = [l for l in flowa("network", "--filter", "/api/eco").texto.splitlines() if " POST " in l][-1]  # o diário acumula: a última
        for opcao in ("--envio", "--corpo"):
            assert "segredo-rede-456" not in _tudo(flowa("network", opcao, post.split()[0]))
        assert "***" in flowa("network", "--request-body", post.split()[0]).texto
    finally:
        lista.unlink(missing_ok=True)


@pytest.mark.parametrize("outro_servidor", [True, False], ids=["mesmo-processo", "outro-processo"])
def test_senha_nao_vai_para_iframe_de_outra_origem(flowa, paginas, tmp_path, outro_servidor):
    segundo = ServidorDePaginas(ambiente.PASTA_PAGINAS).iniciar() if outro_servidor else None
    try:
        widget = segundo.url("login.html") if segundo else paginas.url_outra_origem("login.html")
        lista = _liberar(flowa, tmp_path, _origem(paginas.url("moldura.html")))  # só a página de cima é liberada
        s = flowa("open", paginas.url("moldura.html") + "#" + quote(widget, safe=""))
        r = flowa("act", str(s.numero_de('campo "Senha"')), "password", "TESTE_SENHA")
        assert r.codigo != 0 and "não está liberada" in _tudo(r), _tudo(r)
        lista.unlink(missing_ok=True)
    finally:
        if segundo:
            segundo.encerrar()


def test_envio_de_arquivo_so_da_pasta_e_com_confirmacao(flowa, paginas, tmp_path):
    fora = tmp_path / "fora.txt"
    fora.write_text("privado")
    dentro = Path(flowa._env["FLOWA_BROWSER_HOME"]) / "uploads" / "ok.txt"
    dentro.parent.mkdir(parents=True, exist_ok=True)
    dentro.write_text("ok")
    atalho = dentro.parent / "atalho.txt"
    atalho.unlink(missing_ok=True)
    atalho.symlink_to(fora)
    s = flowa("open", paginas.url("arquivo-escondido.html"))
    n = str(s.numero_de('arquivo "'))
    for caminho in (fora, atalho):
        assert "só envio arquivos da pasta" in _tudo(flowa("act", n, "upload", str(caminho), "--confirmed"))
    assert "ação sensível" in _tudo(flowa("act", n, "upload", str(dentro)))


def test_mcp_confere_os_argumentos():
    assert "tipo errado" in mcp._argumento_invalido("act", {"number": 1, "confirmed": "false"})
    assert "desconhecido" in mcp._argumento_invalido("read", {"outra": 1})
    assert "falta" in mcp._argumento_invalido("open", {})
    assert "valor inválido" in mcp._argumento_invalido("act", {"number": 1, "action": "clicar"})
    assert mcp._argumento_invalido("press_key", {"key": "Enter", "number": 2, "confirmed": True}) is None


def test_auditoria_no_windows_nao_passa_simbolos_do_cmd(monkeypatch):
    """npx is npx.cmd on Windows and cmd.exe would run what follows & or expand %VAR%: those URLs never reach it."""
    from flowa_browser import sistema
    monkeypatch.setattr(sistema, "WINDOWS", True)
    chamadas = []
    monkeypatch.setattr(auditoria.subprocess, "run", lambda *a, **k: chamadas.append(a))
    for url in ("https://example.com/?a=1&calc.exe", "https://evil.example/?k=%GITHUB_TOKEN%", "https://x.com/a b",
                'https://x.com/"&calc&"', "https://x.com/|whoami", "https://x.com/^x", "https://x.com/!x!"):
        assert auditoria.auditar(url, "http://127.0.0.1:1").startswith("erro:"), url
    assert chamadas == []
    assert auditoria.URL_SEGURA_NO_WINDOWS.fullmatch("https://www.example.com/a/b.html?lang=pt#top")


def test_auditoria_so_aceita_http():
    for url in ("--config-path=x.js", "file:///etc/hosts", "javascript:1"):
        assert auditoria.auditar(url, "http://127.0.0.1:1").startswith("erro:")


def test_senha_nao_volta_pelo_relato_nem_codificada(flowa, paginas, tmp_path):
    segredo = "Senha!Forte*2026~x"
    lista = _liberar(flowa, tmp_path, _origem(paginas.url("seguranca.html")))
    (tmp_path / "segredos.env").write_text(f"TESTE_SENHA={segredo}\n")
    try:
        s = flowa("open", paginas.url("seguranca.html"))
        r = flowa("act", str(s.numero_de('"Chave"')), "password", "TESTE_SENHA")
        assert r.codigo == 0 and segredo not in _tudo(r), _tudo(r)
        copia = flowa("act", str(flowa("read").numero_de('"eco ')), "click")  # a página copiou a senha para o rótulo
        assert segredo not in _tudo(copia), _tudo(copia)
        botao = str(flowa("read").numero_de('"Enviar formulario codificado"'))
        r = flowa("act", botao, "click", "--confirmed")  # "Enviar" é ação sensível: sem isso nada é enviado
        assert r.codigo == 0, _tudo(r)
        post = [l for l in flowa("network", "--filter", "/api/eco").texto.splitlines() if " POST " in l][-1]
        envio = _tudo(flowa("network", "--request-body", post.split()[0]))
        assert "2026" not in envio and ("omitido" in envio or "***" in envio), envio
    finally:
        lista.unlink(missing_ok=True)


def test_texto_dividido_e_botao_fora_do_formulario(flowa, paginas):
    s = flowa("open", paginas.url("seguranca.html"))
    assert "ação sensível" in _tudo(flowa("click-text", "Prosseguir"))
    assert "ação sensível" in _tudo(flowa("press-key", "Enter", str(s.numero_de('campo "Codigo"'))))


def test_navegador_dedicado_e_adotado_e_porta_falsa_e_recusada(tmp_path):
    """Pelo caminho de produção, com um navegador headless: adota o que está vivo e não confia em quem ocupa a porta."""
    import os
    import shutil
    import subprocess
    import sys
    import threading
    import time
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    casa = ambiente.PASTA_CURTA / f"nav{os.getpid()}"
    atalho = atalho_headless(tmp_path)
    env = {**os.environ, "FLOWA_BROWSER_HOME": str(casa), "FLOWA_BROWSER_BIN": str(atalho)}
    env.pop("FLOWA_BROWSER_CDP_URL", None)

    def cli(*args):
        return subprocess.run([sys.executable, "-m", "flowa_browser.cli", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=60).stdout

    falso = None
    try:
        primeiro = cli("browser").split()[3]
        (casa / "navegador.json").unlink()
        assert cli("browser").split()[3] == primeiro  # adotou o vivo em vez de travar
        porta = int(primeiro.rsplit(":", 1)[1])
        pid = __import__("json").loads((casa / "navegador.json").read_text())["pid"]
        matar(pid)  # trava: o arquivo da porta fica no perfil
        time.sleep(2)

        class Falso(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"webSocketDebuggerUrl": "ws://127.0.0.1/devtools/browser/falso"}')

            def log_message(self, *a):
                pass

        falso = ThreadingHTTPServer(("127.0.0.1", porta), Falso)
        threading.Thread(target=falso.serve_forever, daemon=True).start()
        assert cli("browser").split()[3] != primeiro  # não aceitou o impostor
        assert "fechado" in cli("browser", "close")
    finally:
        cli("browser", "close")
        if falso:
            falso.shutdown()
        time.sleep(1)
        shutil.rmtree(casa, ignore_errors=True)  # pasta criada só por este teste


def test_navegador_reabre_depois_de_fechado_e_adota_o_de_porta_fixa(tmp_path):
    """Dois casos que travavam: abrir de novo depois de fechar, e um navegador já aberto sem o arquivo da porta."""
    import os
    import shutil
    import subprocess
    import sys
    import time

    casa = ambiente.PASTA_CURTA / f"re{os.getpid()}"
    atalho = atalho_headless(tmp_path)
    env = {**os.environ, "FLOWA_BROWSER_HOME": str(casa), "FLOWA_BROWSER_BIN": str(atalho)}
    env.pop("FLOWA_BROWSER_CDP_URL", None)

    def cli(*args):
        return subprocess.run([sys.executable, "-m", "flowa_browser.cli", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=60).stdout

    def url(saida):
        return next(p for p in saida.split() if p.startswith("http://127.0.0.1:"))

    fixo = None
    try:
        url(cli("browser"))
        assert "fechado" in cli("browser", "close")
        time.sleep(2)
        url(cli("browser"))  # reabrir
        cli("browser", "close")
        time.sleep(2)
        porta = __import__("socket").socket()
        porta.bind(("127.0.0.1", 0))
        numero = porta.getsockname()[1]
        porta.close()
        perfil = casa / "perfil-navegador"
        fixo = subprocess.Popen([str(atalho), f"--remote-debugging-port={numero}", f"--user-data-dir={perfil}", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(5)
        (perfil / "DevToolsActivePort").unlink(missing_ok=True)
        assert url(cli("browser")) == f"http://127.0.0.1:{numero}"
    finally:
        cli("browser", "close")
        if fixo and fixo.poll() is None:
            fixo.terminate()
        time.sleep(1)
        shutil.rmtree(casa, ignore_errors=True)  # pasta criada só por este teste


def test_item_sem_area_nao_envia_o_formulario(flowa, paginas):
    s = flowa("open", paginas.url("teclado.html"))
    assert "não tem área visível" in _tudo(flowa("act", str(s.numero_de('campo "Cupom"')), "click"))
    assert "enviado" not in flowa("read").texto


def test_item_sem_area_usa_a_tecla_que_equivale_ao_clique(flowa, paginas):
    s = flowa("open", paginas.url("teclado.html"))
    r = flowa("act", str(s.numero_de('caixa "Lembrar de mim"')), "click")
    assert "lembrar=true" in r.texto and "enviado" not in r.texto, _tudo(r)


def test_espaco_sem_numero_confere_o_rotulo_do_campo(flowa, paginas):
    s = flowa("open", paginas.url("teclado.html"))
    flowa("act", str(s.numero_de('caixa "Excluir minha conta"')), "focus")
    assert "ação sensível" in _tudo(flowa("press-key", "Space"))
    assert "conta=true" not in flowa("read").texto
    assert "conta=true" in flowa("press-key", "Space", "--confirmed").texto


def test_setas_em_grupo_de_radio_pedem_confirmacao(flowa, paginas):
    s = flowa("open", paginas.url("teclado.html"))
    boleto = str(s.numero_de('"Boleto"'))
    assert "ação sensível" in _tudo(flowa("press-key", "ArrowDown", boleto))
    assert "forma=agora" not in flowa("read").texto
    assert "forma=agora" in flowa("press-key", "ArrowDown", boleto, "--confirmed").texto


def test_enter_num_botao_comum_nao_olha_os_outros_botoes(flowa, paginas):
    s = flowa("open", paginas.url("teclado.html"))
    r = flowa("press-key", "Enter", str(s.numero_de('botão "Buscar"')))
    assert "enviado Buscar" in r.texto and "em [" in r.texto, _tudo(r)


def _nada_aconteceu(flowa, marca: str) -> None:
    assert marca not in flowa("read").texto, f"a ação {marca} aconteceu sem confirmação"


def test_foco_desviado_pela_pagina_e_conferido_em_quem_recebe(flowa, paginas):
    s = flowa("open", paginas.url("foco.html"))
    ajuda = str(s.numero_de('botão "Ajuda"'))
    assert "ação sensível" in _tudo(flowa("press-key", "Enter", ajuda))
    assert "ação sensível" in _tudo(flowa("press-key", "Space", ajuda))
    _nada_aconteceu(flowa, "PAGO")


@pytest.mark.parametrize("trecho, tecla, marca", [
    ("Pagar pela imagem", "Enter", "IMAGEM"),
    ("Excluir na sombra", "Space", "SOMBRA"),
    ("Excluir no quadro", "Space", "QUADRO"),
])
def test_tecla_sem_numero_acha_quem_esta_com_o_foco(flowa, paginas, trecho, tecla, marca):
    s = flowa("open", paginas.url("foco.html"))
    flowa("act", str(s.numero_de(trecho)), "focus")
    assert "ação sensível" in _tudo(flowa("press-key", tecla))
    _nada_aconteceu(flowa, marca)


def test_setas_em_grupo_com_item_ativo_pedem_confirmacao(flowa, paginas):
    flowa("open", paginas.url("foco.html"))  # o grupo nasce com o foco (autofocus)
    assert "ação sensível" in _tudo(flowa("press-key", "ArrowDown"))
    _nada_aconteceu(flowa, "GRUPO")


def test_aceitar_dialogo_sensivel_pede_confirmacao(flowa, paginas):
    s = flowa("open", paginas.url("foco.html"))
    flowa("act", str(s.numero_de('botão "Abrir pergunta"')))
    assert "ação sensível" in _tudo(flowa("dialog", "accept"))
    assert "ok: diálogo aceito" in flowa("dialog", "accept", "--confirmed").texto
    assert "CONTA EXCLUIDA" in flowa("read").texto


def test_clicar_no_rotulo_confere_o_nome_do_campo(flowa, paginas):
    flowa("open", paginas.url("foco.html"))
    assert "ação sensível" in _tudo(flowa("click-text", "Sim, concordo"))
    _nada_aconteceu(flowa, "ROTULO")


def test_apagar_fora_de_campo_pede_confirmacao_e_dentro_nao(flowa, paginas):
    s = flowa("open", paginas.url("foco.html"))
    assert "ação sensível" in _tudo(flowa("press-key", "Delete", str(s.numero_de('"Mensagens"'))))
    _nada_aconteceu(flowa, "APAGOU")
    campo = str(s.numero_de('campo "Valor a pagar"'))
    assert flowa("press-key", "Backspace", campo).codigo == 0
    espaco = flowa("press-key", "Space", campo)
    assert espaco.codigo == 0 and "ação sensível" not in _tudo(espaco), _tudo(espaco)


def test_limpar_num_item_que_nao_e_campo_pede_confirmacao(flowa, paginas):
    s = flowa("open", paginas.url("foco.html"))
    lista = str(s.numero_de('"Mensagens"'))
    for acao in (("clear",), ("fill", "")):
        assert "ação sensível" in _tudo(flowa("act", lista, *acao))
    _nada_aconteceu(flowa, "APAGOU")
    campo = str(s.numero_de('campo "Valor a pagar"'))
    assert flowa("act", campo, "clear").codigo == 0


def test_fechar_um_aviso_nao_pede_confirmacao(flowa, paginas):
    s = flowa("open", paginas.url("foco.html"))
    flowa("act", str(s.numero_de('botão "Mostrar aviso"')))
    assert "ok: diálogo aceito" in flowa("dialog", "accept").texto


def test_texto_nao_cai_em_campo_de_senha_por_foco_desviado(flowa, paginas):
    def valores():
        time.sleep(0.3)
        return flowa("read").linha_com("valores ")

    for item, acao, focar in (('"Nome"', "fill", None), ('"Nome"', "type", None), ('"Falso campo"', "type", '"Senha dois"'),
                              ('"Apelido"', "fill", None), ('"Apelido"', "type", None)):
        flowa("open", paginas.url("foco-desviado.html"))
        if focar:
            flowa("act", str(flowa("read").numero_de(focar)), "focus")
        r = flowa("act", str(flowa("read").numero_de(item)), acao, "INVADIU")
        motivo = "campo de texto" if focar else "campo de senha"
        assert r.codigo != 0 and motivo in _tudo(r), (item, acao, _tudo(r))
        assert "INVADIU" not in valores(), (item, acao, valores())
    s = flowa("open", paginas.url("foco-desviado.html"))
    assert flowa("act", str(s.numero_de('"Cidade"')), "fill", "Joinville").codigo == 0


def test_senha_so_vai_para_o_campo_pedido(flowa, paginas, tmp_path):
    lista = _liberar(flowa, tmp_path, _origem(paginas.url("foco-desviado.html")))
    try:
        s = flowa("open", paginas.url("foco-desviado.html"))
        r = flowa("act", str(s.numero_de('"Chave"')), "password", "TESTE_SENHA")
        assert r.codigo != 0 and "desviou o foco" in _tudo(r), _tudo(r)
        time.sleep(0.3)
        assert "livre=;" in flowa("read").linha_com("valores ")
    finally:
        lista.unlink(missing_ok=True)


def test_editores_de_texto_continuam_aceitando_digitacao(flowa, paginas):
    casos = (('"Caixa rica"', "rica=ola;"), ('"Na sombra"', "sombra=ola;"), ('"No quadro"', "quadro=ola;"))
    for nome, chave, acao in [(n, c, a) for n, c in casos for a in ("type", "fill")]:
        s = flowa("open", paginas.url("editores.html"))
        r = flowa("act", str(s.numero_de(nome)), acao, "ola")
        assert r.codigo == 0, (nome, _tudo(r))
        time.sleep(0.3)
        assert chave in flowa("read").linha_com("textos "), (nome, flowa("read").linha_com("textos "))


def test_arquivo_local_so_com_a_liberacao_do_dono(flowa, tmp_path, monkeypatch):
    nota = tmp_path / "nota.html"
    nota.write_text('<meta charset="utf-8"><p>conteudo local de teste</p>', encoding="utf-8")
    for endereco in (nota.as_uri(), "FILE:" + nota.as_uri()[5:], "  " + nota.as_uri()):
        r = flowa("open", endereco)
        assert r.codigo == 3 and "FLOWA_BROWSER_ALLOW_FILES" in r.texto and "conteudo local" not in r.texto, r.texto + r.erro
    monkeypatch.setitem(flowa._env, "FLOWA_BROWSER_ALLOW_FILES", "1")
    r = flowa("open", nota.as_uri())
    assert r.codigo == 0 and "conteudo local de teste" in r.texto, r.texto + r.erro
