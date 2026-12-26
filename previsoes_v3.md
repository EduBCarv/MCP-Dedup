# Valores esperados para a v3

Escrito antes do piloto e da execução completa da v3, para se poder ver que as
previsões são anteriores aos resultados. Não se altera depois.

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
| C-cache-3r-aleatorio | 20 % | 133 (ver nota) | 0 | 4 |
| C-mista-1t | 0 % | 0 | 90 | 90 |
| C-mista-3t | 17 % | 111 | 2 | 14 |

Nota: a tabela foi escrita com 133 linhas a mais em C-cache-3r-aleatorio. Ao refazer as
contas com o mesmo modelo dá 132: 600 × 0,3 × 2/3 = 120 na segunda tentativa, mais
120 × 0,3 × 1/3 = 12 na terceira.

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
