"""Marcações das ferramentas do servidor MCP e prazo das chamadas ao navegador. Sem navegador."""
from __future__ import annotations

import importlib
import io
import json
import os
import subprocess
import sys
import time

import pytest

import ambiente  # (põe o projeto no caminho de importação)
from flowa_browser import config, interface, mcp
from flowa_browser import sistema

SO_LEITURA = {"read", "console", "performance", "styles"}


def test_toda_ferramenta_tem_titulo_e_marcacao():
    lista = mcp._lista_de_ferramentas()
    assert [f["name"] for f in lista] == list(interface.FERRAMENTAS)
    for f in lista:
        assert f["title"] == f["annotations"]["title"] != ""
        assert f["description"] and f["outputSchema"]["properties"]["text"]["description"]
        sem_descricao = [p for p, e in f["inputSchema"]["properties"].items() if not e.get("description")]
        assert not sem_descricao, (f["name"], sem_descricao)
        assert not (f["annotations"]["readOnlyHint"] and f["annotations"]["destructiveHint"])


def test_so_quem_nao_mexe_em_nada_e_so_leitura():
    marcadas = {f["name"] for f in mcp._lista_de_ferramentas() if f["annotations"]["readOnlyHint"]}
    assert marcadas == SO_LEITURA


def test_quem_pede_confirmacao_e_marcada_como_destrutiva():
    for f in mcp._lista_de_ferramentas():
        if "confirmed" in f["inputSchema"]["properties"]:
            assert f["annotations"]["destructiveHint"], f["name"]


def _importar_api(monkeypatch, tmp_path):
    monkeypatch.setenv("BH_HOME", str(tmp_path))  # o motor não pode ler nada da máquina ao ser importado
    monkeypatch.setenv("BH_AGENT_WORKSPACE", str(tmp_path))
    return importlib.import_module("flowa_browser.api")


def test_corpo_de_chamada_esconde_campos_sigilosos(monkeypatch, tmp_path):
    api = _importar_api(monkeypatch, tmp_path)
    casos = {
        "email=a%40b.com&password=segredo1&lang=pt": "email=a%40b.com&password=***&lang=pt",
        "user%5Bpassword%5D=segredo1&pw=x&psw=y&pass=z": "user%5Bpassword%5D=***&pw=***&psw=***&pass=***",
        "card%5Bnumber%5D=4242&card%5Bcvc%5D=123&SAMLResponse=PHNhbWw%2B": "card%5Bnumber%5D=***&card%5Bcvc%5D=***&SAMLResponse=***",
        '{"user":"ana","pass":"segredo1","auth":"Basic abc","pin":{"cvv":123}}': '{"user":"ana","pass":"***","auth":"***","pin":{"cvv":"***"}}',
        '{"card":{"number":"4242","brand":"x"},"userPass":"s","sessionId":"abc"}': '{"card":{"number":"***","brand":"x"},"userPass":"***","sessionId":"***"}',
        '{"tokens":{"access":"a","refresh":"r"},"max_tokens":100,"ok":true}': '{"tokens":{"access":"***","refresh":"***"},"max_tokens":100,"ok":true}',
        '{"access_token":"abc","user":{"avatar":"https://cdn.x.com/a.png?v=2","saldo":1200},"permissoes":["a","b"]}':
            '{"access_token":"***","user":{"avatar":"https://cdn.x.com/a.png?v=2","saldo":1200},"permissoes":["a","b"]}',
        ")]}',\n[{\"senha\":\"s\"}]": ")]}',[{\"senha\":\"***\"}]",
        '{"a":1}\n{"token":"abc"}': '{"a":1}\n{"token":"***"}',
        '--x\r\nContent-Disposition: form-data; name="client_secret"\r\n\r\nsegredo1\r\n--x\r\nContent-Disposition: form-data; name="lang"\r\n\r\npt\r\n--x--':
            '--x\r\nContent-Disposition: form-data; name="client_secret"\r\n\r\n***\r\n--x\r\nContent-Disposition: form-data; name="lang"\r\n\r\npt\r\n--x--',
    }
    for entrada, esperado in casos.items():
        assert api._mascarar_corpo(entrada) == esperado
    intactos = ('{"pedido": 7}', '{"zipcode":"12345","passenger":"ana","token_count":5,"produto":"x"}', "q=senha&pagina=2",
                "texto livre", '<input name="password">\n\n<script>var a=1</script>', "e&&t.token=e.x,t.y=1,f(t),e)return t}",
                "e&&t.token=e.x;t.y=1", '{"next":"https://x/cb?a=1","items":[1,2,3]}')
    for intacto in intactos:
        assert api._mascarar_corpo(intacto) == intacto


