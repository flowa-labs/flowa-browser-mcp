"""Configuração da Flowa Browser num ponto só: pastas, travas do motor, limites e listas.

Tudo que pode variar por máquina aceita variável de ambiente `FLOWA_BROWSER_*`.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from . import sistema
from .idioma import _

RAIZ_DO_PROJETO = Path(__file__).resolve().parent.parent

# Pasta própria da Flowa Browser. Curta de propósito: o socket do daemon
# (<execução>/bu-<nome>.sock) precisa caber em ~104 bytes no macOS.
CASA = Path(os.environ.get("FLOWA_BROWSER_HOME", Path.home() / ".config" / "flowa-browser-mcp"))
PASTA_DO_MOTOR = CASA / "motor"
PASTA_DE_EXECUCAO = CASA / "run"
PASTA_DE_ESTADO = CASA / "estado"
PERFIL_DO_NAVEGADOR = CASA / "perfil-navegador"
ARQUIVO_DO_NAVEGADOR = CASA / "navegador.json"
# Ação senha: sites e chaves liberados pelo dono (origem -> arquivo .env e nomes das chaves) e o diário de uso
ARQUIVO_DE_SENHAS = CASA / "senhas.json"
DIARIO_DE_SENHAS = CASA / "senhas.log"
# A ação "arquivo" só envia o que estiver nesta pasta: uma página não consegue pedir outro arquivo do computador.
PASTA_DE_ENVIO = Path(os.environ.get("FLOWA_BROWSER_UPLOAD_DIR", CASA / "uploads"))

# O motor é instalado como dependência, no mesmo ambiente Python deste pacote.
MOTOR = Path(os.environ.get("FLOWA_BROWSER_ENGINE") or sistema.executavel(Path(sys.executable).parent, "browser-harness"))
NAVEGADOR = os.environ.get("FLOWA_BROWSER_BIN") or os.environ.get("CHROME_BIN") or sistema.navegador_padrao()
NOME_DO_DAEMON = os.environ.get("FLOWA_BROWSER_DAEMON", "flowa-browser")
LIMITE_DO_SOCKET_EM_BYTES = 104

# Travas do motor (telemetria, atualização e nuvem desligadas). Atribuídas em toda chamada.
TRAVA_DO_MOTOR = {
    "BH_TELEMETRY": "0",
    "BROWSER_USE_OFFLINE": "1",
    "BH_UPDATE_CHECK": "0",
    "BH_PRESET_INSPECT_TOGGLE": "0",
    "BH_RECORD": "0",
    "BH_OPEN_LIVE_URL": "0",
    "BH_CLOSE_IDLE_TABS": "1",
    "BU_AUTOSPAWN": "",
    "BROWSER_USE_API_KEY": "",
}
PREFIXOS_DO_MOTOR = ("BU_", "BH_", "BROWSER_USE_", "BROWSER_HARNESS_", "ANONYMIZED_")

# abrir("file://...") lê arquivos do computador: desligado por padrão, como no Playwright MCP
PERMITIR_ARQUIVOS = os.environ.get("FLOWA_BROWSER_ALLOW_FILES") == "1"

PRAZO_DA_CHAMADA_S = float(os.environ.get("FLOWA_BROWSER_TIMEOUT_S", "90"))
PRAZO_DO_NAVEGADOR_S = 20.0
PRAZO_DA_ARVORE_S = 20.0
# Chamada rápida ao navegador sem prazo próprio. O motor desiste em 5 s, pouco com o computador carregado
# (clique e digitação falhavam); um navegador travado ainda é percebido bem antes do prazo da chamada inteira.
PRAZO_PADRAO_DO_CDP_S = 15.0
PRAZO_DE_ASSENTAR_S = 6.0
PRIMEIRA_ESPERA_DE_ASSENTAR_S = 0.01
PASSO_DE_ASSENTAR_S = 0.02
PRAZO_DE_REDE_PENDENTE_S = 2.5  # chamada que não termina (long-poll) não segura a ação além disto
PRAZO_DO_CLIQUE_S = 0.4  # depois do prazo curto: quanto ainda se espera um diálogo aparecer (a navegação também atrasa o evento)
PRAZO_CURTO_DO_CLIQUE_S = 0.25
PASSO_DE_VIGIA_DO_CLIQUE_S = 0.02
PASSOS_DO_ARRASTE = 8
PRAZO_DA_CONFERENCIA_DA_OPCAO_S = 1.5  # marcar_opcao: quanto se espera a página refletir o clique (aria-checked costuma atualizar depois)
PASSO_DA_CONFERENCIA_DA_OPCAO_S = 0.05
TENTATIVAS_DE_ESTABILIZAR_O_ALVO = 8  # medidas seguidas do alvo do clique (um quadro de tela entre elas) até a posição parar
TOLERANCIA_DO_ALVO_PX = 0.5
ESPERA_ENTRE_MEDIDAS_DA_CAIXA_S = 0.016  # um quadro de tela: detecta item que ainda está se movendo
TIPOS_QUE_SEGURAM_A_ESPERA = ("XHR", "Fetch")  # a carga de documento já é coberta pelo estado da página
ROLAR_ATE_O_ITEM = "function(){this.scrollIntoView({block:'center',inline:'center',behavior:'instant'})}"

# Leitura
CHARS_POR_TK = 3.5
LIMITE_DE_TK_POR_PAGINA = int(os.environ.get("FLOWA_BROWSER_TK_LIMIT", "6000"))
TAMANHO_MAXIMO_DO_NOME = 120
PRAZO_ESTOURADO = _("o navegador demorou a responder (o computador pode estar carregado). Leia a página antes de repetir: a ação pode ter sido feita.")
NIVEIS_DE_QUADRO = 5  # quadros aninhados percorridos para achar quem está com o foco
TAMANHO_MAXIMO_DO_VALOR = 80
LINHAS_DE_CONTEXTO_DA_BUSCA = 1
MAXIMO_DE_OPCOES_MOSTRADAS = 12
TAMANHO_MAXIMO_DA_OPCAO = 300  # acima disto a opção sai cortada; escolher aceita o texto cortado
MAXIMO_DE_LINHAS_NO_RELATO = 60  # linhas que entraram ou saíram mostradas depois de uma ação
MARCADOR_DO_TITULO = re.compile(r"^\U0001F434\S* ")

PAPEIS_INTERATIVOS = {
    "button": _("botão"), "link": _("link"), "textbox": _("campo"), "searchbox": _("busca"),
    "combobox": _("lista"), "checkbox": _("caixa"), "radio": _("opção"), "switch": _("chave"),
    "slider": _("controle"), "spinbutton": _("número"), "tab": _("aba"), "menuitem": _("menu"),
    "menuitemcheckbox": _("menu"), "menuitemradio": _("menu"), "option": _("item"),
    "listbox": _("lista"), "treeitem": _("item"),
}
PAPEIS_QUE_NOMEIAM_O_CONTEUDO = {"LabelText"}

# Ações que só rodam com confirmação explícita do dono (confirmado=True).
# Versão da Flowa Browser (histórico em CHANGELOG.md)
VERSAO = "3.0.0"

NOMES_SENSIVEIS = re.compile(
    r"\b(pagar|pagamento|comprar|finalizar( a)? compra|excluir|apagar|deletar|remover conta|"
    r"enviar|publicar|transferir|confirmar pedido|finalizar pedido|assinar|"
    r"pague|compre|envie|exclua|apague|publique|transfira|assine|"
    r"place order|confirm order|order now|"
    r"pay|buy|purchase|checkout|delete|remove account|send|submit|publish|transfer|"
    # Spanish (compared without accents: "envía" is "envia"); pagar, comprar, enviar, publicar and transferir are above
    r"pago|pagos|realizar pedido|tramitar pedido|hacer pedido|finalizar pedido|"
    r"eliminar|borrar|suprimir|eliminar cuenta|darse de baja|dar de baja|darme de baja|firmar|"
    r"pedir|pide|pida|suscribir|suscribirse|suscribirme|suscribete|suscribase|contratar|contrata|contrate|"
    r"paga|compra|envia|elimina|borra|publica|transfiere|firma|elimine|borre|transfiera|firme)\b",
    re.IGNORECASE,
)
AUTOCOMPLETE_SENSIVEL = re.compile(r"^(cc-|one-time-code|current-password|new-password)")

# Diário de rede e console
MAXIMO_DE_LINHAS_DO_DIARIO = 2000
TAMANHO_MAXIMO_DA_URL_NO_DIARIO = 2000  # endereço embutido (data:) chega a megabytes e o diário é regravado a cada ação
TIPOS_DE_REDE_PADRAO = ("XHR", "Fetch")
ANEL_DO_MOTOR = 500

# Emulação (emular()). Valores próprios da Flowa Browser, aproximados: não são os perfis do DevTools.
DISPOSITIVOS = {
    "celular": {"width": 390, "height": 844, "deviceScaleFactor": 3, "mobile": True,
                "userAgent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
                             "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"},
    "tablet": {"width": 820, "height": 1180, "deviceScaleFactor": 2, "mobile": True,
               "userAgent": "Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
                            "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"},
}
# latência em ms; velocidades em bytes por segundo
REDES = {
    "offline": {"offline": True, "latency": 0, "downloadThroughput": 0, "uploadThroughput": 0},
    "3g-lento": {"offline": False, "latency": 400, "downloadThroughput": 50_000, "uploadThroughput": 25_000},
    "3g": {"offline": False, "latency": 150, "downloadThroughput": 200_000, "uploadThroughput": 90_000},
    "4g": {"offline": False, "latency": 40, "downloadThroughput": 1_100_000, "uploadThroughput": 400_000},
}
CPU_MAXIMA = 20
TAMANHO_MAXIMO_DO_CORPO = 8000

# Auditoria Lighthouse (auditar()). Pacote fixado: trocar a versão só de propósito.
PACOTE_DO_LIGHTHOUSE = os.environ.get("FLOWA_BROWSER_LIGHTHOUSE", "lighthouse@13.6.0")
CATEGORIAS_DO_LIGHTHOUSE = ("performance", "accessibility", "best-practices", "seo")
PRAZO_DO_LIGHTHOUSE_S = 240
MAXIMO_DE_FALHAS_DA_AUDITORIA = 12

PROPRIEDADES_DE_ESTILO = ("display", "position", "visibility", "opacity", "color", "background-color", "font-family",
                          "font-size", "font-weight", "line-height", "text-align", "margin", "padding", "border",
                          "border-radius", "width", "height", "z-index", "overflow", "cursor")
