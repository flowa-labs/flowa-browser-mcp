"""Comando `flowa-browser`: a porta única da Flowa Browser.

Monta o ambiente travado, garante o navegador Flowa (perfil próprio da Flowa Browser) e
roda um script no motor. O agente nunca chama o motor direto.

    flowa-browser abrir <url> [--nova]            flowa-browser ler [--busca T] [--modo itens|texto|completo] [--pagina N] [--mudancas]
    flowa-browser agir <n> <ação> [valor] [--confirmado]    flowa-browser tecla <nome> [n]
    flowa-browser rede [--filtro T] [--todos] [--historico] [--corpo ID] [--envio ID]   flowa-browser console [--todos]
    flowa-browser estilos <n>                     flowa-browser arrastar <de> <para>
    flowa-browser clicar-texto "<texto>" [--confirmado]   (controle sem número: lista ou aviso feito de div)
    flowa-browser marcar-opcao "<pergunta>" "<resposta>" [--confirmado]   (Sim/Não, rádio ou caixa que não aparece na leitura)
    flowa-browser desempenho                      flowa-browser auditar <url> [--computador]   (Lighthouse, só no navegador Flowa)
    flowa-browser emular [--dispositivo celular|tablet] [--rede 3g-lento|3g|4g|offline] [--cpu N]   (sem opções: desliga)
    flowa-browser abas | aba <id> | fechar [id] | voltar | recarregar | soltar
    flowa-browser dialogo aceitar|recusar [texto] flowa-browser print <caminho>
    flowa-browser navegador [fechar]              flowa-browser <<'PY' ... PY   (script com várias ações)

Opção global: --real  usa o navegador do dia a dia (pede "Permitir" no navegador) em vez do navegador Flowa.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request

from . import config, texto

PRELUDIO = (
    "import sys as _sys\n"
    f"_sys.path.insert(0, {str(config.RAIZ_DO_PROJETO)!r})\n"
    "from flowa_browser.api import *\n"
    "from flowa_browser.api import ErroFlowa as _ErroFlowa\n"
    "from flowa_browser.api import _sem_segredos as _ss\n"
    "from flowa_browser.texto import SaidaLimpa as _SaidaLimpa\n"
    "_sys.stdout, _sys.stderr = _SaidaLimpa(_sys.stdout), _SaidaLimpa(_sys.stderr)\n"
)
RODAPE_DE_VERBO = ("except _ErroFlowa as _e:\n    print(_ss(f'erro: {_e}'))\n    _sys.exit(3)\n"
                   "except TimeoutError as _e:\n    print(_ss(" + repr(f"erro: {config.PRAZO_ESTOURADO} (") + " + str(_e) + ')'))\n    _sys.exit(3)\n")



def _navegador_responde(porta: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/version", timeout=1) as r:
            return r.status == 200
    except OSError:
        return False


def _navegador_registrado() -> dict | None:
    if not config.ARQUIVO_DO_NAVEGADOR.exists():
        return None
    try:
        return json.loads(config.ARQUIVO_DO_NAVEGADOR.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _navegador_do_perfil() -> int | None:
    """Porta do navegador vivo do NOSSO perfil, ou None. O perfil (0700) guarda a porta e um identificador que só
    o navegador conhece: um servidor qualquer ocupando a porta não consegue repeti-lo."""
    try:
        porta, caminho = (config.PERFIL_DO_NAVEGADOR / "DevToolsActivePort").read_text().split()[:2]
        with urllib.request.urlopen(f"http://127.0.0.1:{int(porta)}/json/version", timeout=1) as r:
            endereco = json.loads(r.read()).get("webSocketDebuggerUrl", "")
    except (OSError, ValueError):
        return _porta_aberta_pelo_processo()
    return int(porta) if caminho.startswith("/devtools/browser/") and endereco.endswith(caminho) else None


def _porta_aberta_pelo_processo() -> int | None:
    """Sem o arquivo da porta (navegador aberto com porta fixa não o grava): vale a porta em que o PRÓPRIO processo
    do nosso perfil está escutando. Outro programa ocupando uma porta não passa por aqui."""
    pid = _pid_do_perfil()
    if not pid:
        return None
    saida = subprocess.run(["lsof", "-nP", "-a", "-p", str(pid), "-iTCP", "-sTCP:LISTEN", "-Fn"], capture_output=True, text=True).stdout
    for linha in saida.splitlines():
        if linha.startswith("n127.0.0.1:"):
            porta = int(linha.rsplit(":", 1)[1])
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/version", timeout=1) as r:
                    if r.status == 200:
                        return porta
            except OSError:
                continue
    return None


def _pid_do_perfil() -> int | None:
    marca = f"--user-data-dir={config.PERFIL_DO_NAVEGADOR}"
    for linha in subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True).stdout.splitlines():
        if marca in linha and "--type=" not in linha:
            return int(linha.split(None, 1)[0])
    return None


def garantir_navegador_dedicado() -> str:
    """Devolve a URL de CDP do navegador Flowa, abrindo-o se preciso."""
    for pasta in (config.CASA, config.PERFIL_DO_NAVEGADOR):
        pasta.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(pasta, 0o700)
    with open(config.CASA / "navegador.lock", "w") as trava:  # comando e MCP juntos: um abre, o outro adota
        fcntl.flock(trava, fcntl.LOCK_EX)
        return _abrir_ou_adotar()


def _registrar(porta: int, pid: int | None) -> str:
    config.ARQUIVO_DO_NAVEGADOR.write_text(json.dumps({"porta": porta, "pid": pid}), encoding="utf-8")
    return f"http://127.0.0.1:{porta}"


def _abrir_ou_adotar() -> str:
    vivo = _navegador_do_perfil()
    if vivo:
        return _registrar(vivo, _pid_do_perfil())
    (config.PERFIL_DO_NAVEGADOR / "DevToolsActivePort").unlink(missing_ok=True)
    processo = subprocess.Popen(
        [config.NAVEGADOR, f"--remote-debugging-port=0", f"--user-data-dir={config.PERFIL_DO_NAVEGADOR}",
         "--no-first-run", "--no-default-browser-check", "--renderer-process-limit=1", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
    )
    fim = time.time() + config.PRAZO_DO_NAVEGADOR_S
    while time.time() < fim:
        aberta = _navegador_do_perfil()
        if aberta:
            return _registrar(aberta, processo.pid)
        time.sleep(0.25)
    raise SystemExit(f"erro: o navegador Flowa não respondeu em {config.PRAZO_DO_NAVEGADOR_S:.0f} s ({config.NAVEGADOR})")


def fechar_navegador_dedicado() -> str:
    """Fecha só o navegador que a Flowa Browser abriu, conferindo que o processo é mesmo o do perfil dela."""
    if not _navegador_do_perfil():
        return "o navegador Flowa não está aberto"
    pid = _pid_do_perfil()
    if not pid:
        return "não achei o processo do navegador Flowa: nada foi fechado"
    os.kill(pid, 15)
    return "ok: navegador Flowa fechado"


def dono() -> str:
    explicito = os.environ.get("FLOWA_BROWSER_OWNER")
    if explicito:
        return explicito
    sessao = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    return f"u-{sessao[:8]}" if sessao else "flowa-browser"


def ambiente(real: bool) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith(config.PREFIXOS_DO_MOTOR)}
    env.update(config.TRAVA_DO_MOTOR)
    nome = "real" if real else config.NOME_DO_DAEMON
    caminho = config.PASTA_DE_EXECUCAO / f"bu-{nome}.sock"
    if len(str(caminho).encode()) > config.LIMITE_DO_SOCKET_EM_BYTES:
        raise SystemExit(f"erro: a pasta de execução é longa demais para o socket do motor ({caminho}). Defina FLOWA_BROWSER_HOME mais curta.")
    for pasta in (config.PASTA_DO_MOTOR, config.PASTA_DE_EXECUCAO, config.PASTA_DO_MOTOR / "workspace"):
        pasta.mkdir(parents=True, exist_ok=True, mode=0o700)
    env.update({
        "BH_HOME": str(config.PASTA_DO_MOTOR),
        "BH_RUNTIME_DIR": str(config.PASTA_DE_EXECUCAO),
        "BH_AGENT_WORKSPACE": str(config.PASTA_DO_MOTOR / "workspace"),
        "BU_NAME": nome,
        "BH_OWNER": dono(),
    })
    if not real:
        env["BU_CDP_URL"] = os.environ.get("FLOWA_BROWSER_CDP_URL") or garantir_navegador_dedicado()
    return env


def _chamada(funcao: str, *args, **kwargs) -> str:
    partes = [repr(a) for a in args] + [f"{k}={v!r}" for k, v in kwargs.items() if v is not None]
    return f"try:\n    print(_ss(str({funcao}({', '.join(partes)}))))\n{RODAPE_DE_VERBO}"


def script_do_verbo(argv: list[str]) -> str:
    p = argparse.ArgumentParser(prog="flowa-browser", add_help=False)
    sub = p.add_subparsers(dest="verbo", required=True)
    a = sub.add_parser("abrir"); a.add_argument("url"); a.add_argument("--nova", action="store_true")
    a.add_argument("--busca"); a.add_argument("--modo", default="completo")
    l = sub.add_parser("ler"); l.add_argument("--busca"); l.add_argument("--modo", default="completo")
    l.add_argument("--pagina", type=int, default=1); l.add_argument("--limite", type=int); l.add_argument("--mudancas", action="store_true")
    g = sub.add_parser("agir"); g.add_argument("numero", type=int); g.add_argument("acao", nargs="?", default="clicar")
    g.add_argument("valor", nargs="?"); g.add_argument("--confirmado", action="store_true")
    t = sub.add_parser("tecla"); t.add_argument("nome"); t.add_argument("numero", nargs="?", type=int); t.add_argument("--confirmado", action="store_true")
    r = sub.add_parser("rede"); r.add_argument("--filtro"); r.add_argument("--todos", action="store_true"); r.add_argument("--corpo"); r.add_argument("--envio"); r.add_argument("--historico", action="store_true")
    e = sub.add_parser("emular"); e.add_argument("--dispositivo"); e.add_argument("--rede"); e.add_argument("--cpu", type=float)
    c = sub.add_parser("console"); c.add_argument("--todos", action="store_true")
    sub.add_parser("abas")
    b = sub.add_parser("aba"); b.add_argument("id")
    f = sub.add_parser("fechar"); f.add_argument("id", nargs="?")
    es = sub.add_parser("estilos"); es.add_argument("numero", type=int)
    ar = sub.add_parser("arrastar"); ar.add_argument("de", type=int); ar.add_argument("para", type=int); ar.add_argument("--confirmado", action="store_true")
    ct = sub.add_parser("clicar-texto"); ct.add_argument("texto"); ct.add_argument("--confirmado", action="store_true")
    mo = sub.add_parser("marcar-opcao"); mo.add_argument("pergunta"); mo.add_argument("resposta"); mo.add_argument("--confirmado", action="store_true")
    for nome in ("voltar", "recarregar", "soltar", "desempenho"):
        sub.add_parser(nome)
    d = sub.add_parser("dialogo"); d.add_argument("resposta", choices=("aceitar", "recusar")); d.add_argument("texto", nargs="?"); d.add_argument("--confirmado", action="store_true")
    i = sub.add_parser("print"); i.add_argument("caminho")
    n = p.parse_args(argv)
    v = n.verbo
    if v == "abrir":
        return _chamada("abrir", n.url, nova=n.nova, busca=n.busca, modo=n.modo)
    if v == "ler":
        return _chamada("ler", busca=n.busca, modo=n.modo, pagina=n.pagina, limite=n.limite, mudancas=n.mudancas)
    if v == "agir":
        return _chamada("agir", n.numero, n.acao, n.valor, confirmado=n.confirmado)
    if v == "tecla":
        return _chamada("tecla", n.nome, n.numero, confirmado=n.confirmado)
    if v == "rede":
        return _chamada("rede", filtro=n.filtro, todos=n.todos, corpo=n.corpo, envio=n.envio, historico=n.historico)
    if v == "estilos":
        return _chamada("estilos", n.numero)
    if v == "arrastar":
        return _chamada("arrastar", n.de, n.para, confirmado=n.confirmado)
    if v == "clicar-texto":
        return _chamada("clicar_texto", n.texto, confirmado=n.confirmado)
    if v == "marcar-opcao":
        return _chamada("marcar_opcao", n.pergunta, n.resposta, confirmado=n.confirmado)
    if v == "emular":
        return _chamada("emular", dispositivo=n.dispositivo, rede_lenta=n.rede, cpu=n.cpu)
    if v == "console":
        return _chamada("console", todos=n.todos)
    if v == "aba":
        return _chamada("usar_aba", n.id)
    if v == "fechar":
        return _chamada("fechar_aba", n.id)
    if v == "dialogo":
        return _chamada("dialogo", n.resposta == "aceitar", n.texto, confirmado=n.confirmado)
    if v == "print":
        return _chamada("print_de_excecao", n.caminho)
    return _chamada(v)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    real = "--real" in argv
    argv = [a for a in argv if a != "--real"]
    if argv and argv[0] in ("-h", "--help", "ajuda"):
        print(__doc__)
        return 0
    if argv and argv[0] == "auditar":
        if real or len(argv) < 2:
            print("uso: flowa-browser auditar <url> [--computador]   (só no navegador Flowa)")
            return 2
        from . import auditoria
        resultado = auditoria.auditar(argv[1], os.environ.get("FLOWA_BROWSER_CDP_URL") or garantir_navegador_dedicado(), celular="--computador" not in argv)
        print(texto.sem_controles(resultado))
        return 1 if resultado.startswith("erro:") else 0
    if argv and argv[0] == "navegador":
        if argv[1:] == ["fechar"]:
            print(fechar_navegador_dedicado())
        else:
            print(f"navegador Flowa em {garantir_navegador_dedicado()} (perfil {config.PERFIL_DO_NAVEGADOR})")
        return 0
    if argv:
        corpo = script_do_verbo(argv)
    elif not sys.stdin.isatty():
        corpo = sys.stdin.read()
    else:
        print(__doc__)
        return 2
    try:
        processo = subprocess.run([str(config.MOTOR)], input=PRELUDIO + corpo, text=True,
                                  env=ambiente(real), timeout=config.PRAZO_DA_CHAMADA_S)
    except subprocess.TimeoutExpired:
        dica = (' Se o Google Chrome está mostrando "Permitir depuração remota?", clique em Permitir e repita.' if real else "")
        print(f"erro: a chamada passou de {config.PRAZO_DA_CHAMADA_S:.0f} s e foi interrompida.{dica} "
              "A ação pode ter sido executada: leia a página antes de repetir.", file=sys.stderr)
        return 124
    return processo.returncode


if __name__ == "__main__":
    sys.exit(main())
