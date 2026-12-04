"""Ponto único de configuração dos testes da Flowa Browser.

Tudo que os testes precisam saber sobre a máquina e sobre o motor fica aqui:
caminhos, variáveis de trava, nomes e prazos. Fixtures e testes importam deste
módulo e não repetem valor nenhum.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# As asserções dos testes estão em português: o idioma das mensagens nos testes é pt, salvo teste que peça outro.
os.environ.setdefault("FLOWA_BROWSER_LANG", "pt")

# --- Pastas do projeto -------------------------------------------------------
RAIZ = Path(__file__).resolve().parent.parent
PASTA_TESTES = RAIZ / "tests"
PASTA_PAGINAS = PASTA_TESTES / "paginas"
PRELUDIO_DE_SCRIPT = PASTA_TESTES / "preludio_script.py"

# --- Google Chrome de teste (headless, isolado do navegador real) ---------------
sys.path.insert(0, str(RAIZ))
from flowa_browser import sistema  # noqa: E402

NAVEGADOR_BIN = Path(os.environ.get("CHROME_BIN") or sistema.navegador_padrao())
JANELA_LARGURA = 1280
JANELA_ALTURA = 800
# Porta 0: o próprio navegador escolhe uma porta livre e a grava neste arquivo do
# perfil, o que evita a corrida de "achar porta livre e depois abrir".
ARQUIVO_DA_PORTA = "DevToolsActivePort"
PAGINA_INICIAL = "about:blank"
HOST_DO_CDP = "127.0.0.1"


def opcoes_do_navegador(perfil: Path) -> list[str]:
    """Navegador headless de teste, com a porta escolhida por ele."""
    return [
        "--headless=new",
        "--remote-debugging-port=0",
        f"--user-data-dir={perfil}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        f"--window-size={JANELA_LARGURA},{JANELA_ALTURA}",
        PAGINA_INICIAL,
    ]


# --- Motor (browser-harness do ambiente do projeto, nunca o global) ----------
MOTOR = sistema.executavel(Path(sys.executable).parent, "browser-harness")
# O daemon aparece na lista de processos com este trecho no comando.
ASSINATURA_DO_DAEMON = "browser_harness.daemon"

# Trava aplicada em toda chamada do motor.
TRAVA_DO_MOTOR = {
    "BH_TELEMETRY": "0",
    "BROWSER_USE_OFFLINE": "1",
    "BH_UPDATE_CHECK": "0",
    "BH_PRESET_INSPECT_TOGGLE": "0",
    "BH_RECORD": "0",
    "BH_OPEN_LIVE_URL": "0",
    "BH_CLOSE_IDLE_TABS": "1",
}
# Nunca podem chegar ao motor, nem herdadas nem passadas por um teste.
VARIAVEIS_PROIBIDAS = ("BU_AUTOSPAWN", "BROWSER_USE_API_KEY")
# Variáveis do motor herdadas do ambiente de quem roda os testes: todas saem.
PREFIXOS_DO_MOTOR = ("BU_", "BH_", "BROWSER_USE_", "BROWSER_HARNESS_", "ANONYMIZED_")
# Identidade da sessão do agente: o motor a usaria como dono das abas.
VARIAVEIS_DE_SESSAO_DO_AGENTE = ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID")

# --- Identidade do daemon de teste -------------------------------------------
# O socket do daemon é <pasta de execução>/bu-<nome>.sock e o caminho inteiro
# precisa caber no sun_path do macOS (104 bytes contando o terminador).
LIMITE_DO_SOCKET_EM_BYTES = 103
PASTA_CURTA = Path(os.environ.get("FBU_PASTA_CURTA", Path.home() / ".cache" / "fbu-t"))
PREFIXO_DO_NOME = "t"
SUFIXO_DO_NOME_COM_MARCADOR = "m"
DONO_DE_TESTE = "fbu-teste"
MARCADOR_DESLIGADO = "0"
MARCADOR_LIGADO = "1"
# Arquivos que o motor cria na pasta de execução, por nome de daemon.
MODELO_DO_SOCKET = "bu-{nome}.sock"
MODELO_DO_PID = "bu-{nome}.pid"
MODELO_DOS_ARQUIVOS_DO_DAEMON = "bu-{nome}.*"
MODELO_DO_DIARIO_DO_DAEMON = "tmp/bu-{nome}.log"  # relativo ao BH_HOME

# --- Conversa entre o teste e o script que roda dentro do motor --------------
VARIAVEL_DOS_DADOS = "FBU_TESTE_DADOS"
MARCA_DE_JSON = "@@fbu-json@@"

# --- Servidor de páginas -----------------------------------------------------
HOST_DAS_PAGINAS = "127.0.0.1"
HOST_IPV6_DAS_PAGINAS = "::1"
# Mesma porta, outro nome: para o navegador é outra origem (e outro site), o que
# põe o iframe num processo separado.
HOST_DE_OUTRA_ORIGEM = "localhost"
PREFIXO_DA_API = "/api/"
# O navegador pede o ícone sozinho; responder vazio evita um 404 no console de toda página.
CAMINHO_DO_FAVICON = "/favicon.ico"
ESPERA_MAXIMA_DA_ROTA_LENTA_MS = 10_000
TENTATIVAS_DE_PORTA = 20

# --- Prazos (segundos) -------------------------------------------------------
PRAZO_DO_NAVEGADOR_S = 20.0
PRAZO_DO_MOTOR_S = 60.0
PRAZO_PARA_ENCERRAR_S = 10.0
PRAZO_PARA_O_DAEMON_SAIR_S = 15.0
PASSO_DE_ESPERA_S = 0.05
PRAZO_DE_CARGA_DA_PAGINA_S = 15.0
