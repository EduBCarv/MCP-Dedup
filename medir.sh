#!/usr/bin/env bash
# Mede os duplicados do ensaio (Passo 6).
#
# Exporta as tabelas do PostgreSQL, carrega os CSVs do cliente (C-*.csv) na tabela
# pedidos_cliente, cria as vistas de db/medida.sql, corre client/analise.py no contentor
# do cliente e gera, na pasta RESULTADOS (por omissão results):
#   charges.csv, registo_operacoes.csv   conteúdo das tabelas
#   resumo.csv       uma linha por condição (vista `resumo`)
#   latencia.csv     latência sem falhas por rota (vista `latencia`)
#   medidas_v3.csv   medidas da v3, com intervalos de confiança (client/analise.py)
#   verificacao.txt  verificações de coerência; o script termina com erro se alguma falhar
#   resumo.md        as mesmas medidas em tabelas Markdown
#
# Uso: ./medir.sh   (com a pilha a correr e depois de ./executar_ensaio.sh)

set -euo pipefail
cd "$(dirname "$0")"
RESULTADOS=${RESULTADOS:-results}

psql_ensaio() {
    docker compose exec -T postgres psql -U ensaio -d ensaio -v ON_ERROR_STOP=1 -q "$@"
}

psql_ensaio -c "\copy (SELECT * FROM charges ORDER BY id) TO STDOUT WITH (FORMAT csv, HEADER true)" \
    > "$RESULTADOS/charges.csv"
psql_ensaio -c "\copy (SELECT * FROM registo_operacoes ORDER BY reservada_em) TO STDOUT WITH (FORMAT csv, HEADER true)" \
    > "$RESULTADOS/registo_operacoes.csv"

psql_ensaio -f - < db/medida.sql

shopt -s nullglob
csvs=("$RESULTADOS"/C-*.csv)
if [ ${#csvs[@]} -eq 0 ]; then
    echo "ERRO: não há $RESULTADOS/C-*.csv; corre primeiro ./executar_ensaio.sh" >&2
    exit 1
fi
for f in "${csvs[@]}"; do
    psql_ensaio -c "\copy pedidos_cliente FROM STDIN WITH (FORMAT csv, HEADER true)" < "$f"
    echo "carregado: $f"
done

# Registos do cliente de teste usados para a latência (emenda 4): C-controlo passa
# pelo Toxiproxy e pelo nginx; L-nginx e L-direto vêm do executar_ensaio.sh.
# Cada linha JSON entra inteira numa coluna jsonb; o formato CSV com aspas e
# separador que não aparecem no JSON evita que o COPY interprete as barras.
carregar_trace() {
    local rota=$1 f=$2
    [ -f "$f" ] || { echo "aviso: falta $f (latência '$rota' fica de fora)"; return; }
    psql_ensaio -c "\copy tentativas_cliente(linha) FROM STDIN WITH (FORMAT csv, QUOTE E'\x01', DELIMITER E'\x02')" < "$f"
    psql_ensaio -c "UPDATE tentativas_cliente SET rota = '$rota' WHERE rota IS NULL;"
    echo "carregado: $f"
}
carregar_trace "toxiproxy + nginx" "$RESULTADOS/C-controlo_trace.jsonl"
carregar_trace "nginx" "$RESULTADOS/latencia/L-nginx_trace.jsonl"
carregar_trace "direto" "$RESULTADOS/latencia/L-direto_trace.jsonl"
psql_ensaio --csv -c "SELECT rota, chamadas, mediana_ms, p95_ms, chamadas_sem_primeira,
                             mediana_sem_primeira_ms, p95_sem_primeira_ms
                      FROM latencia ORDER BY ordem" > "$RESULTADOS/latencia.csv"

COLUNAS="condicao, repeticoes, pedidos_logicos, linhas, duplicados, pedidos_2_ou_mais_linhas,
         pedidos_sem_linha, duplicados_por_repeticao_media, duplicados_por_repeticao_dp,
         duplicados_por_repeticao_min, duplicados_por_repeticao_max, pct_pedidos_duplicados,
         duplicados_replica_dif_original, pct_duplicados_replica_dif_original,
         duplicados_replica_dif_anterior, pedidos_dup_com_repeticao_noutra_replica,
         pedidos_sem_resposta, pedidos_dup_com_ok, pedidos_falha_com_efeito"
psql_ensaio --csv -c "SELECT $COLUNAS FROM resumo ORDER BY ordem, condicao" > "$RESULTADOS/resumo.csv"

# Verificações e medidas da v3. O contentor é o do cliente; --no-deps não toca na pilha.
docker compose --profile cliente build --quiet client
# Se uma verificação falhar, o resumo é gerado na mesma e o script termina com erro no fim.
verificacoes_ok=1
medidas_v3=$(docker compose run --rm --no-deps -T --entrypoint python client analise.py --dir "/$RESULTADOS") \
    || verificacoes_ok=0

md() {
    psql_ensaio -At -c "SELECT linha FROM $1 ORDER BY k, linha"
}

{
    echo "# Resumo do ensaio preliminar"
    echo
    echo "Gerado por \`medir.sh\` em $(date '+%Y-%m-%d %H:%M') a partir de \`$RESULTADOS/C-*.csv\` e da tabela \`charges\`."
    echo
    echo "## Medidas da v3"
    echo
    printf '%s\n' "$medidas_v3"
    echo
    echo "## Duplicados por condição"
    echo
    md resumo_md_duplicados
    echo
    echo "- Duplicados = linhas em \`charges\` menos pedidos lógicos com pelo menos uma linha."
    echo "- Duplicados por repetição: média e desvio-padrão amostral (n - 1) sobre as repetições;"
    echo "  cada repetição tem pedidos lógicos / repetições pedidos."
    echo "- Pedidos lógicos duplicados = pedidos com 2 ou mais linhas / pedidos lógicos."
    echo
    echo "## Réplica das repetições"
    echo
    md resumo_md_replicas
    echo
    echo "- A linha original de um pedido é a primeira por ordem de \`id\`; as seguintes são os duplicados."
    echo "- \"Noutra réplica que não a original\": duplicados gravados por uma réplica diferente da que gravou"
    echo "  a linha original. A coluna seguinte compara com a tentativa imediatamente anterior."
    echo "- \"Pedidos sem resposta no cliente\": pedidos cujas tentativas falharam todas (\`esgotado\`); o"
    echo "  efeito pode existir na mesma (ver \"Pedidos sem linha\")."
    echo
    echo "## Latência de um tools/call sem falhas (C-controlo)"
    echo
    md latencia_md
    echo
    echo "- Duração do \`call_tool\` medida no cliente, só das tentativas com resposta \`ok\`, sem falhas"
    echo "  injetadas; cada pedido abre uma ligação TCP nova. A 1.ª chamada de cada repetição é a"
    echo "  primeira de um Client novo e é mais lenta; as duas últimas colunas deixam-na de fora."
    echo "- \"toxiproxy + nginx\" é o caminho do ensaio (registo de C-controlo); \"nginx\" passa só pelo"
    echo "  balanceador; \"direto\" vai a server-a sem intermediários. Base para o custo aceitável do gateway."
} > "$RESULTADOS/resumo.md"

echo "gerado em $RESULTADOS: resumo.csv, latencia.csv, medidas_v3.csv, verificacao.txt, resumo.md, charges.csv, registo_operacoes.csv"
if [ "$verificacoes_ok" = "0" ]; then
    echo "ERRO: há verificações que falharam; ver $RESULTADOS/verificacao.txt" >&2
    exit 1
fi
