"""Servidor MCP do ensaio preliminar.

Expõe uma única ferramenta, `charge`, com um efeito real e não idempotente:
cada chamada insere uma linha na tabela `charges` e faz COMMIT. Por omissão o
servidor não deduplica nada; é isso que o ensaio quer observar.

A ferramenta só recebe `amount_cents`. O resto vem no `_meta` do pedido:
  ensaio/medida              {"run_id", "request_no"}: identifica o pedido lógico para
                             a medida. Serve para gravar a linha em `charges` e para os
                             logs. O servidor NÃO a pode usar para reconhecer
                             repetições: uma ferramenta real não a teria.
  ensaio/chave-idempotencia  chave gerada pelo cliente, igual em todas as tentativas do
                             mesmo pedido lógico. Só é lida com deduplicação ligada e é
                             a única coisa que identifica uma repetição.

Variáveis de ambiente:
  DATABASE_URL    ligação ao PostgreSQL (obrigatória)
  REPLICA_NAME    nome desta réplica, gravado em cada linha e devolvido ao cliente
  FAULT_DELAY_MS  se > 0, espera este tempo DEPOIS do commit e antes de responder,
                  em cada chamada com probabilidade FAULT_PROB
  FAULT_PROB      probabilidade de injetar o atraso numa chamada (por omissão 0.3)
  FAULT_SEED      semente do gerador aleatório (por omissão 42). Cada réplica usa
                  a semente combinada com o seu nome, para que as duas não sigam a
                  mesma sequência; a mesma réplica com a mesma semente, recriada,
                  repete a sequência de decisões
  DEDUP           deduplicação pela chave de idempotência (por omissão "nenhuma"):
                    nenhuma     não deduplica
                    memoria     cache em memória deste processo; cada réplica tem a sua
                                e nada é partilhado
                    partilhada  registo na tabela registo_operacoes, comum às réplicas
                  Com memoria ou partilhada, um pedido sem chave é recusado com erro.

Serve-se com uvicorn (ver Dockerfile): `uvicorn server:app`.
"""

import logging
import os
import random
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import TypedDict

import anyio
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings

DATABASE_URL = os.environ["DATABASE_URL"]
REPLICA_NAME = os.environ.get("REPLICA_NAME", "replica-desconhecida")
FAULT_DELAY_MS = int(os.environ.get("FAULT_DELAY_MS", "0"))
FAULT_PROB = float(os.environ.get("FAULT_PROB", "0.3"))
FAULT_SEED = os.environ.get("FAULT_SEED", "42")
DEDUP = os.environ.get("DEDUP", "nenhuma")
if DEDUP not in ("nenhuma", "memoria", "partilhada"):
    raise SystemExit(f"DEDUP inválido: {DEDUP!r} (nenhuma, memoria ou partilhada)")

# Nomes das chaves de `_meta`. A especificação 2026-07-28 (Basic, `_meta`) pede um
# prefixo de etiquetas separadas por pontos, seguido de "/", e reserva os prefixos em
# que a segunda etiqueta é "modelcontextprotocol" ou "mcp". "ensaio/" cumpre as regras
# obrigatórias; o DNS invertido (com.exemplo/) é só recomendado.
META_MEDIDA = "ensaio/medida"
META_CHAVE = "ensaio/chave-idempotencia"

# Com o registo partilhado, quanto se espera por uma operação que outra tentativa
# reservou e ainda não concluiu, e de quanto em quanto tempo se consulta o registo.
ESPERA_EM_CURSO_S = 1.0
INTERVALO_CONSULTA_S = 0.05

# Gerador com semente: a decisão de injetar o atraso é reproduzível. Só é consultado
# quando FAULT_DELAY_MS > 0 e a chamada faz INSERT em charges (não nos acertos da cache
# ou do registo).
_rng = random.Random(f"{FAULT_SEED}:{REPLICA_NAME}")

log = logging.getLogger("ensaio.server")


