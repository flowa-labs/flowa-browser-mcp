"""What depends on the operating system, in one place: macOS and Linux (POSIX) or Windows.

Nothing here knows about pages or the agent; it only locks files, finds processes and ports, starts and stops the
browser, and points to the right executables.
"""
from __future__ import annotations

import contextlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

WINDOWS = sys.platform == "win32"
MACOS = sys.platform == "darwin"

_PASSO_S = 0.05
_TENTATIVAS_DE_TROCA = 40  # Windows: about 2 s while another process still has the file open


def _do_sistema(*partes: str) -> str:
    """Windows program by absolute path: a file with the same name in the current folder must never run instead."""
    return os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32", *partes)


def sem_janela() -> dict:
    """Windows: run console helpers (PowerShell, netstat, taskkill) without flashing a window."""
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}


@contextlib.contextmanager
def travar(caminho: Path | str):
    """Exclusive lock between processes, held on a file; waits for its turn."""
    with open(caminho, "a+b") as arquivo:
        if WINDOWS:
            import msvcrt
            arquivo.seek(0)
            while True:
                try:
                    msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    time.sleep(_PASSO_S)
            try:
                yield
            finally:
                arquivo.seek(0)
                msvcrt.locking(arquivo.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(arquivo, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(arquivo, fcntl.LOCK_UN)


def pasta_privada(caminho: Path) -> Path:
    """Create a folder only the user can read. On macOS and Linux that is mode 0700. On Windows the folder inherits the
    user folder's permissions instead: with mode 0700, Chrome did not start its profile on Windows with Python 3.14.10
    (seen in CI, 04/12/2026; Python 3.12 was not affected)."""
    if WINDOWS:
        caminho.mkdir(parents=True, exist_ok=True)
    else:
        caminho.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(caminho, 0o700)
    return caminho


def trocar(origem: str, destino: Path | str) -> None:
    """os.replace, retried on Windows while another process is reading the destination."""
    for _ in range(_TENTATIVAS_DE_TROCA if WINDOWS else 1):
        try:
            os.replace(origem, destino)
            return
        except PermissionError:
            if not WINDOWS:
                raise
            time.sleep(_PASSO_S)
    os.replace(origem, destino)


def processos() -> list[tuple[int, str]]:
    """(pid, command line) of the processes the user can see."""
    if WINDOWS:
        comando = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
                   "Get-CimInstance Win32_Process | Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress")
        saida = subprocess.run([_do_sistema("WindowsPowerShell", "v1.0", "powershell.exe"), "-NoProfile", "-NonInteractive", "-Command", comando],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", **sem_janela()).stdout
        try:
            lista = json.loads(saida or "[]")
        except ValueError:
            return []
        if isinstance(lista, dict):
            lista = [lista]
        return [(int(p["ProcessId"]), p.get("CommandLine") or "") for p in lista if p.get("ProcessId")]
    saida = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True, errors="replace").stdout
    linhas = (linha.strip().partition(" ") for linha in saida.splitlines())
    return [(int(pid), comando) for pid, _, comando in linhas if pid.isdigit()]


def portas_escutando(pid: int) -> list[int]:
    """Local TCP ports on 127.0.0.1 where the process is listening."""
    if WINDOWS:
        saida = subprocess.run([_do_sistema("netstat.exe"), "-ano", "-p", "TCP"], capture_output=True, text=True, errors="replace",
                               **sem_janela()).stdout
        portas = []
        for linha in saida.splitlines():
            partes = linha.split()
            # the state word is translated ("LISTENING", "ESCUTANDO"...): a listening socket has no remote address
            if len(partes) == 5 and partes[1].startswith("127.0.0.1:") and partes[2] in ("0.0.0.0:0", "[::]:0") \
                    and partes[4] == str(pid):
                portas.append(int(partes[1].rsplit(":", 1)[1]))
        return portas
    saida = subprocess.run(["lsof", "-nP", "-a", "-p", str(pid), "-iTCP", "-sTCP:LISTEN", "-Fn"],
                           capture_output=True, text=True).stdout
    return [int(linha.rsplit(":", 1)[1]) for linha in saida.splitlines() if linha.startswith("n127.0.0.1:")]


def vivo(pid: int) -> bool:
    if WINDOWS:  # os.kill(pid, 0) would terminate the process on Windows
        saida = subprocess.run([_do_sistema("tasklist.exe"), "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                               errors="replace", **sem_janela()).stdout
        return f'"{pid}"' in saida
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def abrir_solto(comando: list[str]) -> subprocess.Popen:
    """Start the browser detached from this process, so it outlives the command."""
    extra = ({"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS
             else {"start_new_session": True})
    return subprocess.Popen(comando, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **extra)


def encerrar(pid: int, prazo_s: float = 5.0) -> None:
    """Ask the process tree to close; on Windows, force it if it is still running after the deadline."""
    if not WINDOWS:
        os.kill(pid, signal.SIGTERM)
        return
    subprocess.run([_do_sistema("taskkill.exe"), "/PID", str(pid), "/T"], capture_output=True, **sem_janela())
    fim = time.monotonic() + prazo_s
    while time.monotonic() < fim:
        if not vivo(pid):
            return
        time.sleep(0.25)
    subprocess.run([_do_sistema("taskkill.exe"), "/PID", str(pid), "/T", "/F"], capture_output=True, **sem_janela())


def navegador_padrao() -> str:
    """Where Google Chrome usually is on this system."""
    if MACOS:
        return "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if WINDOWS:
        sufixo = Path("Google", "Chrome", "Application", "chrome.exe")
        pastas = [os.environ.get(v) for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        candidatos = [Path(p) / sufixo for p in pastas if p]
        return str(next((c for c in candidatos if c.exists()), candidatos[0] if candidatos else sufixo))
    for nome in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        if shutil.which(nome):
            return shutil.which(nome)
    return "google-chrome"


def executavel(pasta: Path, nome: str) -> Path:
    """A console script installed next to the Python interpreter (`name.exe` on Windows)."""
    return pasta / (f"{nome}.exe" if WINDOWS else nome)


def programa(nome: str) -> str:
    """A program from the PATH only, never from the current folder (Windows looks there first); on Windows `npx` is
    `npx.cmd` and is not found without the extension."""
    # shutil.which on Windows puts the current folder first even with path=, so the search is done here
    extensoes = [""] + (os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD").lower().split(";") if WINDOWS else [])
    for pasta in os.environ.get("PATH", "").split(os.pathsep):
        if not pasta or not Path(pasta).is_absolute():
            continue
        for extensao in extensoes:
            caminho = Path(pasta) / f"{nome}{extensao}"
            if caminho.is_file() and (WINDOWS or os.access(caminho, os.X_OK)):
                return str(caminho)
    return nome
