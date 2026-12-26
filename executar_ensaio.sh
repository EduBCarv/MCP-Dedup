#!/usr/bin/env bash
# Executa o ensaio preliminar: para cada condição, REPETICOES repetições de
# PEDIDOS pedidos lógicos (uma repetição = um run_id = uma execução do cliente).
# Mede também a latência sem falhas pelo nginx e diretamente a uma réplica.
# No fim corre ./medir.sh, que gera o resumo, e exporta as tabelas para CSV.
#
# Resultados, na pasta RESULTADOS:
#   <condicao>.csv               uma linha por pedido lógico (ver client/ensaio.py)
#   <condicao>_trace.jsonl       registo do cliente de teste, uma linha por tentativa
#   latencia/L-<rota>.csv e L-<rota>_trace.jsonl   o mesmo, para a latência
#   logs/<condicao>.log          log do cliente, com o id JSON-RPC de cada tentativa
#   logs/<condicao>-servidores.log  chegadas, commits, respostas, acertos da cache ou do
#                                registo e operações incertas
#   execucao.log                 configuração aplicada a cada condição e progresso
#   charges.csv, registo_operacoes.csv   conteúdo das tabelas no fim da execução
#   resumo.csv, latencia.csv, medidas_v3.csv, resumo.md   medida (medir.sh)
#
# Uso:
#   ./executar_ensaio.sh
# Variáveis opcionais (valores por omissão entre parênteses):
#   CONDICOES   (as nove condições abaixo, por esta ordem)
#   REPETICOES  (30)   PEDIDOS (20)   TIMEOUT_S (2)
#   TENTATIVAS  (3)    máximo de tentativas por pedido (C-mista-1t usa sempre 1)
#   ATRASO_MS   (3000) atraso pós-commit nas condições com atraso
#   PROB_ATRASO (0.3)  probabilidade de injetar o atraso em cada chamada
#   SEMENTE     (42)   semente do sorteio do atraso nas réplicas
#   TOXICIDADE  (0.3)  probabilidade do corte depois do efeito em C-rede, por ligação
#   P_ANTES     (0.15) C-mista: proporção das tentativas cortadas antes do servidor
#   P_DEPOIS    (0.15) C-mista: proporção das tentativas cortadas depois do efeito
#   LATENCIA    (1)    1 = mede a latência sem falhas pelo nginx e direto a server-a
#   RECRIAR_BD  (1)    1 = começa com a base de dados vazia (docker compose down -v) e
#                      com um execucao.log novo;
#                      0 = mantém a base de dados e apaga só as linhas das condições
#                          que vai correr
#   RESULTADOS  (results)  pasta dos resultados; tem de ser results ou estar dentro dela
#   MEDIR       (1)    1 = exporta as tabelas e corre ./medir.sh no fim
#
# Condições (réplicas, balanceamento, falha, deduplicação):
#   C-controlo            2, alternado, nenhuma, nenhuma
#   C-atraso              2, alternado, atraso, nenhuma
#   C-rede                2, alternado, corte depois do efeito, nenhuma
#   C-atraso-cache        2, alternado, atraso, memória de cada réplica
#   C-atraso-partilhado   2, alternado, atraso, registo partilhado
#   C-cache-2r-aleatorio  2, aleatório, atraso, memória de cada réplica
#   C-cache-3r-aleatorio  3, aleatório, atraso, memória de cada réplica
#   C-mista-1t            2, alternado, corte antes ou depois, nenhuma, 1 tentativa
#   C-mista-3t            2, alternado, corte antes ou depois, nenhuma
# Fora da medida:
#   T-corte-antes         teste isolado do corte antes do servidor, com toxicidade 1.
#                         Para com erro se algum pedido chegar às réplicas ou deixar
#                         linha em charges.
#
# As réplicas são recriadas no início de cada condição, para o sorteio do atraso
# começar sempre do mesmo ponto da sequência da semente.

set -euo pipefail
cd "$(dirname "$0")"

