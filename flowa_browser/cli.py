"""Command `flowa-browser`: the single door to Flowa Browser.

Builds the locked environment, makes sure the dedicated Flowa browser is open and runs a script in the engine. The agent
never calls the engine directly. Verbs, options and values are in English (same names as the MCP tools); messages follow
FLOWA_BROWSER_LANG. `flowa-browser --help` prints the usage.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

from . import config, interface, sistema, texto
from .idioma import _

PRELUDIO = (
    "import sys as _sys\n"
    f"_sys.path.insert(0, {str(config.RAIZ_DO_PROJETO)!r})\n"
    "from flowa_browser.api import *\n"
    "from flowa_browser.api import ErroFlowa as _ErroFlowa\n"
    "from flowa_browser.api import _sem_segredos as _ss\n"
    "from flowa_browser.roteiro import browser\n"
    "from flowa_browser.texto import SaidaLimpa as _SaidaLimpa\n"
    "_sys.stdout, _sys.stderr = _SaidaLimpa(_sys.stdout), _SaidaLimpa(_sys.stderr)\n"
)
AJUDA = _("""Comando flowa-browser: usa o navegador lendo a página como texto com itens numerados.

  flowa-browser open <url> [--new-tab] [--search T] [--mode full|items|text]
  flowa-browser read [--search T] [--mode full|items|text] [--page N] [--changes]
  flowa-browser act <n> [click|fill|type|clear|select|check|uncheck|hover|focus|upload|password] [valor] [--confirmed]
  flowa-browser press-key <tecla> [n] [--confirmed]
  flowa-browser network [--filter T] [--all] [--history] [--body ID] [--request-body ID]
  flowa-browser console [--all]     flowa-browser performance     flowa-browser audit <url> [--desktop]
  flowa-browser emulate [--device phone|tablet] [--network slow-3g|3g|4g|offline] [--cpu N]   (sem opções: desliga)
  flowa-browser styles <n> [propriedade ...]     flowa-browser drag <de> <para> [--confirmed]
  flowa-browser click-text "<texto>" [--confirmed]     flowa-browser choose-option "<pergunta>" "<resposta>" [--confirmed]
  flowa-browser tabs | use-tab <id> | close-tab [id] | back | reload | release
  flowa-browser dialog accept|dismiss [texto] [--confirmed]     flowa-browser screenshot <caminho.png>
  flowa-browser browser [close]     flowa-browser <<'PY' ... PY   (script: browser.open(...), browser.act(...))

