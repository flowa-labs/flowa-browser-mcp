"""Auditoria Lighthouse de uma URL, no navegador Flowa. Roda o Lighthouse do Google por npx,
em versão fixada, ligado à porta de depuração do navegador Flowa. Não funciona no modo --real
(o navegador do dia a dia não expõe porta)."""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from . import config, sistema
from .idioma import _

NOMES = {"performance": _("desempenho"), "accessibility": _("acessibilidade"), "best-practices": _("boas práticas"), "seo": "SEO"}


def _erro(mensagem: str) -> str:
    """Mensagem de falha com o prefixo que o comando confere (`erro:` no idioma escolhido)."""
    return f"{_('erro:')} {mensagem}"


# On Windows, npx is npx.cmd and a .cmd always runs inside cmd.exe, which reads & | < > ^ % ! " and spaces as commands
# or variables (Python escapes arguments for C programs, not for cmd). The URL comes from a page, so only these characters
# pass there.
URL_SEGURA_NO_WINDOWS = re.compile(r"[A-Za-z0-9\-._~:/?#@+=]+")


def auditar(url: str, url_cdp: str, celular: bool = True) -> str:
    """Notas de 0 a 100 por categoria e as principais falhas."""
    alvo = urlsplit(url)
    if alvo.scheme not in ("http", "https") or not alvo.netloc:
        return _erro(_("informe uma URL http ou https completa."))
    if sistema.WINDOWS and not URL_SEGURA_NO_WINDOWS.fullmatch(url):
        return _erro(_("no Windows, audit só aceita URL sem espaço nem os sinais & % ! ^ \" | < > ( ) [ ] , ; e sem acento; "
                       "tire os parâmetros da URL ou audite no macOS."))
    porta = urlsplit(url_cdp).port
    with tempfile.TemporaryDirectory(prefix="flowa-lh-") as pasta:
        saida = Path(pasta) / "relatorio.json"
        comando = [sistema.programa("npx"), "-y", config.PACOTE_DO_LIGHTHOUSE, url, f"--port={porta}", "--output=json",
                   f"--output-path={saida}", "--quiet", f"--only-categories={','.join(config.CATEGORIAS_DO_LIGHTHOUSE)}"]
        if not celular:
            comando.append("--preset=desktop")
        try:
            p = subprocess.run(comando, cwd=pasta, capture_output=True, text=True, timeout=config.PRAZO_DO_LIGHTHOUSE_S)
        except subprocess.TimeoutExpired:
            return _erro(_("a auditoria passou de {prazo} s.").format(prazo=config.PRAZO_DO_LIGHTHOUSE_S))
        if not saida.exists():
            return _erro(_("o Lighthouse não gerou relatório. {detalhe}").format(detalhe=p.stderr.strip()[-300:]))
        relatorio = json.loads(saida.read_text(encoding="utf-8"))
    linhas = [_("Auditoria Lighthouse {versao} | {url} | {aparelho}").format(
        versao=relatorio.get("lighthouseVersion"), url=relatorio.get("finalDisplayedUrl", url),
        aparelho=_("celular") if celular else _("computador"))]
    for chave, categoria in relatorio["categories"].items():
        nota = categoria.get("score")
        linhas.append(f"{NOMES.get(chave, chave)}: {_('sem nota') if nota is None else round(nota * 100)}")
    medidas = {"first-contentful-paint": _("primeira pintura"), "largest-contentful-paint": _("maior pintura"),
               "total-blocking-time": _("tempo bloqueado"), "cumulative-layout-shift": _("deslocamento de layout"),
               "speed-index": _("índice de velocidade")}
    for chave, nome in medidas.items():
        valor = (relatorio["audits"].get(chave) or {}).get("displayValue")
        if valor:
            linhas.append(f"  {nome}: {valor}")
    falhas = []
    for categoria in relatorio["categories"].values():
        for ref in categoria.get("auditRefs", []):
            a = relatorio["audits"].get(ref["id"]) or {}
            if a.get("score") is not None and a["score"] < 0.9 and a.get("scoreDisplayMode") in ("binary", "numeric", "metricSavings") and ref.get("weight", 0) >= 0:
                falhas.append((a["score"], a.get("title", ref["id"]), a.get("displayValue", "")))
    vistos = set()
    linhas.append(_("principais falhas:"))
    for nota, titulo, valor in sorted(falhas):
        if titulo in vistos:
            continue
        vistos.add(titulo)
        linhas.append(f"  - {titulo}" + (f" ({valor})" if valor else ""))
        if len(vistos) >= config.MAXIMO_DE_FALHAS_DA_AUDITORIA:
            break
    return "\n".join(linhas)
