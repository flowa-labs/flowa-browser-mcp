"""Servidor HTTP local das páginas de teste, com rotas de API para os testes de rede."""
from __future__ import annotations

import errno
import json
import mimetypes
import socket
import sys
import threading
import time
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import ambiente


@dataclass(frozen=True)
class Pedido:
    """Um pedido recebido pelo servidor, para o teste conferir o que a página mandou."""

    metodo: str
    caminho: str
    parametros: dict
    corpo: str


class _ServidorHTTP(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        """O navegador fecha conexões no meio (aba fechada, navegação): isso não é erro do teste."""
        if isinstance(sys.exc_info()[1], ConnectionError):
            return
        super().handle_error(request, client_address)


class _ServidorHTTPv6(_ServidorHTTP):
    address_family = socket.AF_INET6


class ServidorDePaginas:
    """Serve `pasta` e as rotas de /api/ em 127.0.0.1 e, na mesma porta, em ::1.

    `localhost` pode resolver para qualquer um dos dois endereços: escutar nos
    dois garante que a outra origem chega sempre a este servidor.
    """

    def __init__(self, pasta: Path):
        self.pasta = pasta.resolve()
        self.porta = 0
        self._pedidos: list[Pedido] = []
        self._trava = threading.Lock()
        self._servidores: list[_ServidorHTTP] = []
        self._linhas: list[threading.Thread] = []

    # --- ciclo de vida ---
    def iniciar(self) -> "ServidorDePaginas":
        tratador = type("Tratador", (_Tratador,), {"dono": self})
        self._servidores = self._abrir_nos_dois_enderecos(tratador)
        self.porta = self._servidores[0].server_address[1]
        for servidor in self._servidores:
            linha = threading.Thread(target=servidor.serve_forever, name="servidor-paginas", daemon=True)
            linha.start()
            self._linhas.append(linha)
        return self

    def encerrar(self) -> None:
        for servidor in self._servidores:
            servidor.shutdown()
            servidor.server_close()
        for linha in self._linhas:
            linha.join(timeout=ambiente.PRAZO_PARA_ENCERRAR_S)

    @staticmethod
    def _abrir_nos_dois_enderecos(tratador) -> list[_ServidorHTTP]:
        for _ in range(ambiente.TENTATIVAS_DE_PORTA):
            v4 = _ServidorHTTP((ambiente.HOST_DAS_PAGINAS, 0), tratador)
            try:
                v6 = _ServidorHTTPv6((ambiente.HOST_IPV6_DAS_PAGINAS, v4.server_address[1]), tratador)
            except OSError as erro:
                if erro.errno == errno.EADDRINUSE:  # a porta está ocupada em ::1: tentar outra
                    v4.server_close()
                    continue
                return [v4]  # máquina sem IPv6 local: localhost só resolve para 127.0.0.1
            return [v4, v6]
        raise RuntimeError("não achei uma porta livre em 127.0.0.1 e ::1 ao mesmo tempo")

    # --- endereços ---
    def url(self, nome: str) -> str:
        return f"http://{ambiente.HOST_DAS_PAGINAS}:{self.porta}/{nome}"

    def url_outra_origem(self, nome: str) -> str:
        return f"http://{ambiente.HOST_DE_OUTRA_ORIGEM}:{self.porta}/{nome}"

    # --- registro dos pedidos ---
    def registrar(self, pedido: Pedido) -> None:
        with self._trava:
            self._pedidos.append(pedido)

    def pedidos(self) -> list[Pedido]:
        with self._trava:
            return list(self._pedidos)

    def pedidos_da_api(self) -> list[Pedido]:
        return [p for p in self.pedidos() if p.caminho.startswith(ambiente.PREFIXO_DA_API)]

    def esquecer_pedidos(self) -> None:
        with self._trava:
            self._pedidos.clear()


class _Tratador(BaseHTTPRequestHandler):
    dono: ServidorDePaginas

    def log_message(self, formato, *args):  # silêncio: o registro fica em `dono.pedidos()`
        pass

    def do_GET(self):
        self._atender("GET")

    def do_POST(self):
        self._atender("POST")

    # --- roteamento ---
    def _atender(self, metodo: str) -> None:
        partes = urlsplit(self.path)
        caminho = unquote(partes.path)
        parametros = {k: v[0] if len(v) == 1 else v for k, v in parse_qs(partes.query).items()}
        tamanho = int(self.headers.get("Content-Length") or 0)
        corpo = self.rfile.read(tamanho).decode("utf-8", "replace") if tamanho else ""
        self.dono.registrar(Pedido(metodo, caminho, parametros, corpo))

        if caminho.startswith(ambiente.PREFIXO_DA_API):
            self._atender_api(metodo, caminho[len(ambiente.PREFIXO_DA_API):], parametros, corpo)
        elif caminho == ambiente.CAMINHO_DO_FAVICON:
            self._responder(HTTPStatus.NO_CONTENT, b"", "image/x-icon")
        elif metodo == "GET":
            self._atender_arquivo(caminho)
        else:
            self._responder_json(HTTPStatus.METHOD_NOT_ALLOWED, {"erro": f"{metodo} não vale para arquivo"})

    def _atender_api(self, metodo: str, rota: str, parametros: dict, corpo: str) -> None:
        if rota == "eco" and metodo == "GET":
            self._responder_json(HTTPStatus.OK, {"metodo": metodo, "parametros": parametros})
        elif rota == "eco" and metodo == "POST":
            self._responder_json(HTTPStatus.OK, {
                "metodo": metodo,
                "parametros": parametros,
                "tipo": self.headers.get("Content-Type", ""),
                "corpo": corpo,
            })
        elif rota == "erro" and metodo == "GET":
            self._responder_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"erro": "falha simulada pelo servidor de teste"})
        elif rota == "lento" and metodo == "GET":
            self._atender_lento(parametros)
        else:
            self._responder_json(HTTPStatus.NOT_FOUND, {"erro": f"rota desconhecida: {metodo} {rota}"})

    def _atender_lento(self, parametros: dict) -> None:
        try:
            espera_ms = int(parametros.get("ms", ""))
        except (TypeError, ValueError):
            espera_ms = -1
        if not 0 <= espera_ms <= ambiente.ESPERA_MAXIMA_DA_ROTA_LENTA_MS:
            self._responder_json(HTTPStatus.BAD_REQUEST, {
                "erro": f"ms precisa ser um inteiro de 0 a {ambiente.ESPERA_MAXIMA_DA_ROTA_LENTA_MS}",
            })
            return
        time.sleep(espera_ms / 1000)  # é o comportamento da rota, não uma espera do teste
        self._responder_json(HTTPStatus.OK, {"esperou_ms": espera_ms})

    def _atender_arquivo(self, caminho: str) -> None:
        arquivo = (self.dono.pasta / caminho.lstrip("/")).resolve()
        if not arquivo.is_relative_to(self.dono.pasta) or not arquivo.is_file():
            self._responder_json(HTTPStatus.NOT_FOUND, {"erro": f"arquivo não encontrado: {caminho}"})
            return
        tipo = mimetypes.guess_type(arquivo.name)[0] or "application/octet-stream"
        if tipo.startswith("text/"):
            tipo += "; charset=utf-8"
        self._responder(HTTPStatus.OK, arquivo.read_bytes(), tipo)

    # --- respostas ---
    def _responder_json(self, status: HTTPStatus, objeto: dict) -> None:
        corpo = json.dumps(objeto, ensure_ascii=False).encode("utf-8")
        self._responder(status, corpo, "application/json; charset=utf-8")

    def _responder(self, status: HTTPStatus, corpo: bytes, tipo: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)
