# Resumo do ensaio preliminar

Gerado por `medir.sh` em 2026-12-26 18:25 a partir de `results/C-*.csv` e da tabela `charges`.

## Medidas da v3

Observado / esperado (previsoes_v3.md):

| Condição | Pedidos duplicados (IC 95 %) | Linhas a mais | Pedidos sem efeito | Falhou para o cliente, mas com efeito | Segundas tentativas apanhadas |
|---|---:|---:|---:|---:|---:|
| C-controlo | 0,0 % (0,0 a 0,0) / 0 % | 0 / 0 | 0 / 0 | 0 / 0 | - |
| C-atraso | 31,8 % (28,7 a 35,2) / 30 % | 252 / 234 | 0 / 0 | 15 / 16 | - |
| C-rede | 30,7 % (27,0 a 34,5) / 30 % | 241 / 234 | 0 / 0 | 12 / 16 | - |
| C-atraso-cache | 32,0 % (28,0 a 36,5) / 30 % | 192 / 180 | 0 / 0 | 0 / 0 | 0,0 % / 0,0 % |
| C-atraso-partilhado | 0,0 % (0,0 a 0,0) / 0 % | 0 / 0 | 0 / 0 | 0 / 0 | 100,0 % / 100,0 % |
| C-cache-2r-aleatorio | 16,8 % (13,8 a 20,0) / 15 % | 101 / 90 | 0 / 0 | 0 / 0 | 46,8 % / 50,0 % |
| C-cache-3r-aleatorio | 22,3 % (19,7 a 25,2) / 20 % | 147 / 132 | 0 / 0 | 1 / 4 | 33,0 % / 33,3 % |
| C-mista-1t | 0,0 % (0,0 a 0,0) / 0 % | 0 / 0 | 102 / 90 | 93 / 90 | - |
| C-mista-3t | 16,3 % (13,3 a 19,5) / 17 % | 109 / 111 | 3 / 2 | 14 / 14 | - |

| Condição mista | Tentativas | Cortes antes (esperado 15 %) | Cortes depois (esperado 15 %) |
|---|---:|---:|---:|
| C-mista-1t | 600 | 102 (17,0 %) | 93 (15,5 %) |
| C-mista-3t | 817 | 111 (13,6 %) | 123 (15,1 %) |

| Condição | Pedidos duplicados (IC 95 %) | Linhas a mais | Pedidos sem efeito | % sem efeito (IC 95 %) | Duplicados com `ok` no cliente | Falhou para o cliente, mas com efeito |
|---|---:|---:|---:|---:|---:|---:|
| C-controlo | 0,0 % (0,0 a 0,0) | 0 | 0 | 0,0 % (0,0 a 0,0) | 0 de 0 | 0 |
| C-atraso | 31,8 % (28,7 a 35,2) | 252 | 0 | 0,0 % (0,0 a 0,0) | 176 de 191 | 15 |
| C-rede | 30,7 % (27,0 a 34,5) | 241 | 0 | 0,0 % (0,0 a 0,0) | 172 de 184 | 12 |
| C-atraso-cache | 32,0 % (28,0 a 36,5) | 192 | 0 | 0,0 % (0,0 a 0,0) | 192 de 192 | 0 |
| C-atraso-partilhado | 0,0 % (0,0 a 0,0) | 0 | 0 | 0,0 % (0,0 a 0,0) | 0 de 0 | 0 |
| C-cache-2r-aleatorio | 16,8 % (13,8 a 20,0) | 101 | 0 | 0,0 % (0,0 a 0,0) | 101 de 101 | 0 |
| C-cache-3r-aleatorio | 22,3 % (19,7 a 25,2) | 147 | 0 | 0,0 % (0,0 a 0,0) | 133 de 134 | 1 |
| C-mista-1t | 0,0 % (0,0 a 0,0) | 0 | 102 | 17,0 % (14,2 a 20,0) | 0 de 0 | 93 |
| C-mista-3t | 16,3 % (13,3 a 19,5) | 109 | 3 | 0,5 % (0,0 a 1,0) | 91 de 98 | 14 |

| Condição | Tentativas | Timeouts | Cortes antes / depois | Acertos da cache ou do registo | Operações incertas | Segundas tentativas apanhadas | Chegadas a a / b / c |
|---|---:|---:|---:|---:|---:|---:|---:|
| C-controlo | 600 | 0 | 0 / 0 | - | - | - | 300 / 300 / - |
| C-atraso | 852 | 267 | 0 / 0 | - | - | - | 425 / 427 / - |
| C-rede | 841 | 0 | 0 / 253 | - | - | - | 420 / 421 / - |
| C-atraso-cache | 858 | 258 | 0 / 0 | 66 | 0 | 0 de 192 (0,0 %) | 425 / 433 / - |
| C-atraso-partilhado | 793 | 193 | 0 / 0 | 193 | 0 | 193 de 193 (100,0 %) | 396 / 397 / - |
| C-cache-2r-aleatorio | 824 | 224 | 0 / 0 | 123 | 0 | 89 de 190 (46,8 %) | 421 / 403 / - |
| C-cache-3r-aleatorio | 848 | 249 | 0 / 0 | 101 | 0 | 66 de 200 (33,0 %) | 282 / 297 / 269 |
| C-mista-1t | 600 | 0 | 102 / 93 | - | - | - | 253 / 245 / - |
| C-mista-3t | 817 | 0 | 111 / 123 | - | - | - | 353 / 353 / - |