CONDICOES=${CONDICOES:-"C-controlo C-atraso C-rede C-atraso-cache C-atraso-partilhado C-cache-2r-aleatorio C-cache-3r-aleatorio C-mista-1t C-mista-3t"}
REPETICOES=${REPETICOES:-30}
PEDIDOS=${PEDIDOS:-20}
TIMEOUT_S=${TIMEOUT_S:-2}
TENTATIVAS=${TENTATIVAS:-3}
ATRASO_MS=${ATRASO_MS:-3000}
PROB_ATRASO=${PROB_ATRASO:-0.3}
SEMENTE=${SEMENTE:-42}
TOXICIDADE=${TOXICIDADE:-0.3}
P_ANTES=${P_ANTES:-0.15}
P_DEPOIS=${P_DEPOIS:-0.15}
LATENCIA=${LATENCIA:-1}
RECRIAR_BD=${RECRIAR_BD:-1}
RESULTADOS=${RESULTADOS:-results}
MEDIR=${MEDIR:-1}

case "$RESULTADOS" in
    results/v1_* | results/v2_*)
        echo "ERRO: $RESULTADOS é o arquivo de uma versão anterior" >&2; exit 1 ;;
    results | results/*) ;;
    *)
        echo "ERRO: RESULTADOS tem de ser results ou uma pasta dentro dela" >&2; exit 1 ;;
esac

# O corte depois do efeito só conta nas ligações que o corte antes deixou passar.
TOX_DEPOIS_MISTA=$(LC_ALL=C awk -v a="$P_ANTES" -v d="$P_DEPOIS" 'BEGIN { printf "%.6f", d / (1 - a) }')

mkdir -p "$RESULTADOS/logs" "$RESULTADOS/latencia"
if [ "$RECRIAR_BD" = "1" ]; then
    : >"$RESULTADOS/execucao.log"
fi

log() {
    printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*" | tee -a "$RESULTADOS/execucao.log"
}

# Compose com todos os perfis, para apanhar também server-c e o cliente.
compose_tudo() {
    docker compose --profile cliente --profile tres-replicas "$@"
}

psql_ensaio() {
    docker compose exec -T postgres psql -U ensaio -d ensaio -v ON_ERROR_STOP=1 -qAt "$@"
}

preparar_pilha() {
    if [ "$RECRIAR_BD" = "1" ]; then
        log "a recriar a pilha com a base de dados vazia"
        compose_tudo down -v --remove-orphans
    fi
    compose_tudo build --quiet
    FAULT_DELAY_MS=0 DEDUP=nenhuma docker compose up -d --wait
}

# Valores de uma condição sem falhas; cada condição muda só o que lhe interessa.
condicao_base() {
    N_REPLICAS=2                # 2 ou 3
    UPSTREAM=alternado-2r       # ficheiro de nginx/upstream/
    ATRASO=0                    # atraso pós-commit, em ms
    DEDUP_COND=nenhuma          # nenhuma, memoria ou partilhada
    TOX_ANTES=""                # toxicidade do corte antes do servidor (upstream)
    TOX_DEPOIS=""               # toxicidade do corte depois do efeito (downstream)
    TENT_COND=$TENTATIVAS
    ARGS_CLIENTE=()
}

definir_condicao() {
    condicao_base
    case "$1" in
        C-controlo)  ;;
        C-atraso)    ATRASO=$ATRASO_MS ;;
        C-rede)      TOX_DEPOIS=$TOXICIDADE ;;
        C-atraso-cache)
            ATRASO=$ATRASO_MS; DEDUP_COND=memoria ;;
        C-atraso-partilhado)
            ATRASO=$ATRASO_MS; DEDUP_COND=partilhada ;;
        C-cache-2r-aleatorio)
            ATRASO=$ATRASO_MS; DEDUP_COND=memoria; UPSTREAM=aleatorio-2r ;;
        C-cache-3r-aleatorio)
            ATRASO=$ATRASO_MS; DEDUP_COND=memoria; UPSTREAM=aleatorio-3r; N_REPLICAS=3 ;;
        C-mista-1t)
            TOX_ANTES=$P_ANTES; TOX_DEPOIS=$TOX_DEPOIS_MISTA; TENT_COND=1 ;;
        C-mista-3t)
            TOX_ANTES=$P_ANTES; TOX_DEPOIS=$TOX_DEPOIS_MISTA ;;
        T-corte-antes)
            # Sem aquecimento: com toxicidade 1 o list_tools() inicial nunca passaria.
            TOX_ANTES=1; ARGS_CLIENTE=(--sem-aquecimento) ;;
        *) log "ERRO: condição desconhecida: $1"; exit 1 ;;
    esac
    # A chave de idempotência só é enviada quando há deduplicação.
    if [ "$DEDUP_COND" != "nenhuma" ]; then
        ARGS_CLIENTE+=(--chave-idempotencia)
    fi
}

# Aplica à pilha os valores de definir_condicao.
configurar() {
    local s v esperado toxics
    REPLICAS=(server-a server-b)
    if [ "$N_REPLICAS" = "3" ]; then
        REPLICAS+=(server-c)
    else
        compose_tudo rm -sf server-c >/dev/null 2>&1
    fi

    # --force-recreate: réplicas novas, com o gerador do atraso no início da sequência
    # e a cache vazia.
    FAULT_DELAY_MS=$ATRASO FAULT_PROB=$PROB_ATRASO FAULT_SEED=$SEMENTE DEDUP=$DEDUP_COND \
        compose_tudo up -d --wait --force-recreate --no-deps "${REPLICAS[@]}"
    esperado="$ATRASO $PROB_ATRASO $SEMENTE $DEDUP_COND "
    for s in "${REPLICAS[@]}"; do
        v=$(compose_tudo exec -T "$s" printenv FAULT_DELAY_MS FAULT_PROB FAULT_SEED DEDUP | tr '\n' ' ')
        if [ "$v" != "$esperado" ]; then
            log "ERRO: $s está com FAULT_DELAY_MS FAULT_PROB FAULT_SEED DEDUP = $v; esperado $esperado"
            exit 1
        fi
    done

    # O nginx só resolve os nomes das réplicas quando arranca; recria-se depois delas,
    # com o bloco upstream da condição. Isto também repõe o round-robin no início de
    # cada condição. O Toxiproxy reinicia sem toxics (só o proxy de toxiproxy.json).
    NGINX_UPSTREAM=$UPSTREAM docker compose up -d --wait --force-recreate --no-deps nginx
    docker compose restart toxiproxy
    sleep 2

    if [ -n "$TOX_ANTES" ]; then
        docker compose exec -T toxiproxy /toxiproxy-cli toxic add \
            -n corte_antes -t reset_peer -u --tox "$TOX_ANTES" -a timeout=0 mcp
    fi
    if [ -n "$TOX_DEPOIS" ]; then
        docker compose exec -T toxiproxy /toxiproxy-cli toxic add \
            -n corte_depois -t reset_peer -d --tox "$TOX_DEPOIS" -a timeout=0 mcp
    fi
    toxics=$(docker compose exec -T toxiproxy /toxiproxy-cli inspect mcp \
        | grep -E 'type=|stream toxics' | tr -s '\t\n ' ' ' || true)
    log "${#REPLICAS[@]} réplicas com FAULT_DELAY_MS=$ATRASO FAULT_PROB=$PROB_ATRASO FAULT_SEED=$SEMENTE" \
        "DEDUP=$DEDUP_COND; nginx: $(docker compose exec -T nginx grep -vE '^ *#' /etc/nginx/upstream.conf | tr -s '\n ' ' ')"
    log "toxics no proxy mcp: ${toxics:-nenhum}"
}

# Corre REPETICOES execuções do cliente. $1 = prefixo do run_id, $2 = CSV (no
# contentor), $3 = log, $4 = URL do servidor MCP.
correr_cliente() {
    local prefixo=$1 csv=$2 logf=$3 url=$4 i
    for i in $(seq -w 1 "$REPETICOES"); do
        # --no-deps: o cliente não pode recriar as réplicas (perderia a condição).
        docker compose run --rm --no-deps -T client \
            --run-id "$prefixo-$i" --url "$url" --pedidos "$PEDIDOS" --timeout "$TIMEOUT_S" \
            --tentativas "$TENT_COND" --csv "$csv" ${ARGS_CLIENTE[@]+"${ARGS_CLIENTE[@]}"} >>"$logf" 2>&1
        log "$(tail -n 1 "$logf" | sed -E 's/^[0-9-]+ [0-9:,]+ //')"
    done
}

executar_condicao() {
    local cond=$1
    local logf="$RESULTADOS/logs/$cond.log" logs="$RESULTADOS/logs/$cond-servidores.log"
    local inicio linhas chegadas

    definir_condicao "$cond"
    configurar

    # Expressão regular e não LIKE: 'C-atraso-%' apanharia também C-atraso-cache-NN.
    local filtro="run_id ~ '^${cond}-[0-9]+\$'"
    # O cliente acrescenta aos ficheiros; apagam-se os de uma execução anterior desta
    # condição. ${VAR:?} para o script se uma das variáveis estiver vazia.
    rm -f "${RESULTADOS:?}/${cond:?}.csv" "${RESULTADOS:?}/${cond:?}_trace.jsonl" \
        "${RESULTADOS:?}/logs/${cond:?}.log"
    psql_ensaio -c "DELETE FROM charges WHERE $filtro;"

    inicio=$(date -u +%Y-%m-%dT%H:%M:%SZ)
    log "$cond: início ($REPETICOES repetições x $PEDIDOS pedidos, timeout ${TIMEOUT_S}s, $TENT_COND tentativas)"
    correr_cliente "$cond" "/$RESULTADOS/$cond.csv" "$logf" "http://toxiproxy:8666/mcp"
    linhas=$(psql_ensaio -c "SELECT count(*) FROM charges WHERE $filtro;")

    # Logs das réplicas desta condição, guardados antes de a próxima as recriar.
    compose_tudo logs --no-color --since "$inicio" "${REPLICAS[@]}" \
        | grep -v 'GET /health' >"$logs" || true
    chegadas=$(grep -c 'chegada:' "$logs" || true)
    log "$cond: fim; linhas na tabela: $linhas; chegadas às réplicas: $chegadas" \
        "($(grep 'chegada:' "$logs" | sed -E 's/^(server-[a-c]).*/\1/' | sort | uniq -c | tr -s '\n ' ' ' || true))"

    if [ "$cond" = "T-corte-antes" ] && { [ "$linhas" != "0" ] || [ "$chegadas" != "0" ]; }; then
        log "ERRO: o corte antes do servidor deixou passar pedidos ($chegadas chegadas, $linhas linhas)"
        exit 1
    fi
}

