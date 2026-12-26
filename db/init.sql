-- Esquema do ensaio preliminar.
-- Cada chamada bem-sucedida da ferramenta `charge` grava uma linha nesta tabela.
-- Não há restrição UNIQUE em (run_id, request_no) de propósito: o ensaio quer
-- observar os efeitos duplicados, não impedi-los.
--
-- run_id identifica uma repetição de uma condição (por exemplo "C-atraso-07");
-- request_no é o número do pedido lógico dentro dessa repetição (1..20). Vêm no _meta
-- do pedido e só servem para medir.
-- replica é o nome da réplica que executou o efeito (REPLICA_NAME).
-- fault_injected indica se a réplica injetou o atraso pós-commit nesta chamada
-- (FAULT_DELAY_MS com probabilidade FAULT_PROB).

CREATE TABLE charges (
    id             serial PRIMARY KEY,
    run_id         text        NOT NULL,
    request_no     int         NOT NULL,
    amount_cents   int         NOT NULL,
    replica        text        NOT NULL,
    fault_injected boolean     NOT NULL DEFAULT false,
    created_at     timestamptz NOT NULL DEFAULT now()
);

-- Registo partilhado de operações (DEDUP=partilhada, v3). É comum às réplicas.
-- A chave de idempotência é gerada pelo cliente, uma por pedido lógico. A réplica
-- reserva-a (em_curso) numa transação própria, produz o efeito noutra e só depois
-- guarda o resultado (concluida). replica é a que fez a reserva.
-- Não guarda run_id nem request_no: o registo só conhece o que uma ferramenta real
-- conheceria.

CREATE TABLE registo_operacoes (
    chave        text PRIMARY KEY,
    estado       text        NOT NULL CHECK (estado IN ('em_curso', 'concluida')),
    resultado    jsonb,
    replica      text        NOT NULL,
    reservada_em timestamptz NOT NULL DEFAULT now(),
    concluida_em timestamptz,
    CHECK ((estado = 'concluida') = (resultado IS NOT NULL))
);
