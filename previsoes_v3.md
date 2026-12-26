# Valores esperados para a v3

Escrito antes do piloto e da execução completa da v3, para se poder ver que as
previsões são anteriores aos resultados. A única alteração, também anterior à execução
completa, foi a correção de um valor e o registo da semente, ambos assinalados abaixo.
Não se altera depois disso.

Os valores resultam de um modelo simples: cada tentativa falha com uma probabilidade
fixa, de forma independente das outras. São para 600 pedidos por condição
(30 repetições de 20).

| Condição | Pedidos duplicados | Linhas a mais | Pedidos sem efeito | Falhou para o cliente, mas com efeito |
|---|---:|---:|---:|---:|
| C-controlo | 0 % | 0 | 0 | 0 |
| C-atraso e C-rede | 30 % | 234 | 0 | 16 |
| C-atraso-cache | 30 % | 180 | 0 | 0 |
| C-atraso-partilhado | 0 % | 0 | 0 | 0 |
| C-cache-2r-aleatorio | 15 % | 90 | 0 | 0 |
| C-cache-3r-aleatorio | 20 % | 132 (corrigido, ver nota) | 0 | 4 |
| C-mista-1t | 0 % | 0 | 90 | 90 |
| C-mista-3t | 17 % | 111 | 2 | 14 |

Nota sobre a correção: a primeira versão da tabela tinha 133 linhas a mais em
C-cache-3r-aleatorio. Foi um erro de contas e não uma mudança do modelo, que dá 132:
600 × 0,3 × 2/3 = 120 na segunda tentativa, mais 120 × 0,3 × 1/3 = 12 na terceira. A
correção foi feita depois do piloto e antes da execução completa.

Proporção das segundas tentativas que a cache ou o registo apanham:

| Condição | Esperado |
|---|---:|
| C-atraso-cache | 0 (a segunda tentativa vai sempre para a outra réplica) |
| C-cache-2r-aleatorio | cerca de 1/2 |
| C-cache-3r-aleatorio | cerca de 1/3 |
| C-atraso-partilhado | 1 |

Parâmetros do modelo: probabilidade de falha de 0,3 por tentativa, até 3 tentativas
(1 em C-mista-1t). Nas condições mistas, 0,15 das tentativas falham antes de chegar ao
servidor e 0,15 depois do efeito. No balanceamento alternado, tentativas seguidas vão
para réplicas diferentes; no aleatório, cada tentativa vai para qualquer réplica com a
mesma probabilidade.

## Semente do atraso na execução completa

A execução completa usa SEMENTE=2026 em todas as condições com atraso (C-atraso,
C-atraso-cache, C-atraso-partilhado, C-cache-2r-aleatorio e C-cache-3r-aleatorio). A v2 e
o piloto da v3 usaram a 42.

Motivo: com a 42, C-atraso e C-atraso-cache repetem a sequência de atrasos da v2. No
piloto, os 40 pedidos de cada uma tiveram os mesmos resultados, tentativa a tentativa, que
os primeiros 40 da v2. A execução completa daria outra vez os números da v2, o que não
seria uma confirmação nova. Com outra semente, os sorteios são independentes dos da v2.

A 2026 foi escolhida antes da execução completa, sem experimentar outras sementes e sem ver
que resultados dava. Não se troca depois, seja qual for o resultado.

A semente só controla o atraso. Os cortes do Toxiproxy e a escolha da réplica no
balanceamento aleatório do nginx não têm semente fixa, por isso não se repetem de uma
execução para a outra. As condições com atraso partilham a semente entre si, por isso os
seus resultados não são independentes uns dos outros. O bootstrap dos intervalos de
confiança tem uma semente própria (42, em client/analise.py), que não interfere no ensaio.