# Latência de um tools/call sem falhas (como C-controlo), por duas rotas sem o
# Toxiproxy: pelo nginx e diretamente a server-a. O caminho do ensaio (Toxiproxy e
# nginx) já fica medido no registo de C-controlo.
medir_latencia() {
    local rota url
    condicao_base
    configurar
    for rota in nginx direto; do
        case "$rota" in
            nginx)  url="http://nginx:80/mcp" ;;
            direto) url="http://server-a:8000/mcp" ;;
        esac
        rm -f "${RESULTADOS:?}/latencia/L-${rota:?}.csv" "${RESULTADOS:?}/latencia/L-${rota:?}_trace.jsonl" \
            "${RESULTADOS:?}/logs/L-${rota:?}.log"
        psql_ensaio -c "DELETE FROM charges WHERE run_id ~ '^L-$rota-[0-9]+\$';"
        log "latência L-$rota: início ($url, $REPETICOES repetições x $PEDIDOS pedidos)"
        correr_cliente "L-$rota" "/$RESULTADOS/latencia/L-$rota.csv" "$RESULTADOS/logs/L-$rota.log" "$url"
    done
}

exportar_tabelas() {
    psql_ensaio -c "\copy (SELECT * FROM charges ORDER BY id) TO STDOUT WITH (FORMAT csv, HEADER true)" \
        >"$RESULTADOS/charges.csv"
    psql_ensaio -c "\copy (SELECT * FROM registo_operacoes ORDER BY reservada_em) TO STDOUT WITH (FORMAT csv, HEADER true)" \
        >"$RESULTADOS/registo_operacoes.csv"
    log "tabelas exportadas para $RESULTADOS/charges.csv e $RESULTADOS/registo_operacoes.csv"
}

log "ensaio: CONDICOES='$CONDICOES' REPETICOES=$REPETICOES PEDIDOS=$PEDIDOS TIMEOUT_S=$TIMEOUT_S" \
    "TENTATIVAS=$TENTATIVAS ATRASO_MS=$ATRASO_MS PROB_ATRASO=$PROB_ATRASO SEMENTE=$SEMENTE" \
    "TOXICIDADE=$TOXICIDADE P_ANTES=$P_ANTES P_DEPOIS=$P_DEPOIS (toxicidade depois: $TOX_DEPOIS_MISTA)" \
    "LATENCIA=$LATENCIA RECRIAR_BD=$RECRIAR_BD RESULTADOS=$RESULTADOS"
preparar_pilha
for cond in $CONDICOES; do
    executar_condicao "$cond"
done
if [ "$LATENCIA" = "1" ]; then
    medir_latencia
fi

# Deixa a pilha no estado normal: duas réplicas, sem atraso, toxics nem deduplicação.
condicao_base
configurar
log "ensaio: concluído"

if [ "$MEDIR" = "1" ]; then
    exportar_tabelas
    RESULTADOS=$RESULTADOS ./medir.sh
fi
