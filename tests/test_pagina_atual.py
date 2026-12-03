"""Rede só da página atual, clique no rótulo do próprio item e mensagem clara quando o prazo estoura."""
from __future__ import annotations

import pytest

from flowa_browser import config, mcp

pytestmark = pytest.mark.integracao


@pytest.fixture(name="flowa")
def _com_dono_proprio(flowa):
    def chamar(*args, **kwargs):
        kwargs.setdefault("dono", "pagina-atual")
        return flowa(*args, **kwargs)

    return chamar


def test_rede_mostra_a_pagina_atual_e_o_historico_a_pedido(flowa, paginas):
    s = flowa("abrir", paginas.url("rede.html"))
    assert "+ eco 42" in flowa("agir", str(s.numero_de('botão "Buscar"'))).texto
    assert "/api/eco" in flowa("rede", "--filtro", "/api/").texto
    flowa("abrir", paginas.url("formulario.html"))
    assert "/api/eco" not in flowa("rede", "--filtro", "/api/").texto
    assert "/api/eco" in flowa("rede", "--filtro", "/api/", "--historico").texto


def test_rotulo_por_cima_da_propria_caixa_marca(flowa, paginas):
    s = flowa("abrir", paginas.url("rotulo.html"))
    r = flowa("agir", str(s.numero_de('caixa "Aceito avisos"')), "marcar")
    assert "coberta=true" in r.texto, r.texto + r.erro


@pytest.mark.parametrize("caixa", ["Aceito regras", "Sem ponteiro", "Aceito termos"])
def test_clique_que_nao_chegaria_na_caixa_e_recusado(flowa, paginas, caixa):
    s = flowa("abrir", paginas.url("rotulo.html"))
    r = flowa("agir", str(s.numero_de(f'caixa "{caixa}"')), "marcar")
    assert "coberto" in r.texto + r.erro, r.texto + r.erro
    assert "abriu o link" not in flowa("ler").texto


def test_prazo_estourado_vira_mensagem_clara(monkeypatch):
    class Motor:
        def ler(self, **_):
            raise TimeoutError("DOM.describeNode timed out after 5s waiting for the daemon")

        def _sem_segredos(self, texto):
            return texto

    monkeypatch.setattr(mcp, "_motor", Motor)
    texto, falhou = mcp._chamar("ler", {})
    assert falhou and config.PRAZO_ESTOURADO in texto


def test_rede_responde_com_dialogo_aberto(flowa, paginas):
    s = flowa("abrir", paginas.url("rotulo.html"))
    flowa("agir", str(s.numero_de('botão "Avisar"')))
    r = flowa("rede", "--todos")
    assert r.codigo == 0 and "erro" not in r.texto.splitlines()[0], r.texto + r.erro
    assert "ok: diálogo" in flowa("dialogo", "aceitar").texto


def test_mcp_aceita_o_historico_de_rede():
    assert mcp._argumento_invalido("rede", {"historico": True}) is None


def test_meio_caractere_na_pagina_nao_quebra_a_leitura(flowa, paginas):
    s = flowa("abrir", paginas.url("partido.html"))
    assert s.codigo == 0 and "texto cortado" in s.texto, s.texto + s.erro
    assert flowa("ler").codigo == 0
    r = flowa("console")
    assert r.codigo == 0 and "erro cortado" in r.texto, r.texto + r.erro
    assert "quebra especial" in r.texto, r.texto + r.erro  # U+2028 no console não corrompe o diário
    r = flowa("rede", "--todos")
    assert r.codigo == 0, r.texto + r.erro


def test_opcao_enorme_sai_cortada_e_ainda_pode_ser_escolhida(flowa, paginas):
    s = flowa("abrir", paginas.url("opcao-longa.html"))
    assert "z" * 280 in s.texto and "z" * 400 not in s.texto, s.texto[:600] + s.erro
    abreviada = flowa("agir", str(s.numero_de('"Plano"')), "escolher", "Plano" + chr(0x2026))
    assert abreviada.codigo == 3 and "z" * 400 not in abreviada.texto, abreviada.texto[:600]  # abreviação não escolhe
    cortada = "Plano " + "z" * 294 + chr(0x2026)
    assert cortada in s.texto, s.texto[:600]
    r = flowa("agir", str(s.numero_de('"Plano"')), "escolher", cortada)
    assert "+ escolhido 1" in r.texto, r.texto[:600] + r.erro
