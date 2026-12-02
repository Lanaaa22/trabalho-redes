"""
Módulo de Protocolo da Camada de Aplicação — HelpDesk-TCP (Esqueleto do Aluno).

Objetivo (Critérios C02 e C03 da Rubrica):
- Resolver o problema do transporte TCP como fluxo contínuo de bytes (byte-stream)
  implementando enquadramento explícito (Length-Prefix Framing) com cabeçalho de
  4 bytes em ordem de rede (Big-Endian / "!I") + payload JSON em UTF-8.
"""

import json
import socket
import struct
from typing import Any, Dict, Optional

# Constantes de enquadramento (4 bytes unsigned int em Network Byte Order)
HEADER_FORMAT = "!I"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)

# Limite máximo de tamanho por mensagem (1 MiB) para evitar abuso de memória
MAX_MSG_SIZE = 1024 * 1024

# Códigos de estado padronizados da camada de aplicação
STATUS_OK = 200
STATUS_CREATED = 201
STATUS_BAD_REQUEST = 400
STATUS_UNAUTHORIZED = 401
STATUS_NOT_FOUND = 404


class ErroProtocolo(Exception):
    """Exceção lançada quando um quadro viola as regras do protocolo."""
    pass


# junta e remonta no buffer
def recv_exact(sock: socket.socket, num_bytes: int) -> Optional[bytes]:
    buffer = bytearray()
    # enquanto não tiver todos os dados não estão no buffer, continua lendo os dados
    while len(buffer) < num_bytes:
        # pede ao socket o que falta para completar o buffer
        pedaco = sock.recv(num_bytes - len(buffer))
        # fica "True" quando o outro lado fechar a conexão
        if not pedaco:
            #encerramento normal e avisa ao servidor que fechou
            if len(buffer) == 0:
                return None
            elif len(buffer) > 0:
                # conexão fechou, mas faltaram bytes
                raise ErroProtocolo("Conexão fechada prematuramente")
        # coloca o pedaço no buffer
        buffer.extend(pedaco)
    # converte o bytearray para bytes e retorna
    return bytes(buffer) 


def enviar_mensagem(sock: socket.socket, payload: Dict[str, Any]) -> None:
    """
    Serializa um dicionário Python em JSON UTF-8, adiciona o cabeçalho de 4 bytes
    com o tamanho do payload (`struct.pack("!I", tamanho)`) e envia via `sendall`.
    """
    # converte o payload para string
    texto_json = json.dumps(payload, ensure_ascii=False)
    # codifica em bytes UTF-8
    corpo = texto_json.encode("utf-8")
    #validar se o tamanho nao ultrapassa MAX_MSG_SIZE
    tamanho = len(corpo)
    if tamanho > MAX_MSG_SIZE or tamanho == 0:
        raise ErroProtocolo("Mensagem muito grande ou vazia")
    # cria cabeçalho de 4 bytes
    cabecalho = struct.pack(HEADER_FORMAT, tamanho)
    # envia cabeçalho + corpo
    sock.sendall(cabecalho + corpo)


def receber_mensagem(sock: socket.socket) -> Optional[Dict[str, Any]]:
    """
    Lê um quadro completo do socket TCP e desserializa o JSON para dicionário.

    Retorno esperado:
        - `dict`: mensagem JSON decodificada.
        - `None`: quando a conexão for encerrada de forma limpa (EOF).

    Exceções:
        - `ErroProtocolo`: se o tamanho for inválido (0 ou > MAX_MSG_SIZE) ou o JSON for inválido.
    """

    # ler os 4 bytes do cabeçalho
    cabecalho = recv_exact(sock, HEADER_SIZE)
    if cabecalho is None:
        return None
    # transforma os 4 bytes em numero inteiro
    (tamanho,) = struct.unpack(HEADER_FORMAT, cabecalho)

    # valida tamanho
    if tamanho == 0 or tamanho > MAX_MSG_SIZE:
        raise ErroProtocolo("tamanho inválido")

    corpo = recv_exact(sock, tamanho)
    if corpo is None:
        raise ErroProtocolo("Conexão encerrada prematuramente.")

    try:
        texto_json = corpo.decode("utf-8")
        dados = json.loads(texto_json)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ErroProtocolo(f"JSON ou UTF-8 inválido: {exc}") from exc

    if not isinstance(dados, dict):
        raise ErroProtocolo("A mensagem JSON deve ser um objeto (dicionário)")

    return dados
    