@dataclass
class AppContext:
    pool: AsyncConnectionPool


@asynccontextmanager
async def app_lifespan(server: MCPServer) -> AsyncIterator[AppContext]:
    # O lifespan corre uma vez por processo, por isso o pool é partilhado por
    # todos os pedidos que esta réplica atende.
    pool = AsyncConnectionPool(DATABASE_URL, min_size=1, max_size=10, open=False)
    await pool.open(wait=True)
    log.info("réplica %s pronta (FAULT_DELAY_MS=%d, FAULT_PROB=%s, FAULT_SEED=%s, DEDUP=%s)",
             REPLICA_NAME, FAULT_DELAY_MS, FAULT_PROB, FAULT_SEED, DEDUP)
    try:
        yield AppContext(pool=pool)
    finally:
        await pool.close()


# O nome do servidor é igual em todas as réplicas: são cópias da mesma imagem.
mcp = MCPServer("ensaio-cobrancas", lifespan=app_lifespan)


class ChargeResult(TypedDict):
    charge_id: int
    replica: str


# DEDUP=memoria: cache local deste processo, chave de idempotência -> resultado.
# É de propósito ingénua: não é partilhada entre réplicas, perde-se ao reiniciar e
# não protege contra dois pedidos iguais em simultâneo.
_cache: dict[str, ChargeResult] = {}


async def reservar(pool: AsyncConnectionPool, chave: str) -> bool:
    """Reserva a chave no registo partilhado. Devolve False se já lá estava."""
    # Transação própria, fechada antes do efeito. A reserva e o efeito não ficam na
    # mesma transação de propósito: num caso real o efeito acontece num sistema
    # externo (um pagamento, um email) e essa atomicidade não existe.
    async with pool.connection() as conn:
        async with conn.transaction():
            cur = await conn.execute(
                "INSERT INTO registo_operacoes (chave, estado, replica) VALUES (%s, 'em_curso', %s)"
                " ON CONFLICT (chave) DO NOTHING",
                (chave, REPLICA_NAME),
            )
            return cur.rowcount == 1


async def concluir(pool: AsyncConnectionPool, chave: str, resultado: ChargeResult) -> None:
    """Guarda o resultado no registo partilhado e passa a operação a concluída."""
    async with pool.connection() as conn:
        async with conn.transaction():
            await conn.execute(
                "UPDATE registo_operacoes SET estado = 'concluida', resultado = %s, concluida_em = now()"
                " WHERE chave = %s",
                (Jsonb(resultado), chave),
            )


async def resultado_registado(pool: AsyncConnectionPool, chave: str) -> ChargeResult | None:
    """Resultado de uma operação já reservada; None se continuar em curso após a espera."""
    limite = anyio.current_time() + ESPERA_EM_CURSO_S
    while True:
        async with pool.connection() as conn:
            cur = await conn.execute(
                "SELECT estado, resultado FROM registo_operacoes WHERE chave = %s", (chave,)
            )
            estado, resultado = await cur.fetchone()
        if estado == "concluida":
            return resultado
        if anyio.current_time() >= limite:
            return None
        await anyio.sleep(INTERVALO_CONSULTA_S)