Ação sensível (pagar, excluir, enviar...) só com --confirmed, depois do ok do dono.
Opção geral: --real usa o navegador do dia a dia em vez do navegador Flowa.
Idioma das mensagens: FLOWA_BROWSER_LANG=en (padrão), pt ou es.""")
PREFIXO_DE_ERRO = _("erro:") + " "  # começo de toda falha que o comando imprime, no idioma escolhido
RODAPE_DE_VERBO = ("except _ErroFlowa as _e:\n    print(_ss(" + repr(PREFIXO_DE_ERRO) + " + str(_e)))\n    _sys.exit(3)\n"
                   "except TimeoutError as _e:\n    print(_ss(" + repr(f"{PREFIXO_DE_ERRO}{config.PRAZO_ESTOURADO} (") + " + str(_e) + ')'))\n    _sys.exit(3)\n")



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
    for pid in _pids_do_perfil():  # Windows: a launcher (cmd.exe) can carry the same arguments and listen on nothing
        for porta in sistema.portas_escutando(pid):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/version", timeout=1) as r:
                    if r.status == 200:
                        return porta
            except OSError:
                continue
    return None


def _pids_do_perfil() -> list[int]:
    """Main processes started with our profile (child processes carry --type=)."""
    marca = f"--user-data-dir={config.PERFIL_DO_NAVEGADOR}"
    return [pid for pid, comando in sistema.processos() if marca in comando and "--type=" not in comando]


def _pid_do_perfil() -> int | None:
    """The browser of our profile: the candidate that listens on a port, otherwise the first one."""
    candidatos = _pids_do_perfil()
    return next((pid for pid in candidatos if sistema.portas_escutando(pid)), candidatos[0] if candidatos else None)


def garantir_navegador_dedicado() -> str:
    """Devolve a URL de CDP do navegador Flowa, abrindo-o se preciso."""
    for pasta in (config.CASA, config.PERFIL_DO_NAVEGADOR):
        pasta.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(pasta, 0o700)
    with sistema.travar(config.CASA / "navegador.lock"):  # comando e MCP juntos: um abre, o outro adota
        return _abrir_ou_adotar()


def _registrar(porta: int, pid: int | None) -> str:
    config.ARQUIVO_DO_NAVEGADOR.write_text(json.dumps({"porta": porta, "pid": pid}), encoding="utf-8")
    return f"http://127.0.0.1:{porta}"


def _abrir_ou_adotar() -> str:
    vivo = _navegador_do_perfil()
    if vivo:
        return _registrar(vivo, _pid_do_perfil())
    (config.PERFIL_DO_NAVEGADOR / "DevToolsActivePort").unlink(missing_ok=True)
    processo = sistema.abrir_solto(
        [config.NAVEGADOR, "--remote-debugging-port=0", f"--user-data-dir={config.PERFIL_DO_NAVEGADOR}",
         "--no-first-run", "--no-default-browser-check", "--renderer-process-limit=1", "about:blank"])
    fim = time.time() + config.PRAZO_DO_NAVEGADOR_S
    while time.time() < fim:
        aberta = _navegador_do_perfil()
        if aberta:
            return _registrar(aberta, processo.pid)
        time.sleep(0.25)
    raise SystemExit(PREFIXO_DE_ERRO + _("o navegador Flowa não respondeu em {prazo:.0f} s ({navegador})").format(
        prazo=config.PRAZO_DO_NAVEGADOR_S, navegador=config.NAVEGADOR))


def fechar_navegador_dedicado() -> str:
    """Fecha só o navegador que a Flowa Browser abriu, conferindo que o processo é mesmo o do perfil dela."""
    if not _navegador_do_perfil():
        return _("o navegador Flowa não está aberto")
    pid = _pid_do_perfil()
    if not pid:
        return _("não achei o processo do navegador Flowa: nada foi fechado")
    sistema.encerrar(pid)
    return "ok: " + _("navegador Flowa fechado")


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
    if not sistema.WINDOWS and len(str(caminho).encode()) > config.LIMITE_DO_SOCKET_EM_BYTES:  # Windows uses a TCP port
        raise SystemExit(PREFIXO_DE_ERRO + _("a pasta de execução é longa demais para o socket do motor ({caminho}). "
                                             "Defina FLOWA_BROWSER_HOME mais curta.").format(caminho=caminho))
    for pasta in (config.PASTA_DO_MOTOR, config.PASTA_DE_EXECUCAO, config.PASTA_DO_MOTOR / "workspace"):
        pasta.mkdir(parents=True, exist_ok=True, mode=0o700)
    env.update({
        "BH_HOME": str(config.PASTA_DO_MOTOR),
        "BH_RUNTIME_DIR": str(config.PASTA_DE_EXECUCAO),
        "BH_AGENT_WORKSPACE": str(config.PASTA_DO_MOTOR / "workspace"),
        "BU_NAME": nome,
        "BH_OWNER": dono(),
        "PYTHONUTF8": "1",  # the script goes to the engine as UTF-8, also on Windows
    })
    if not real:
        env["BU_CDP_URL"] = os.environ.get("FLOWA_BROWSER_CDP_URL") or garantir_navegador_dedicado()
    return env


def _chamada(funcao: str, *args, **kwargs) -> str:
    partes = [repr(a) for a in args] + [f"{k}={v!r}" for k, v in kwargs.items() if v is not None]
    return f"try:\n    print(_ss(str({funcao}({', '.join(partes)}))))\n{RODAPE_DE_VERBO}"


def _verbo(ferramenta: str, **argumentos) -> str:
    """Script for one tool call: English arguments go through the interface table, like in the MCP server."""
    funcao, internos = interface.para_dentro(ferramenta, {k: v for k, v in argumentos.items() if v is not None})
    return _chamada(funcao, **internos)


def script_do_verbo(argv: list[str]) -> str:
    p = argparse.ArgumentParser(prog="flowa-browser", add_help=False)
    sub = p.add_subparsers(dest="verbo", required=True)
    modos, acoes = list(interface.MODOS), list(interface.ACOES)
    o = sub.add_parser("open"); o.add_argument("url"); o.add_argument("--new-tab", action="store_true")
    o.add_argument("--search"); o.add_argument("--mode", choices=modos)
    r = sub.add_parser("read"); r.add_argument("--search"); r.add_argument("--mode", choices=modos)
    r.add_argument("--page", type=int); r.add_argument("--limit", type=int); r.add_argument("--changes", action="store_true")
    a = sub.add_parser("act"); a.add_argument("number", type=int); a.add_argument("action", nargs="?", choices=acoes)
    a.add_argument("value", nargs="?"); a.add_argument("--confirmed", action="store_true")
    k = sub.add_parser("press-key"); k.add_argument("key", choices=interface.TECLAS); k.add_argument("number", nargs="?", type=int)
    k.add_argument("--confirmed", action="store_true")
    n = sub.add_parser("network"); n.add_argument("--filter"); n.add_argument("--all", action="store_true")
    n.add_argument("--body"); n.add_argument("--request-body"); n.add_argument("--history", action="store_true")
    e = sub.add_parser("emulate"); e.add_argument("--device", choices=list(interface.DISPOSITIVOS))
    e.add_argument("--network", choices=list(interface.REDES)); e.add_argument("--cpu", type=float)
    c = sub.add_parser("console"); c.add_argument("--all", action="store_true")
    st = sub.add_parser("styles"); st.add_argument("number", type=int); st.add_argument("properties", nargs="*")
    d = sub.add_parser("drag"); d.add_argument("from_", metavar="from", type=int); d.add_argument("to", type=int)
    d.add_argument("--confirmed", action="store_true")
    ct = sub.add_parser("click-text"); ct.add_argument("text"); ct.add_argument("--confirmed", action="store_true")
    co = sub.add_parser("choose-option"); co.add_argument("question"); co.add_argument("answer"); co.add_argument("--confirmed", action="store_true")
    u = sub.add_parser("use-tab"); u.add_argument("tab")
    f = sub.add_parser("close-tab"); f.add_argument("tab", nargs="?")
    for nome in ("tabs", "back", "reload", "release", "performance"):
        sub.add_parser(nome)
    dl = sub.add_parser("dialog"); dl.add_argument("answer", choices=("accept", "dismiss")); dl.add_argument("prompt_text", nargs="?")
    dl.add_argument("--confirmed", action="store_true")
    sc = sub.add_parser("screenshot"); sc.add_argument("path")
    x = p.parse_args(argv)
    v = x.verbo
    sim = lambda valor: True if valor else None  # flags off are left out, so the internal defaults apply
    if v == "open":
        return _verbo("open", url=x.url, new_tab=sim(x.new_tab), search=x.search, mode=x.mode)
    if v == "read":
        funcao, internos = interface.para_dentro("read", {k: w for k, w in
                                                         {"search": x.search, "mode": x.mode, "page": x.page, "changes": sim(x.changes)}.items() if w is not None})
        return _chamada(funcao, **internos, **({"limite": x.limit} if x.limit else {}))
    if v == "act":
        return _verbo("act", number=x.number, action=x.action, value=x.value, confirmed=sim(x.confirmed))
    if v == "press-key":
        return _verbo("press_key", key=x.key, number=x.number, confirmed=sim(x.confirmed))
    if v == "network":
        return _verbo("network", filter=x.filter, all=sim(x.all), body=x.body, request_body=x.request_body, history=sim(x.history))
    if v == "emulate":
        return _verbo("emulate", device=x.device, network=x.network, cpu=x.cpu)
    if v == "console":
        return _verbo("console", all=sim(x.all))
    if v == "styles":
        return _verbo("styles", number=x.number, properties=x.properties or None)
    if v == "drag":
        return _verbo("drag", **{"from": x.from_, "to": x.to, "confirmed": sim(x.confirmed)})
    if v == "click-text":
        return _verbo("click_text", text=x.text, confirmed=sim(x.confirmed))
    if v == "choose-option":
        return _verbo("choose_option", question=x.question, answer=x.answer, confirmed=sim(x.confirmed))
    if v == "use-tab":
        return _verbo("use_tab", tab=x.tab)
    if v == "close-tab":
        return _verbo("close_tab", tab=x.tab)
    if v == "dialog":
        return _verbo("dialog", accept=x.answer == "accept", prompt_text=x.prompt_text, confirmed=sim(x.confirmed))
    if v == "screenshot":
        return _chamada("print_de_excecao", x.path)
    return _verbo(v)


def main(argv: list[str] | None = None) -> int:
    for fluxo in (sys.stdin, sys.stdout, sys.stderr):  # UTF-8 like the engine, also when Windows pipes a script in or out
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8", errors="replace")
    argv = list(sys.argv[1:] if argv is None else argv)
    real = "--real" in argv
    argv = [a for a in argv if a != "--real"]
    if argv and argv[0] in ("-h", "--help", "help"):
        print(AJUDA)
        return 0
    if argv and argv[0] == "audit":
        if real or len(argv) < 2:
            print(_("uso: flowa-browser audit <url> [--desktop]   (só no navegador Flowa)"))
            return 2
        from . import auditoria
        resultado = auditoria.auditar(argv[1], os.environ.get("FLOWA_BROWSER_CDP_URL") or garantir_navegador_dedicado(), celular="--desktop" not in argv)
        print(texto.sem_controles(resultado))
        return 1 if resultado.startswith(_("erro:")) else 0
    if argv and argv[0] == "browser":
        if argv[1:] == ["close"]:
            print(fechar_navegador_dedicado())
        else:
            print(_("navegador Flowa em {endereco} (perfil {perfil})").format(endereco=garantir_navegador_dedicado(),
                                                                          perfil=config.PERFIL_DO_NAVEGADOR))
        return 0
    if argv:
        corpo = script_do_verbo(argv)
    elif not sys.stdin.isatty():
        corpo = sys.stdin.read()
    else:
        print(AJUDA)
        return 2
    try:
        processo = subprocess.run([str(config.MOTOR)], input=PRELUDIO + corpo, text=True, encoding="utf-8",
                                  env=ambiente(real), timeout=config.PRAZO_DA_CHAMADA_S)
    except subprocess.TimeoutExpired:
        dica = (_(' Se o Google Chrome está mostrando "Permitir depuração remota?", clique em Permitir e repita.') if real else "")
        print(PREFIXO_DE_ERRO + _("a chamada passou de {prazo:.0f} s e foi interrompida.{dica} "
                                  "A ação pode ter sido executada: leia a página antes de repetir.").format(
                                      prazo=config.PRAZO_DA_CHAMADA_S, dica=dica), file=sys.stderr)
        return 124
    return processo.returncode


if __name__ == "__main__":
    sys.exit(main())
