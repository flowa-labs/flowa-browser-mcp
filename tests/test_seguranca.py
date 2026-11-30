"""Cada teste reproduz um contorno achado na revisão de segurança e prova que ele é recusado."""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote, urlsplit

import pytest

import ambiente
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
    s = flowa("abrir", paginas.url("seguranca.html"))
    caixa = str(s.numero_de('caixa "Pagar agora"'))
    assert "ação sensível" in _tudo(flowa("agir", caixa, "marcar"))
    assert "ação sensível" in _tudo(flowa("tecla", "Space", caixa))
    cupom = str(s.numero_de('campo "Cupom"'))
    assert "ação sensível" in _tudo(flowa("tecla", "Enter", cupom))  # Enter enviaria o formulário
    assert "ação sensível" in _tudo(flowa("clicar-texto", "Confirmar"))
    assert flowa("arrastar", caixa, caixa).codigo != 0
    assert "ação sensível" in _tudo(flowa("agir", str(s.numero_de("gar\"")), "clicar")) or "ação sensível" in _tudo(flowa("clicar-texto", "Pa​gar"))
    assert "+ nada" not in flowa("ler").texto and "nada" in flowa("ler").texto  # nada foi acionado
    assert "+ pedido" in flowa("tecla", "Enter", cupom, "--confirmado").texto


def test_senha_com_tipo_em_maiuscula_nao_aceita_preencher(flowa, paginas):
    s = flowa("abrir", paginas.url("seguranca.html"))
    assert "campo de senha" in _tudo(flowa("agir", str(s.numero_de('"Chave"')), "preencher", "x"))


def test_console_nao_forja_o_fim_do_delimitador(flowa, paginas):
    s = flowa("abrir", paginas.url("seguranca.html"))
    flowa("agir", str(s.numero_de('botão "Registrar"')))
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
        s = flowa("abrir", paginas.url("seguranca.html"))
        r = flowa("agir", str(s.numero_de('"Chave"')), "senha", "TESTE_SENHA")
        assert r.codigo == 0, _tudo(r)
        flowa("agir", str(s.numero_de('botão "Testar chave"')))
        post = [l for l in flowa("rede", "--filtro", "/api/eco").texto.splitlines() if " POST " in l][-1]  # o diário acumula: a última
        for opcao in ("--envio", "--corpo"):
            assert "segredo-rede-456" not in _tudo(flowa("rede", opcao, post.split()[0]))
        assert "***" in flowa("rede", "--envio", post.split()[0]).texto
    finally:
        lista.unlink(missing_ok=True)


@pytest.mark.parametrize("outro_servidor", [True, False], ids=["mesmo-processo", "outro-processo"])
def test_senha_nao_vai_para_iframe_de_outra_origem(flowa, paginas, tmp_path, outro_servidor):
    segundo = ServidorDePaginas(ambiente.PASTA_PAGINAS).iniciar() if outro_servidor else None
    try:
        widget = segundo.url("login.html") if segundo else paginas.url_outra_origem("login.html")
        lista = _liberar(flowa, tmp_path, _origem(paginas.url("moldura.html")))  # só a página de cima é liberada
        s = flowa("abrir", paginas.url("moldura.html") + "#" + quote(widget, safe=""))
        r = flowa("agir", str(s.numero_de('campo "Senha"')), "senha", "TESTE_SENHA")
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
    s = flowa("abrir", paginas.url("arquivo-escondido.html"))
    n = str(s.numero_de('arquivo "'))
    for caminho in (fora, atalho):
        assert "só envio arquivos da pasta" in _tudo(flowa("agir", n, "arquivo", str(caminho), "--confirmado"))
    assert "ação sensível" in _tudo(flowa("agir", n, "arquivo", str(dentro)))


def test_mcp_confere_os_argumentos():
    assert "tipo errado" in mcp._argumento_invalido("agir", {"numero": 1, "confirmado": "false"})
    assert "desconhecido" in mcp._argumento_invalido("ler", {"outra": 1})
    assert "falta" in mcp._argumento_invalido("abrir", {})
    assert mcp._argumento_invalido("tecla", {"nome": "Enter", "numero": 2, "confirmado": True}) is None


def test_auditoria_so_aceita_http():
    for url in ("--config-path=x.js", "file:///etc/hosts", "javascript:1"):
        assert auditoria.auditar(url, "http://127.0.0.1:1").startswith("erro:")


