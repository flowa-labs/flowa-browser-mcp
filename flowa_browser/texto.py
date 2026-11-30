"""Lógica pura: árvore de acessibilidade -> texto com itens numerados, filtros e diff.

Nada aqui fala com o navegador. Recebe dados, devolve texto e listas, para que
os testes de unidade rodem sobre árvores salvas em arquivo.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from . import config

_SO_PONTUACAO = re.compile(r"^[\W_]+$", re.UNICODE)
_NUMERO_DO_ITEM = re.compile(r"\[\d+\] ")


@dataclass
class Item:
    numero: int
    sessao: str | None
    no: int  # backendDOMNodeId
    papel: str
    nome: str


@dataclass
class Linha:
    tipo: str  # "item" | "titulo" | "texto"
    texto: str


@dataclass
class Leitura:
    linhas: list[Linha] = field(default_factory=list)
    itens: list[Item] = field(default_factory=list)


def limpar(valor) -> str:
    return re.sub(r"\s+", " ", str(valor if valor is not None else "")).strip()


def sem_marcador(titulo: str) -> str:
    return config.MARCADOR_DO_TITULO.sub("", titulo or "")


def _prop(no: dict, nome: str):
    for p in no.get("properties") or []:
        if p.get("name") == nome:
            return (p.get("value") or {}).get("value")
    return None


def _nome_de_reserva(no: dict) -> str:
    """Nome para item que a página deixou sem nome (link de imagem, botão só com ícone)."""
    url = limpar(_prop(no, "url"))
    if url:
        fim = url.rstrip("/").rsplit("/", 1)[-1].split("?")[0]
        return f"(sem nome → {fim[:60] or url[:60]})"
    return "(sem nome)"


def converter(nos: list[dict], sessao: str | None, leitura: Leitura | None = None) -> Leitura:
    """Acrescenta a `leitura` os títulos, textos e itens da árvore `nos` (uma por frame)."""
    leitura = leitura or Leitura()
    if not nos:
        return leitura
    por_id = {n["nodeId"]: n for n in nos}
    raiz = next((n for n in nos if not n.get("parentId")), nos[0])
    consumidos: set[str] = set()

    def linha_do_item(no: dict) -> str:
        papel = no["role"]["value"]
        nome = limpar((no.get("name") or {}).get("value")) or _nome_de_reserva(no)
        numero = len(leitura.itens) + 1
        leitura.itens.append(Item(numero, sessao, no.get("backendDOMNodeId"), papel, nome))
        extras = []
        valor = limpar((no.get("value") or {}).get("value"))
        if valor and papel != "link":
            extras.append(f'= "{valor[:config.TAMANHO_MAXIMO_DO_VALOR]}"')
        if str(_prop(no, "checked")) == "true" or _prop(no, "selected") is True:
            extras.append("(marcado)")
        if _prop(no, "disabled") is True:
            extras.append("(desativado)")
        if _prop(no, "expanded") is True:
            extras.append("(aberto)")
        if _prop(no, "required") is True:
            extras.append("(obrigatório)")
        if str(_prop(no, "invalid")) not in ("None", "false"):
            extras.append("(inválido)")
        if papel == "combobox":
            opcoes = opcoes_de(no)
            if opcoes:
                mostradas = ", ".join(opcoes[:config.MAXIMO_DE_OPCOES_MOSTRADAS])
                resto = f" e mais {len(opcoes) - config.MAXIMO_DE_OPCOES_MOSTRADAS}" if len(opcoes) > config.MAXIMO_DE_OPCOES_MOSTRADAS else ""
                extras.append(f"(opções: {mostradas}{resto})")
        cauda = f" {' '.join(extras)}" if extras else ""
        return f'[{numero}] {config.PAPEIS_INTERATIVOS[papel]} "{nome[:config.TAMANHO_MAXIMO_DO_NOME]}"{cauda}'

    def opcoes_de(no: dict) -> list[str]:
        """Nomes das opções de uma lista nativa fechada (elas não viram itens: escolhe-se pela lista)."""
        nomes, fila = [], list(no.get("childIds") or [])
        while fila:
            filho = por_id.get(fila.pop(0))
            if not filho:
                continue
            if (filho.get("role") or {}).get("value") == "option":
                nomes.append(limpar((filho.get("name") or {}).get("value")))
            else:
                fila = list(filho.get("childIds") or []) + fila
        return nomes

    def interativo_com_mesmo_nome(no: dict, nome: str, profundidade: int = 3):
        for ident in no.get("childIds") or []:
            filho = por_id.get(ident)
            if not filho:
                continue
            papel = (filho.get("role") or {}).get("value")
            if not filho.get("ignored") and papel in config.PAPEIS_INTERATIVOS \
                    and limpar((filho.get("name") or {}).get("value")) == nome:
                return filho
            if profundidade > 0:
                achado = interativo_com_mesmo_nome(filho, nome, profundidade - 1)
                if achado:
                    return achado
        return None

    # Percurso em profundidade sem recursão: páginas reais passam do limite do Python.
    pilha = [(raiz, False)]
    while pilha:
        no, dentro_de_nomeado = pilha.pop()
        papel = (no.get("role") or {}).get("value")
        nome = limpar((no.get("name") or {}).get("value"))
        nomeado = dentro_de_nomeado
        if not no.get("ignored") and no["nodeId"] not in consumidos:
            if papel in config.PAPEIS_INTERATIVOS:
                leitura.linhas.append(Linha("item", linha_do_item(no)))
                nomeado = True
                if papel == "combobox" and opcoes_de(no):
                    continue  # as opções já estão na linha da lista
            elif papel == "heading":
                nivel = min(max(int(_prop(no, "level") or 2), 1), 6)
                alvo = interativo_com_mesmo_nome(no, nome) if nome else None
                if alvo:
                    consumidos.add(alvo["nodeId"])
                    leitura.linhas.append(Linha("item", f"{'#' * nivel} {linha_do_item(alvo)}"))
                elif nome:
                    leitura.linhas.append(Linha("titulo", f"{'#' * nivel} {nome}"))
                nomeado = True
            elif papel in config.PAPEIS_QUE_NOMEIAM_O_CONTEUDO:
                nomeado = True
            elif papel == "StaticText" and not dentro_de_nomeado and nome and not _SO_PONTUACAO.match(nome):
                leitura.linhas.append(Linha("texto", nome))
        for ident in reversed(no.get("childIds") or []):
            filho = por_id.get(ident)
            if filho:
                pilha.append((filho, nomeado))
    return leitura


def _normalizar(texto: str) -> str:
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")
    return sem_acento.casefold()


def filtrar(linhas: list[Linha], modo: str = "completo", busca: str | None = None) -> list[str]:
    if modo == "itens":
        escolhidas = [l.texto for l in linhas if l.tipo != "texto"]
    elif modo == "texto":
        escolhidas = [l.texto for l in linhas if l.tipo != "item"]
    elif modo == "completo":
        escolhidas = [l.texto for l in linhas]
    else:
        raise ValueError(f'modo desconhecido: {modo!r} (use "completo", "itens" ou "texto")')
    if not busca:
        return escolhidas
    alvo = _normalizar(busca)
    manter: set[int] = set()
    for i, texto in enumerate(escolhidas):
        if alvo in _normalizar(texto):
            ctx = config.LINHAS_DE_CONTEXTO_DA_BUSCA
            manter.update(range(max(0, i - ctx), min(len(escolhidas), i + ctx + 1)))
    return [escolhidas[i] for i in sorted(manter)]


def tk(texto: str) -> int:
    return round(len(texto) / config.CHARS_POR_TK)


def paginar(linhas: list[str], pagina: int, limite_tk: int) -> tuple[list[str], int]:
    """Corta as linhas em páginas de até `limite_tk`. Devolve (linhas da página, total de páginas)."""
    paginas: list[list[str]] = [[]]
    gasto = 0
    for linha in linhas:
        custo = tk(linha) + 1
        if paginas[-1] and gasto + custo > limite_tk:
            paginas.append([])
            gasto = 0
        paginas[-1].append(linha)
        gasto += custo
    total = len(paginas)
    if not 1 <= pagina <= total:
        raise ValueError(f"página {pagina} não existe: a leitura tem {total} página(s)")
    return paginas[pagina - 1], total


def diferenca(antes: list[str], depois: list[str]) -> tuple[list[str], list[str]]:
    """Linhas que entraram e que saíram, ignorando a renumeração dos itens."""
    def chave(linha: str) -> str:
        return _NUMERO_DO_ITEM.sub("", linha)

    restantes: dict[str, int] = {}
    for linha in antes:
        restantes[chave(linha)] = restantes.get(chave(linha), 0) + 1
    entraram = []
    for linha in depois:
        c = chave(linha)
        if restantes.get(c):
            restantes[c] -= 1
        else:
            entraram.append(linha)
    sobras = dict(restantes)
    sairam = []
    for linha in antes:
        c = chave(linha)
        if sobras.get(c):
            sobras[c] -= 1
            sairam.append(linha)
    return entraram, sairam
