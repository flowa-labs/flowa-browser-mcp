"""Google Chrome headless isolado: perfil próprio, porta livre, nunca o navegador real."""
from __future__ import annotations

import json
import subprocess
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import ambiente
from flowa_browser import sistema


@dataclass
class NavegadorIsolado:
    porta: int
    url_cdp: str
    versao: str
    processo: subprocess.Popen = field(repr=False)

    def encerrar(self) -> None:
        """Encerra só o processo que esta fixture abriu: terminate e, se preciso, kill."""
        if self.processo.poll() is not None:
            return
        self.processo.terminate()
        try:
            self.processo.wait(timeout=ambiente.PRAZO_PARA_ENCERRAR_S)
        except subprocess.TimeoutExpired:
            self.processo.kill()
            self.processo.wait(timeout=ambiente.PRAZO_PARA_ENCERRAR_S)


def subir_navegador(perfil: Path) -> NavegadorIsolado:
    """Sobe um navegador headless com o perfil dado e espera o CDP responder."""
    if not ambiente.NAVEGADOR_BIN.exists():
        raise FileNotFoundError(f"Google Chrome não encontrado em {ambiente.NAVEGADOR_BIN}; defina CHROME_BIN")
    diario = perfil.parent / f"{perfil.name}-navegador.log"  # Chrome's own errors, shown if it does not start
    with open(diario, "wb") as saida:
        processo = subprocess.Popen([str(ambiente.NAVEGADOR_BIN), *ambiente.opcoes_do_navegador(perfil)],
                                    stdout=saida, stderr=subprocess.STDOUT)
    try:
        porta = _esperar(processo, lambda: _ler_porta(perfil), "gravar a porta do CDP", diario, perfil)
        url_cdp = f"http://{ambiente.HOST_DO_CDP}:{porta}"
        versao = _esperar(processo, lambda: _ler_versao(url_cdp), "responder em /json/version")
    except BaseException:
        NavegadorIsolado(0, "", "", processo).encerrar()
        raise
    return NavegadorIsolado(porta=porta, url_cdp=url_cdp, versao=versao["Browser"], processo=processo)


def _diagnostico(diario: Path | None, perfil: Path | None) -> str:
    if not diario:
        return ""
    texto = diario.read_text(encoding="utf-8", errors="replace")[-1500:] if diario.exists() else "(sem saída)"
    arquivos = sorted(p.name for p in perfil.iterdir())[:30] if perfil and perfil.exists() else []
    return f"\n--- saída do Chrome ---\n{texto}\n--- pasta do perfil: {arquivos}"


def _esperar(processo: subprocess.Popen, tentar, o_que: str, diario: Path | None = None, perfil: Path | None = None):
    """Repete `tentar` até devolver algo, o navegador morrer ou o prazo acabar."""
    fim = time.monotonic() + ambiente.PRAZO_DO_NAVEGADOR_S
    while time.monotonic() < fim:
        if processo.poll() is not None:
            raise RuntimeError(f"o navegador de teste saiu com código {processo.returncode} antes de {o_que}" + _diagnostico(diario, perfil))
        valor = tentar()
        if valor is not None:
            return valor
        time.sleep(ambiente.PASSO_DE_ESPERA_S)
    raise RuntimeError(f"o navegador de teste não conseguiu {o_que} em {ambiente.PRAZO_DO_NAVEGADOR_S} s" + _diagnostico(diario, perfil))


def _ler_porta(perfil: Path) -> int | None:
    try:
        linhas = (perfil / ambiente.ARQUIVO_DA_PORTA).read_text().splitlines()
        return int(linhas[0])
    except (OSError, ValueError, IndexError):
        return None


def _ler_versao(url_cdp: str) -> dict | None:
    try:
        with urllib.request.urlopen(f"{url_cdp}/json/version", timeout=1) as resposta:
            return json.load(resposta)
    except (OSError, ValueError):
        return None


def atalho_headless(pasta: Path) -> Path:
    """Executable that starts the test Chrome headless with the arguments it receives (stands in for FLOWA_BROWSER_BIN)."""
    if sistema.WINDOWS:
        atalho = pasta / "navegador.cmd"
        atalho.write_text(f'@"{ambiente.NAVEGADOR_BIN}" --headless=new %*\r\n', encoding="utf-8")
    else:
        atalho = pasta / "navegador.sh"
        atalho.write_text(f'#!/bin/sh\nexec "{ambiente.NAVEGADOR_BIN}" --headless=new "$@"\n', encoding="utf-8")
        atalho.chmod(0o755)
    return atalho


def matar(pid: int) -> None:
    """Kill a process (and, on Windows, its tree) at once, as a crash would."""
    if sistema.WINDOWS:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    else:
        import os
        import signal
        os.kill(pid, signal.SIGKILL)