def test_senha_nao_volta_pelo_relato_nem_codificada(flowa, paginas, tmp_path):
    segredo = "Senha!Forte*2026~x"
    lista = _liberar(flowa, tmp_path, _origem(paginas.url("seguranca.html")))
    (tmp_path / "segredos.env").write_text(f"TESTE_SENHA={segredo}\n")
    try:
        s = flowa("abrir", paginas.url("seguranca.html"))
        r = flowa("agir", str(s.numero_de('"Chave"')), "senha", "TESTE_SENHA")
        assert r.codigo == 0 and segredo not in _tudo(r), _tudo(r)
        copia = flowa("agir", str(flowa("ler").numero_de('"eco ')), "clicar")  # a página copiou a senha para o rótulo
        assert segredo not in _tudo(copia), _tudo(copia)
        flowa("agir", str(flowa("ler").numero_de('"Enviar formulario codificado"')), "clicar")
        post = [l for l in flowa("rede", "--filtro", "/api/eco").texto.splitlines() if " POST " in l][-1]
        envio = _tudo(flowa("rede", "--envio", post.split()[0]))
        assert "2026" not in envio, envio
    finally:
        lista.unlink(missing_ok=True)


def test_texto_dividido_e_botao_fora_do_formulario(flowa, paginas):
    s = flowa("abrir", paginas.url("seguranca.html"))
    assert "ação sensível" in _tudo(flowa("clicar-texto", "Prosseguir"))
    assert "ação sensível" in _tudo(flowa("tecla", "Enter", str(s.numero_de('campo "Codigo"'))))


def test_navegador_dedicado_e_adotado_e_porta_falsa_e_recusada(tmp_path):
    """Pelo caminho de produção, com um navegador headless: adota o que está vivo e não confia em quem ocupa a porta."""
    import os
    import shutil
    import signal
    import subprocess
    import sys
    import threading
    import time
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    casa = ambiente.PASTA_CURTA / f"nav{os.getpid()}"
    atalho = tmp_path / "navegador.sh"
    atalho.write_text(f'#!/bin/sh\nexec "{ambiente.NAVEGADOR_BIN}" --headless=new "$@"\n')
    atalho.chmod(0o755)
    env = {**os.environ, "FLOWA_BROWSER_HOME": str(casa), "FLOWA_BROWSER_BIN": str(atalho)}
    env.pop("FLOWA_BROWSER_CDP_URL", None)

    def cli(*args):
        return subprocess.run([sys.executable, "-m", "flowa_browser.cli", *args], capture_output=True, text=True, env=env, timeout=60).stdout

    falso = None
    try:
        primeiro = cli("navegador").split()[3]
        (casa / "navegador.json").unlink()
        assert cli("navegador").split()[3] == primeiro  # adotou o vivo em vez de travar
        porta = int(primeiro.rsplit(":", 1)[1])
        pid = __import__("json").loads((casa / "navegador.json").read_text())["pid"]
        os.kill(pid, signal.SIGKILL)  # trava: o arquivo da porta fica no perfil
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
        assert cli("navegador").split()[3] != primeiro  # não aceitou o impostor
        assert "fechado" in cli("navegador", "fechar")
    finally:
        cli("navegador", "fechar")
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
    atalho = tmp_path / "navegador.sh"
    atalho.write_text(f'#!/bin/sh\nexec "{ambiente.NAVEGADOR_BIN}" --headless=new "$@"\n')
    atalho.chmod(0o755)
    env = {**os.environ, "FLOWA_BROWSER_HOME": str(casa), "FLOWA_BROWSER_BIN": str(atalho)}
    env.pop("FLOWA_BROWSER_CDP_URL", None)

    def cli(*args):
        return subprocess.run([sys.executable, "-m", "flowa_browser.cli", *args], capture_output=True, text=True, env=env, timeout=60).stdout

    def url(saida):
        return next(p for p in saida.split() if p.startswith("http://127.0.0.1:"))

    fixo = None
    try:
        url(cli("navegador"))
        assert "fechado" in cli("navegador", "fechar")
        time.sleep(2)
        url(cli("navegador"))  # reabrir
        cli("navegador", "fechar")
        time.sleep(2)
        porta = __import__("socket").socket()
        porta.bind(("127.0.0.1", 0))
        numero = porta.getsockname()[1]
        porta.close()
        perfil = casa / ("perfil-chrome" if "flowa_browser" == "ultra" else "perfil-navegador")
        fixo = subprocess.Popen([str(atalho), f"--remote-debugging-port={numero}", f"--user-data-dir={perfil}", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(5)
        (perfil / "DevToolsActivePort").unlink(missing_ok=True)
        assert url(cli("navegador")) == f"http://127.0.0.1:{numero}"
    finally:
        cli("navegador", "fechar")
        if fixo and fixo.poll() is None:
            fixo.terminate()
        time.sleep(1)
        shutil.rmtree(casa, ignore_errors=True)  # pasta criada só por este teste
