"""Auditoria Lighthouse de uma URL, no navegador Flowa. Roda o Lighthouse do Google por npx,
em versão fixada, ligado à porta de depuração do navegador Flowa. Não funciona no modo --real
(o navegador do dia a dia não expõe porta)."""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from . import config, sistema

NOMES = {"performance": "desempenho", "accessibility": "acessibilidade", "best-practices": "boas práticas", "seo": "SEO"}


def auditar(url: str, url_cdp: str, celular: bool = True) -> str:
    """Notas de 0 a 100 por categoria e as principais falhas."""
    alvo = urlsplit(url)
    if alvo.scheme not in ("http", "https") or not alvo.netloc:
        return "erro: informe uma URL http ou https completa."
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
            return f"erro: a auditoria passou de {config.PRAZO_DO_LIGHTHOUSE_S} s."
        if not saida.exists():
            return f"erro: o Lighthouse não gerou relatório. {p.stderr.strip()[-300:]}"
        relatorio = json.loads(saida.read_text(encoding="utf-8"))
    linhas = [f"Auditoria Lighthouse {relatorio.get('lighthouseVersion')} | {relatorio.get('finalDisplayedUrl', url)} | "
              f"{'celular' if celular else 'computador'}"]
    for chave, categoria in relatorio["categories"].items():
        nota = categoria.get("score")
        linhas.append(f"{NOMES.get(chave, chave)}: {'sem nota' if nota is None else round(nota * 100)}")
    medidas = {"first-contentful-paint": "primeira pintura", "largest-contentful-paint": "maior pintura",
               "total-blocking-time": "tempo bloqueado", "cumulative-layout-shift": "deslocamento de layout",
               "speed-index": "índice de velocidade"}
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
    linhas.append("principais falhas:")
    for nota, titulo, valor in sorted(falhas):
        if titulo in vistos:
            continue
        vistos.add(titulo)
        linhas.append(f"  - {titulo}" + (f" ({valor})" if valor else ""))
        if len(vistos) >= config.MAXIMO_DE_FALHAS_DA_AUDITORIA:
            break
    return "\n".join(linhas)
