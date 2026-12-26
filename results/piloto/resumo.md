# Resumo do ensaio preliminar

Gerado por `medir.sh` em 2026-12-26 17:28 a partir de `results/piloto/C-*.csv` e da tabela `charges`.

## Medidas da v3

| Condição | Pedidos duplicados (IC 95 %) | Linhas a mais | Pedidos sem efeito | % sem efeito (IC 95 %) | Duplicados com `ok` no cliente | Falhou para o cliente, mas com efeito |
|---|---:|---:|---:|---:|---:|---:|
| C-controlo | 0,0 % (0,0 a 0,0) | 0 | 0 | 0,0 % (0,0 a 0,0) | 0 de 0 | 0 |
| C-atraso | 32,5 % (30,0 a 35,0) | 16 | 0 | 0,0 % (0,0 a 0,0) | 11 de 13 | 2 |
| C-rede | 15,0 % (15,0 a 15,0) | 7 | 0 | 0,0 % (0,0 a 0,0) | 6 de 6 | 0 |
| C-atraso-cache | 37,5 % (30,0 a 45,0) | 15 | 0 | 0,0 % (0,0 a 0,0) | 15 de 15 | 0 |
| C-atraso-partilhado | 0,0 % (0,0 a 0,0) | 0 | 0 | 0,0 % (0,0 a 0,0) | 0 de 0 | 0 |
| C-cache-2r-aleatorio | 22,5 % (15,0 a 30,0) | 9 | 0 | 0,0 % (0,0 a 0,0) | 9 de 9 | 0 |
| C-cache-3r-aleatorio | 27,5 % (20,0 a 35,0) | 12 | 0 | 0,0 % (0,0 a 0,0) | 11 de 11 | 0 |
| C-mista-1t | 0,0 % (0,0 a 0,0) | 0 | 3 | 7,5 % (0,0 a 15,0) | 0 de 0 | 9 |
| C-mista-3t | 22,5 % (15,0 a 30,0) | 10 | 0 | 0,0 % (0,0 a 0,0) | 8 de 9 | 1 |

| Condição | Tentativas | Timeouts | Cortes antes / depois | Acertos da cache ou do registo | Operações incertas | Segundas tentativas apanhadas | Chegadas a a / b / c |
|---|---:|---:|---:|---:|---:|---:|---:|
| C-controlo | 40 | 0 | 0 / 0 | - | - | - | 20 / 20 / - |
| C-atraso | 56 | 18 | 0 / 0 | - | - | - | 27 / 29 / - |
| C-rede | 47 | 0 | 0 / 7 | - | - | - | 24 / 23 / - |
| C-atraso-cache | 58 | 18 | 0 / 0 | 3 | 0 | 0 de 15 (0,0 %) | 28 / 30 / - |
| C-atraso-partilhado | 54 | 14 | 0 / 0 | 14 | 0 | 14 de 14 (100,0 %) | 27 / 27 / - |
| C-cache-2r-aleatorio | 57 | 17 | 0 / 0 | 8 | 0 | 6 de 15 (40,0 %) | 23 / 34 / - |
| C-cache-3r-aleatorio | 55 | 15 | 0 / 0 | 3 | 0 | 2 de 13 (15,4 %) | 17 / 20 / 18 |
| C-mista-1t | 40 | 0 | 3 / 9 | - | - | - | 18 / 19 / - |
| C-mista-3t | 58 | 0 | 8 / 11 | - | - | - | 25 / 25 / - |

- Pedidos sem efeito: pedidos lógicos sem nenhuma linha em `charges`.
- Falhou para o cliente, mas com efeito: o cliente não recebeu `ok` e há pelo menos uma linha.
- IC 95 %: bootstrap de percentis sobre as repetições, 10000 reamostragens, semente
  42. Um intervalo de 0 a 0 só diz que não se observou nenhum caso; não prova que não
  possa acontecer.
- Segundas tentativas apanhadas: a segunda tentativa do pedido encontrou o resultado guardado.
- Corte antes: a tentativa falhou e não há registo da sua chegada a nenhuma réplica. Corte depois:
  falhou, mas chegou.

## Duplicados por condição

