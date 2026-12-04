"""Fixtures dos testes: um navegador headless isolado, o servidor de páginas locais e
o comando `flowa` apontado para eles. Nada aqui toca o navegador real nem o motor global.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

import ambiente
from flowa_browser import sistema
from apoio.navegador import subir_navegador
from apoio.servidor import ServidorDePaginas

COMANDO = (sys.executable, "-m", "flowa_browser.cli")
PASTA_CURTA = Path.home() / ".cache" / "fbu-t"  # curta por causa do limite do socket do motor
PRAZO_DO_COMANDO_S = 60


@dataclass(frozen=True)
class Saida:
    codigo: int
    texto: str
    erro: str

    @property
    def cabecalho(self) -> str:
        """Linha de título da leitura (a primeira que começa com '# ', dentro do delimitador)."""
        return next((l for l in self.texto.splitlines() if l.startswith("# ")), "")

    def linha_com(self, trecho: str) -> str:
        for linha in self.texto.splitlines():
            if trecho in linha:
                return linha
        raise AssertionError(f"nenhuma linha com {trecho!r} em:\n{self.texto}\n--- stderr ---\n{self.erro}")

    def numero_de(self, trecho: str) -> int:
        """Número do item cuja linha contém `trecho` (ex.: 'botão "Salvar"')."""
        linha = self.linha_com(trecho)
        return int(linha[linha.index("[") + 1:linha.index("]")])


class Flowa:
    def __init__(self, casa: Path, url_cdp: str):
        self._env = {**os.environ, "FLOWA_BROWSER_HOME": str(casa), "FLOWA_BROWSER_CDP_URL": url_cdp, "FLOWA_BROWSER_OWNER": "teste"}
        self._env.pop("CLAUDE_CODE_SESSION_ID", None)

    def __call__(self, *args: str, script: str | None = None, dono: str | None = None) -> Saida:
        env = {**self._env, **({"FLOWA_BROWSER_OWNER": dono} if dono else {})}
        p = subprocess.run([*COMANDO, *args], input=script, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=env, timeout=PRAZO_DO_COMANDO_S)
        return Saida(p.returncode, p.stdout, p.stderr)


@pytest.fixture(scope="session")
def navegador_isolado(tmp_path_factory):
    # pytest creates its temporary folders with mode 0700 (an access list on Windows): the test Chrome gets a folder
    # made like the dedicated browser's
    perfil = sistema.pasta_privada(ambiente.PASTA_CURTA / f"perfil-{os.getpid()}")
    navegador = subir_navegador(perfil)
    yield navegador
    navegador.encerrar()
    shutil.rmtree(perfil, ignore_errors=True)  # folder created only by this fixture
    (perfil.parent / f"{perfil.name}-navegador.log").unlink(missing_ok=True)


@pytest.fixture(scope="session")
def paginas():
    servidor = ServidorDePaginas(ambiente.PASTA_PAGINAS).iniciar()
    yield servidor
    servidor.encerrar()


@pytest.fixture(scope="session")
def flowa(navegador_isolado):
    casa = PASTA_CURTA / str(os.getpid())
    sistema.pasta_privada(casa)
    yield Flowa(casa, navegador_isolado.url_cdp)
    navegador_isolado.encerrar()  # o daemon de teste sai sozinho quando o navegador fecha
    shutil.rmtree(casa, ignore_errors=True)  # pasta criada por esta fixture, só com arquivos do teste