def test_corpo_grande_ou_hostil_nao_trava(monkeypatch, tmp_path):
    api = _importar_api(monkeypatch, tmp_path)
    corpos = ('{"eventos":[' + ",".join('"{\\"id\\":0,\\"v\\":\\"x\\"}"' for _ in range(20000)) + "]}",
              '<input name="a" value="b">' * 20000, 'name="' * 60000, '"a\\' * 60000, "[" * 100000,
              "--x\r\nContent-Disposition: form-data\r\n" + 'name="' * 60000, "a&" * 200000 + "a=1")
    inicio = time.perf_counter()
    for corpo in corpos:
        api._mascarar_corpo(corpo)
    assert time.perf_counter() - inicio < 5  # folga para máquina carregada; o esperado é bem abaixo de 1 s


def test_meio_caractere_do_site_nao_derruba_a_saida(monkeypatch, tmp_path):
    api = _importar_api(monkeypatch, tmp_path)
    monkeypatch.setattr(api, "_segredos", lambda: [])
    mascarado = api._mascarar_corpo('{"token":"x","a":"\\ud800","nome":"João"}')
    assert mascarado == '{"token":"***","a":"\\ud800","nome":"João"}'
    mascarado.encode("utf-8")
    assert api._sem_segredos("a\ud800ç") == "a?ç"
    gravado = io.BytesIO()
    monkeypatch.setattr(mcp.sys, "__stdout__", io.TextIOWrapper(gravado, encoding="utf-8", errors="strict"))
    mcp._responder(1, {"texto": "a\udfffç"})
    mcp.sys.__stdout__.flush()
    assert json.loads(gravado.getvalue())["result"]["texto"] == "a?ç"


def test_mensagem_malformada_nao_derruba_o_servidor():
    chamada = '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":%s}'
    casos = [chamada % "[1]", chamada % '"x"', chamada % '{"name":["a"]}', chamada % '{"name":{}}', "[" * 200000,
             '{"jsonrpc":"2.0","id":' + "9" * 5000 + ',"method":"ping"}']
    ping = '{"jsonrpc":"2.0","id":"vivo","method":"ping"}'
    entrada = "".join(caso + chr(10) + ping + chr(10) for caso in casos)
    p = subprocess.run([sys.executable, "-m", "flowa_browser.mcp"], input=entrada, capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=ambiente.RAIZ)
    respostas = [json.loads(linha) for linha in p.stdout.splitlines()]
    assert p.returncode == 0, p.stderr[-600:]
    assert sum(r.get("id") == "vivo" for r in respostas) == len(casos)


def test_caractere_sem_desenho_no_nome_nao_escapa_da_trava(monkeypatch, tmp_path):
    api = _importar_api(monkeypatch, tmp_path)
    codigos = (0x3164, 0x115F, 0x1160, 0xFFA0, 0x2800, 0x2065, 0xFFF0, 0x20DD, 0xE000, 0xD800, 0x180E, 0x200B, 0x00AD,
               0x034F, 0xFE0F, 0xE0041, 0x1D173, 0x17B4, 1, 127)
    for codigo in codigos:
        nome = "Exc" + chr(codigo) + "luir"
        assert api._sem_acento(nome) == "Excluir", hex(codigo)
        with pytest.raises(api.ErroFlowa, match="sensível"):
            api._barrar_acao_sensivel("em [1] button", nome, False)
    assert api._sem_acento("Ação 한글 ✓") == "Acao " + __import__("unicodedata").normalize("NFKD", "한글") + " ✓"


def test_falha_ao_abrir_o_navegador_vira_resposta_e_nao_queda(monkeypatch):
    def sem_navegador():
        raise SystemExit("erro: o navegador não respondeu em 20 s")
    monkeypatch.setattr(mcp, "_motor", sem_navegador)
    monkeypatch.setattr(mcp, "_api", None)
    assert mcp._chamar("read", {}) == ("erro: o navegador não respondeu em 20 s", True)


def test_caractere_sem_desenho_entre_duas_palavras_nao_as_junta(monkeypatch, tmp_path):
    api = _importar_api(monkeypatch, tmp_path)
    for nome in ("Excluir" + chr(0xF1F8) + "conta", "Pagar" + chr(0xF0000) + "agora", "Exc" + chr(0x1D159) + "luir"):
        with pytest.raises(api.ErroFlowa, match="sensível"):
            api._barrar_acao_sensivel("em [1] button", nome, False)
    api._barrar_acao_sensivel("em [1] button", "Ver" + chr(0xF1F8) + "detalhes", False)


def test_dois_processos_nao_perdem_registro_do_diario(tmp_path):
    diario = tmp_path / "diario.jsonl"
    coletar = (
        "import sys; sys.path.insert(0, sys.argv[1]); from pathlib import Path; from flowa_browser import api\n"
        "api._arquivo_do_diario = lambda: Path(sys.argv[2])\n"
        "evento = {'method': 'Runtime.consoleAPICalled', 'params': {'type': 'log', 'args': [{'value': sys.argv[3]}]}}\n"
        "api._h.drain_events = lambda: [evento]\n"
        "[api._coletar() for _ in range(120)]\n")
    ambiente_do_motor = {**os.environ, "BH_HOME": str(tmp_path), "BH_AGENT_WORKSPACE": str(tmp_path)}
    processos = [subprocess.Popen([sys.executable, "-c", coletar, str(ambiente.RAIZ), str(diario), f"p{i}"], env=ambiente_do_motor)
                 for i in range(3)]
    assert [p.wait(timeout=60) for p in processos] == [0, 0, 0]
    linhas = [json.loads(linha) for linha in diario.read_text(encoding="utf-8").splitlines()]
    assert len(linhas) == 360 and not list(tmp_path.glob("*.tmp"))