| Condição | Repetições | Pedidos lógicos | Linhas em `charges` | Duplicados | Duplicados por repetição (média ± dp) | Pedidos com 2+ linhas | Pedidos lógicos duplicados | Pedidos sem linha |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C-controlo | 2 | 40 | 40 | 0 | 0,00 ± 0,00 | 0 | 0,0 % | 0 |
| C-atraso | 2 | 40 | 56 | 16 | 8,00 ± 1,41 | 13 | 32,5 % | 0 |
| C-rede | 2 | 40 | 47 | 7 | 3,50 ± 0,71 | 6 | 15,0 % | 0 |
| C-atraso-cache | 2 | 40 | 55 | 15 | 7,50 ± 2,12 | 15 | 37,5 % | 0 |
| C-atraso-partilhado | 2 | 40 | 40 | 0 | 0,00 ± 0,00 | 0 | 0,0 % | 0 |
| C-cache-2r-aleatorio | 2 | 40 | 49 | 9 | 4,50 ± 2,12 | 9 | 22,5 % | 0 |
| C-cache-3r-aleatorio | 2 | 40 | 52 | 12 | 6,00 ± 2,83 | 11 | 27,5 % | 0 |
| C-mista-1t | 2 | 40 | 37 | 0 | 0,00 ± 0,00 | 0 | 0,0 % | 3 |
| C-mista-3t | 2 | 40 | 50 | 10 | 5,00 ± 1,41 | 9 | 22,5 % | 0 |

- Duplicados = linhas em `charges` menos pedidos lógicos com pelo menos uma linha.
- Duplicados por repetição: média e desvio-padrão amostral (n - 1) sobre as repetições;
  cada repetição tem pedidos lógicos / repetições pedidos.
- Pedidos lógicos duplicados = pedidos com 2 ou mais linhas / pedidos lógicos.

## Réplica das repetições

| Condição | Duplicados | Noutra réplica que não a original | Noutra réplica que não a da tentativa anterior | Pedidos duplicados com alguma repetição noutra réplica | Pedidos sem resposta no cliente |
|---|---:|---:|---:|---:|---:|
| C-controlo | 0 | 0 (-) | 0 | 0 de 0 | 0 |
| C-atraso | 16 | 13 (81,3 %) | 16 | 13 de 13 | 2 |
| C-rede | 7 | 6 (85,7 %) | 7 | 6 de 6 | 0 |
| C-atraso-cache | 15 | 15 (100,0 %) | 15 | 15 de 15 | 0 |
| C-atraso-partilhado | 0 | 0 (-) | 0 | 0 de 0 | 0 |
| C-cache-2r-aleatorio | 9 | 9 (100,0 %) | 9 | 9 de 9 | 0 |
| C-cache-3r-aleatorio | 12 | 12 (100,0 %) | 12 | 11 de 11 | 0 |
| C-mista-1t | 0 | 0 (-) | 0 | 0 de 0 | 12 |
| C-mista-3t | 10 | 9 (90,0 %) | 10 | 9 de 9 | 1 |

- A linha original de um pedido é a primeira por ordem de `id`; as seguintes são os duplicados.
- "Noutra réplica que não a original": duplicados gravados por uma réplica diferente da que gravou
  a linha original. A coluna seguinte compara com a tentativa imediatamente anterior.
- "Pedidos sem resposta no cliente": pedidos cujas tentativas falharam todas (`esgotado`); o
  efeito pode existir na mesma (ver "Pedidos sem linha").

## Latência de um tools/call sem falhas (C-controlo)

| Rota | Chamadas | Mediana | p95 | Mediana sem a 1.ª chamada | p95 sem a 1.ª chamada |
|---|---:|---:|---:|---:|---:|
| toxiproxy + nginx | 40 | 1,82 ms | 4,77 ms | 1,81 ms | 2,50 ms |
| nginx | 40 | 1,63 ms | 4,18 ms | 1,63 ms | 2,29 ms |
| direto | 40 | 1,48 ms | 3,28 ms | 1,48 ms | 1,91 ms |

- Duração do `call_tool` medida no cliente, só das tentativas com resposta `ok`, sem falhas
  injetadas; cada pedido abre uma ligação TCP nova. A 1.ª chamada de cada repetição é a
  primeira de um Client novo e é mais lenta; as duas últimas colunas deixam-na de fora.
- "toxiproxy + nginx" é o caminho do ensaio (registo de C-controlo); "nginx" passa só pelo
  balanceador; "direto" vai a server-a sem intermediários. Base para o custo aceitável do gateway.