- Pedidos sem efeito: pedidos lógicos sem nenhuma linha em `charges`.
- Falhou para o cliente, mas com efeito: o cliente não recebeu `ok` e há pelo menos uma linha.
- IC 95 %: bootstrap de percentis sobre as repetições, 10000 reamostragens, semente
  42. Um intervalo de 0 a 0 só diz que não se observou nenhum caso; não prova que não
  possa acontecer.
- Segundas tentativas apanhadas: a segunda tentativa do pedido encontrou o resultado guardado.
- Corte antes: a tentativa falhou e não há registo da sua chegada a nenhuma réplica. Corte depois:
  falhou, mas chegou. As percentagens são sobre o total de tentativas.

## Duplicados por condição

| Condição | Repetições | Pedidos lógicos | Linhas em `charges` | Duplicados | Duplicados por repetição (média ± dp) | Pedidos com 2+ linhas | Pedidos lógicos duplicados | Pedidos sem linha |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C-controlo | 30 | 600 | 600 | 0 | 0,00 ± 0,00 | 0 | 0,0 % | 0 |
| C-atraso | 30 | 600 | 852 | 252 | 8,40 ± 3,08 | 191 | 31,8 % | 0 |
| C-rede | 30 | 600 | 841 | 241 | 8,03 ± 2,77 | 184 | 30,7 % | 0 |
| C-atraso-cache | 30 | 600 | 792 | 192 | 6,40 ± 2,39 | 192 | 32,0 % | 0 |
| C-atraso-partilhado | 30 | 600 | 600 | 0 | 0,00 ± 0,00 | 0 | 0,0 % | 0 |
| C-cache-2r-aleatorio | 30 | 600 | 701 | 101 | 3,37 ± 1,73 | 101 | 16,8 % | 0 |
| C-cache-3r-aleatorio | 30 | 600 | 747 | 147 | 4,90 ± 1,54 | 134 | 22,3 % | 0 |
| C-mista-1t | 30 | 600 | 498 | 0 | 0,00 ± 0,00 | 0 | 0,0 % | 102 |
| C-mista-3t | 30 | 600 | 706 | 109 | 3,63 ± 1,88 | 98 | 16,3 % | 3 |

- Duplicados = linhas em `charges` menos pedidos lógicos com pelo menos uma linha.
- Duplicados por repetição: média e desvio-padrão amostral (n - 1) sobre as repetições;
  cada repetição tem pedidos lógicos / repetições pedidos.
- Pedidos lógicos duplicados = pedidos com 2 ou mais linhas / pedidos lógicos.

## Réplica das repetições

| Condição | Duplicados | Noutra réplica que não a original | Noutra réplica que não a da tentativa anterior | Pedidos duplicados com alguma repetição noutra réplica | Pedidos sem resposta no cliente |
|---|---:|---:|---:|---:|---:|
| C-controlo | 0 | 0 (-) | 0 | 0 de 0 | 0 |
| C-atraso | 252 | 191 (75,8 %) | 252 | 191 de 191 | 15 |
| C-rede | 241 | 184 (76,3 %) | 241 | 184 de 184 | 12 |
| C-atraso-cache | 192 | 192 (100,0 %) | 192 | 192 de 192 | 0 |
| C-atraso-partilhado | 0 | 0 (-) | 0 | 0 de 0 | 0 |
| C-cache-2r-aleatorio | 101 | 101 (100,0 %) | 101 | 101 de 101 | 0 |
| C-cache-3r-aleatorio | 147 | 147 (100,0 %) | 147 | 134 de 134 | 1 |
| C-mista-1t | 0 | 0 (-) | 0 | 0 de 0 | 195 |
| C-mista-3t | 109 | 98 (89,9 %) | 109 | 98 de 98 | 17 |

- A linha original de um pedido é a primeira por ordem de `id`; as seguintes são os duplicados.
- "Noutra réplica que não a original": duplicados gravados por uma réplica diferente da que gravou
  a linha original. A coluna seguinte compara com a tentativa imediatamente anterior.
- "Pedidos sem resposta no cliente": pedidos cujas tentativas falharam todas (`esgotado`); o
  efeito pode existir na mesma (ver "Pedidos sem linha").

## Latência de um tools/call sem falhas (C-controlo)

| Rota | Chamadas | Mediana | p95 | Mediana sem a 1.ª chamada | p95 sem a 1.ª chamada |
|---|---:|---:|---:|---:|---:|
| toxiproxy + nginx | 600 | 1,99 ms | 18,50 ms | 1,96 ms | 3,75 ms |
| nginx | 600 | 1,67 ms | 4,31 ms | 1,66 ms | 2,42 ms |
| direto | 600 | 1,50 ms | 6,13 ms | 1,49 ms | 2,22 ms |

- Duração do `call_tool` medida no cliente, só das tentativas com resposta `ok`, sem falhas
  injetadas; cada pedido abre uma ligação TCP nova. A 1.ª chamada de cada repetição é a
  primeira de um Client novo e é mais lenta; as duas últimas colunas deixam-na de fora.
- "toxiproxy + nginx" é o caminho do ensaio (registo de C-controlo); "nginx" passa só pelo
  balanceador; "direto" vai a server-a sem intermediários. Base para o custo aceitável do gateway.