def test_controle_que_o_python_trata_como_espaco_nao_parte_o_nome(monkeypatch, tmp_path):
    api = _importar_api(monkeypatch, tmp_path)
    from flowa_browser import texto
    for codigo in (0x1C, 0x1D, 0x1E, 0x1F, 0x85):
        assert api._nome_sensivel(texto.limpar("Exc" + chr(codigo) + "luir")), hex(codigo)
    assert texto.limpar("Excluir" + chr(13) + "conta") == "Excluir conta"
    for codigo in (0x1C, 0x1D, 0x1E, 0x1F, 0x85):  # colando duas palavras também é barrado
        for nome in ("Excluir" + chr(codigo) + "conta", "Delete" + chr(codigo) + "account", "Pay" + chr(codigo) + "now"):
            assert api._nome_sensivel(texto.limpar(nome)), (hex(codigo), nome)
        assert not api._nome_sensivel(texto.limpar("Ver" + chr(codigo) + "detalhes"))
    assert len(api._onde("data:text/javascript," + "x" * 100000, 0)) < 210


def test_estado_e_trocado_de_uma_vez(monkeypatch, tmp_path):
    api = _importar_api(monkeypatch, tmp_path)
    pasta = tmp_path / "estado"
    pasta.mkdir()
    destino = pasta / "aba.json"
    api._gravar_privado(destino, '{"v":1}')
    visto, trocar = [], os.replace
    monkeypatch.setattr(api.os, "replace", lambda a, b: (visto.append(destino.read_text()), trocar(a, b)))
    api._gravar_privado(destino, '{"v":2}')
    assert visto == ['{"v":1}'] and destino.read_text() == '{"v":2}'  # até a troca, quem lê vê o arquivo antigo inteiro
    assert [f.name for f in pasta.iterdir()] == ["aba.json"]
    if not sistema.WINDOWS:  # Windows has no Unix permissions
        assert destino.stat().st_mode & 0o777 == 0o600


def test_diario_ignora_linha_que_nao_e_registro(monkeypatch, tmp_path):
    api = _importar_api(monkeypatch, tmp_path)
    arquivo = tmp_path / "diario.jsonl"
    arquivo.write_text(chr(10).join(["1", "{}", "null", '"x"', "{quebrada", '{"t": 2}', '{"t": "console", "texto": "ok"}']), encoding="utf-8")
    monkeypatch.setattr(api, "_arquivo_do_diario", lambda: arquivo)
    assert api._diario() == [{"t": "console", "texto": "ok"}]


def test_controle_no_nome_nao_escapa_da_trava_nem_sai_pelo_modo_script(monkeypatch, tmp_path):
    api = _importar_api(monkeypatch, tmp_path)
    from flowa_browser import texto
    assert api._sem_acento("Exc" + chr(1) + "luir") == "Excluir"
    destino = io.StringIO()
    texto.SaidaLimpa(destino).write("ok: a" + chr(27) + "[2Kb" + chr(10))
    assert destino.getvalue() == "ok: a[2Kb" + chr(10)
    texto.SaidaLimpa(destino).writelines(["c" + chr(0) + "d", chr(27) + "e"])
    assert destino.getvalue() == "ok: a[2Kb" + chr(10) + "cde"


def test_controles_do_site_nao_chegam_a_saida(monkeypatch, tmp_path):
    api = _importar_api(monkeypatch, tmp_path)
    monkeypatch.setattr(api, "_segredos", lambda: [])
    sujo = "a" + chr(0) + "b" + chr(27) + "[2Kc" + chr(0x9B) + "d" + chr(0x202E) + "e" + chr(13)
    assert api._sem_segredos(sujo) == "ab[2Kcde"
    limpo = "linha" + chr(10) + chr(9) + "coluna " + chr(0x200F) + chr(0x2068) + "ç" + chr(0x2069)
    assert api._sem_segredos(limpo) == limpo


def test_chamada_rapida_espera_mais_que_o_motor(monkeypatch, tmp_path):
    api = _importar_api(monkeypatch, tmp_path)
    prazos = {}
    monkeypatch.setattr(api._h, "cdp", lambda metodo, session_id=None, _response_timeout=None, **p: prazos.update({metodo: _response_timeout}))
    api._cdp("Input.insertText", "s", text="x")
    api._cdp("Runtime.evaluate", "s", expression="1")
    api._cdp("Input.dispatchMouseEvent", "s", prazo=3)
    assert prazos == {"Input.insertText": config.PRAZO_PADRAO_DO_CDP_S, "Runtime.evaluate": None,
                      "Input.dispatchMouseEvent": 3}