@mcp.tool()
async def charge(amount_cents: int, ctx: Context[AppContext]) -> ChargeResult:
    """Grava uma cobrança e devolve o id da linha e a réplica que a gravou."""
    pool = ctx.request_context.lifespan_context.pool
    meta = ctx.request_context.meta or {}

    # Só para a medida: colunas de `charges` e linhas de log. Não entra em nenhuma
    # decisão; em particular, não serve para reconhecer repetições.
    medida = meta.get(META_MEDIDA)
    if not isinstance(medida, dict) or "run_id" not in medida or "request_no" not in medida:
        raise ToolError(f"falta {META_MEDIDA} em _meta (run_id e request_no)")
    run_id, request_no = str(medida["run_id"]), int(medida["request_no"])
    pedido = f"jsonrpc_id={ctx.request_id} run_id={run_id} request_no={request_no}"
    log.info("chegada: %s", pedido)

    # Se faltar a chave, recusa. Não se deriva uma identidade a partir dos argumentos:
    # isso fica para o protótipo da dissertação.
    chave = None
    if DEDUP != "nenhuma":
        chave = meta.get(META_CHAVE)
        if not isinstance(chave, str) or not chave:
            log.info("recusada: %s sem chave de idempotência", pedido)
            raise ToolError(f"falta {META_CHAVE} em _meta")

    # Repetição conhecida: devolve o resultado guardado, sem novo INSERT em charges.
    # Não houve efeito, por isso também não há atraso.
    if DEDUP == "memoria":
        anterior = _cache.get(chave)
        if anterior is not None:
            log.info("cache: %s -> charge_id=%d (sem INSERT)", pedido, anterior["charge_id"])
            return anterior
    elif DEDUP == "partilhada" and not await reservar(pool, chave):
        anterior = await resultado_registado(pool, chave)
        if anterior is None:
            # Outra tentativa reservou a chave e não concluiu: não se sabe se o efeito
            # aconteceu. Não se repete o efeito; diz-se ao cliente que é incerto.
            log.info("incerta: %s operação em curso há mais de %s s (sem INSERT)", pedido, ESPERA_EM_CURSO_S)
            raise ToolError("operação incerta: a tentativa anterior não foi concluída; o efeito pode ter acontecido")
        log.info("registo: %s -> charge_id=%d (sem INSERT)", pedido, anterior["charge_id"])
        return anterior

    # A decisão de injetar o atraso é tomada antes do INSERT, para ficar gravada na
    # própria linha (fault_injected).
    injetar = FAULT_DELAY_MS > 0 and _rng.random() < FAULT_PROB

    # 1. Efeito real: INSERT e COMMIT. A transação fecha (commit) ao sair do bloco.
    #    Com o registo partilhado, se esta réplica falhar entre a reserva e concluir(),
    #    a operação fica em_curso e as repetições recebem o erro de operação incerta.
    async with pool.connection() as conn:
        async with conn.transaction():
            cur = await conn.execute(
                "INSERT INTO charges (run_id, request_no, amount_cents, replica, fault_injected)"
                " VALUES (%s, %s, %s, %s, %s) RETURNING id",
                (run_id, request_no, amount_cents, REPLICA_NAME, injetar),
            )
            row = await cur.fetchone()
    charge_id = row[0]
    log.info("commit: %s charge_id=%d fault_injected=%s", pedido, charge_id, injetar)
    resultado: ChargeResult = {"charge_id": charge_id, "replica": REPLICA_NAME}
    # Guardado logo a seguir ao commit, antes do atraso: se o handler for cancelado
    # durante a espera, a repetição encontra o resultado.
    if DEDUP == "memoria":
        _cache[chave] = resultado
    elif DEDUP == "partilhada":
        await concluir(pool, chave, resultado)

    # 2. Falha injetada: só depois do commit, e só nas chamadas sorteadas. Se o
    #    cliente desistir durante esta espera, o SDK cancela o handler, mas a linha
    #    já está gravada.
    if injetar:
        await anyio.sleep(FAULT_DELAY_MS / 1000)

    # 3. Resposta: id da linha e nome da réplica.
    log.info("resposta: jsonrpc_id=%s charge_id=%d", ctx.request_id, charge_id)
    return resultado


@mcp.custom_route("/health", methods=["GET"])
async def health(request: Request) -> Response:
    return JSONResponse({"status": "ok", "replica": REPLICA_NAME})


# Atrás do nginx e do Toxiproxy o cabeçalho Host não é localhost, e a proteção
# contra DNS rebinding rejeitaria todos os pedidos com 421. A documentação do SDK
# (Deploy & scale) indica desligá-la quando um proxy controla o Host.
app = mcp.streamable_http_app(
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)
