"""Verificações e medidas da v3. Só usa a biblioteca padrão; corre no contentor do cliente.

Lê, da pasta indicada em --dir (a RESULTADOS do executar_ensaio.sh):
  C-*.csv                    uma linha por pedido lógico
  C-*_trace.jsonl            uma linha por tentativa
  logs/C-*-servidores.log    chegadas, acertos da cache ou do registo, operações incertas
  charges.csv                tabela charges exportada
  resumo.csv                 medida feita em SQL (db/medida.sql), para comparar

Escreve medidas_v3.csv nessa pasta, verificacao.txt com o resultado de cada verificação e,
na saída padrão, as tabelas em Markdown que o medir.sh junta ao resumo.md. Termina com
erro se alguma verificação falhar.

Intervalos de confiança a 95 %: bootstrap de percentis. A unidade reamostrada é a
repetição (run_id) e não o pedido, porque os pedidos de uma repetição partilham o mesmo
cliente e a mesma sequência de réplicas. Cada condição usa um gerador próprio, com
semente fixa, para o intervalo não depender das outras condições presentes.
"""

import argparse
import collections
import csv
import json
import pathlib
import random
import re
import sys

ORDEM = ["C-controlo", "C-atraso", "C-rede", "C-atraso-cache", "C-atraso-partilhado",
         "C-cache-2r-aleatorio", "C-cache-3r-aleatorio", "C-mista-1t", "C-mista-3t"]
COM_CHAVE = {"C-atraso-cache", "C-atraso-partilhado", "C-cache-2r-aleatorio", "C-cache-3r-aleatorio"}
# Valores esperados, copiados de previsoes_v3.md (escritos antes da execução completa):
# % de pedidos duplicados, linhas a mais, pedidos sem efeito, falhas com efeito e % de
# segundas tentativas apanhadas. São para 600 pedidos por condição.
PEDIDOS_ESPERADO = 600
ESPERADO = {
    "C-controlo": (0, 0, 0, 0, None),
    "C-atraso": (30, 234, 0, 16, None),
    "C-rede": (30, 234, 0, 16, None),
    "C-atraso-cache": (30, 180, 0, 0, 0),
    "C-atraso-partilhado": (0, 0, 0, 0, 100),
    "C-cache-2r-aleatorio": (15, 90, 0, 0, 50),
    "C-cache-3r-aleatorio": (20, 132, 0, 4, 33.3),
    "C-mista-1t": (0, 0, 90, 90, None),
    "C-mista-3t": (17, 111, 2, 14, None),
}
META_MEDIDA = "ensaio/medida"
META_CHAVE = "ensaio/chave-idempotencia"
LINHA_LOG = re.compile(r"^(server-[a-c])\S*\s+\|.*?\b(chegada|cache|registo|incerta|recusada): "
                       r"jsonrpc_id=(\S+) run_id=(\S+) request_no=(\d+)")


def ler_csv(caminho):
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def bootstrap(por_repeticao, reamostragens, semente):
    """IC a 95 % de sum(casos)/sum(pedidos), em %, reamostrando repetições com reposição."""
    rng = random.Random(semente)
    n = len(por_repeticao)
    valores = []
    for _ in range(reamostragens):
        amostra = rng.choices(por_repeticao, k=n)
        valores.append(100 * sum(c for c, _ in amostra) / sum(p for _, p in amostra))
    valores.sort()
    # Percentis 2,5 e 97,5 por interpolação linear.
    def percentil(q):
        pos = q * (len(valores) - 1)
        i = int(pos)
        return valores[i] + (valores[min(i + 1, len(valores) - 1)] - valores[i]) * (pos - i)
    return percentil(0.025), percentil(0.975)


class Verificacoes:
    def __init__(self):
        self.linhas, self.falhas = [], 0

    def __call__(self, cond, descricao, ok, detalhe=""):
        self.falhas += not ok
        self.linhas.append(f"{'OK   ' if ok else 'FALHA'} {cond}: {descricao}" + (f" [{detalhe}]" if detalhe else ""))


def analisar(pasta, cond, linhas_charges, resumo_sql, verificar, args):
    pedidos = ler_csv(pasta / f"{cond}.csv")
    with open(pasta / f"{cond}_trace.jsonl", encoding="utf-8") as f:
        tentativas = [json.loads(l) for l in f]
    eventos = collections.defaultdict(dict)      # tipo -> {(run_id, jsonrpc_id): réplica}
    with open(pasta / "logs" / f"{cond}-servidores.log", encoding="utf-8") as f:
        for l in f:
            if m := LINHA_LOG.match(l):
                replica, tipo, jid, run_id, _ = m.groups()
                eventos[tipo][(run_id, jid)] = replica
    chegadas = eventos["chegada"]

    por_pedido = collections.defaultdict(list)
    for t in tentativas:
        por_pedido[(t["run_id"], t["request_no"])].append(t)
    chave_tentativa = lambda t: (t["run_id"], str(t["jsonrpc_id"]))

    # --- Verificações
    v = lambda *a: verificar(cond, *a)
    n_csv = sum(int(p["tentativas"]) for p in pedidos)
    v("tentativas no CSV = linhas no registo JSONL, pedido a pedido",
      n_csv == len(tentativas) and all(
          [str(t["jsonrpc_id"]) for t in por_pedido[(p["run_id"], int(p["request_no"]))]] == p["jsonrpc_ids"].split(";")
          for p in pedidos), f"{n_csv} e {len(tentativas)}")
    v("cada tentativa tem um id JSON-RPC diferente (dentro da repetição)",
      len({chave_tentativa(t) for t in tentativas}) == len(tentativas))
    argumentos = {json.dumps(t["argumentos"], sort_keys=True) for t in tentativas}
    v("argumentos iguais em todos os pedidos e tentativas", len(argumentos) == 1, "; ".join(sorted(argumentos)))
    v("ensaio/medida corresponde ao pedido", all(
        t["meta"][META_MEDIDA] == {"run_id": t["run_id"], "request_no": t["request_no"]} for t in tentativas))
    if cond in COM_CHAVE:
        chaves = [{t["meta"].get(META_CHAVE) for t in ts} for ts in por_pedido.values()]
        v("chave de idempotência igual nas tentativas de cada pedido e diferente entre pedidos",
          all(len(c) == 1 and None not in c for c in chaves) and len(set().union(*chaves)) == len(por_pedido),
          f"{len(set().union(*chaves))} chaves, {len(por_pedido)} pedidos")
    else:
        v("sem chave de idempotência em _meta", all(META_CHAVE not in t["meta"] for t in tentativas))
    v("todas as tentativas com resposta ou timeout chegaram a uma réplica",
      all(chave_tentativa(t) in chegadas for t in tentativas if t["resultado"] != "ligacao"))
    n_linhas = sum(linhas_charges[(p["run_id"], int(p["request_no"]))] for p in pedidos)
    acertos = len(eventos["cache"]) + len(eventos["registo"])
    incertas = len(eventos["incerta"])
    v("chegadas = linhas em charges + acertos + operações incertas + recusadas",
      len(chegadas) == n_linhas + acertos + incertas + len(eventos["recusada"]),
      f"{len(chegadas)} = {n_linhas} + {acertos} + {incertas} + {len(eventos['recusada'])}")

    # --- Medidas
    m = collections.Counter()
    rep_dup, rep_sem, rep_total = collections.Counter(), collections.Counter(), collections.Counter()
    for p in pedidos:
        linhas = linhas_charges[(p["run_id"], int(p["request_no"]))]
        ok = p["resultado_final"] == "ok"
        rep_total[p["run_id"]] += 1
        rep_dup[p["run_id"]] += linhas >= 2
        rep_sem[p["run_id"]] += linhas == 0
        m["dup"] += linhas >= 2
        m["a_mais"] += max(linhas - 1, 0)
        m["sem_efeito"] += linhas == 0
        m["dup_ok"] += linhas >= 2 and ok
        m["falhou_com_efeito"] += linhas >= 1 and not ok
        m["falhou"] += not ok
        ts = por_pedido[(p["run_id"], int(p["request_no"]))]
        if len(ts) >= 2:
            m["segundas"] += 1
            k = chave_tentativa(ts[1])
            m["segundas_apanhadas"] += k in eventos["cache"] or k in eventos["registo"]
    for t in tentativas:
        if t["resultado"] == "ligacao":
            m["cortes_depois" if chave_tentativa(t) in chegadas else "cortes_antes"] += 1
        m["timeouts"] += t["resultado"] == "timeout"

    if cond == "C-controlo":
        v("sem duplicados nem pedidos sem efeito", m["dup"] == 0 and m["sem_efeito"] == 0,
          f"{m['dup']} duplicados, {m['sem_efeito']} sem efeito")
    if not cond.startswith("C-mista"):
        v("nenhum corte antes do servidor", m["cortes_antes"] == 0, str(m["cortes_antes"]))
    s = resumo_sql.get(cond)
    v("medida em Python = medida em SQL", s is not None and
      (int(s["duplicados"]), int(s["pedidos_2_ou_mais_linhas"]), int(s["pedidos_sem_linha"]),
       int(s["pedidos_dup_com_ok"]), int(s["pedidos_falha_com_efeito"]))
      == (m["a_mais"], m["dup"], m["sem_efeito"], m["dup_ok"], m["falhou_com_efeito"]))

    runs = sorted(rep_total)
    ic = {nome: bootstrap([(c[r], rep_total[r]) for r in runs], args.reamostragens, f"{args.semente}:{cond}:{nome}")
          for nome, c in (("dup", rep_dup), ("sem", rep_sem))}
    n = len(pedidos)
    replicas = collections.Counter(chegadas.values())
    com_dedup = cond in COM_CHAVE
    return {
        "condicao": cond,
        "repeticoes": len(runs),
        "pedidos": n,
        "tentativas": len(tentativas),
        "linhas": n_linhas,
        "linhas_a_mais": m["a_mais"],
        "pedidos_duplicados": m["dup"],
        "pct_pedidos_duplicados": round(100 * m["dup"] / n, 2),
        "dup_ic95_inf": round(ic["dup"][0], 2),
        "dup_ic95_sup": round(ic["dup"][1], 2),
        "pedidos_sem_efeito": m["sem_efeito"],
        "pct_pedidos_sem_efeito": round(100 * m["sem_efeito"] / n, 2),
        "sem_ic95_inf": round(ic["sem"][0], 2),
        "sem_ic95_sup": round(ic["sem"][1], 2),
        "pedidos_dup_com_ok": m["dup_ok"],
        "pedidos_falha_com_efeito": m["falhou_com_efeito"],
        "acertos_dedup": acertos if com_dedup else "",
        "operacoes_incertas": incertas if com_dedup else "",
        "segundas_tentativas": m["segundas"],
        "segundas_apanhadas": m["segundas_apanhadas"] if com_dedup else "",
        "pct_segundas_apanhadas": round(100 * m["segundas_apanhadas"] / m["segundas"], 1)
        if com_dedup and m["segundas"] else "",
        "timeouts": m["timeouts"],
        "cortes_antes": m["cortes_antes"],
        "cortes_depois": m["cortes_depois"],
        "pct_cortes_antes": round(100 * m["cortes_antes"] / len(tentativas), 2),
        "pct_cortes_depois": round(100 * m["cortes_depois"] / len(tentativas), 2),
        "chegadas_server_a": replicas["server-a"],
        "chegadas_server_b": replicas["server-b"],
        "chegadas_server_c": replicas["server-c"],
    }


def pt(x, casas=1):
    return f"{x:.{casas}f}".replace(".", ",")


def comparacao(medidas):
    """Observado e esperado lado a lado; só faz sentido com os 600 pedidos da previsão."""
    if any(m["pedidos"] != PEDIDOS_ESPERADO for m in medidas):
        print(f"Sem comparação com os valores esperados: são para {PEDIDOS_ESPERADO} pedidos por condição.")
        return
    print("Observado / esperado (previsoes_v3.md):")
    print()
    print("| Condição | Pedidos duplicados (IC 95 %) | Linhas a mais | Pedidos sem efeito "
          "| Falhou para o cliente, mas com efeito | Segundas tentativas apanhadas |")
    print("|---|---:|---:|---:|---:|---:|")
    for m in medidas:
        dup, a_mais, sem, falhou, apanhadas = ESPERADO[m["condicao"]]
        ap = "-" if apanhadas is None else f"{pt(m['pct_segundas_apanhadas'])} % / {pt(apanhadas)} %"
        print(f"| {m['condicao']} | {pt(m['pct_pedidos_duplicados'])} % ({pt(m['dup_ic95_inf'])} a "
              f"{pt(m['dup_ic95_sup'])}) / {dup} % | {m['linhas_a_mais']} / {a_mais} "
              f"| {m['pedidos_sem_efeito']} / {sem} | {m['pedidos_falha_com_efeito']} / {falhou} | {ap} |")


def cortes_mistas(medidas):
    print("| Condição mista | Tentativas | Cortes antes (esperado 15 %) | Cortes depois (esperado 15 %) |")
    print("|---|---:|---:|---:|")
    for m in medidas:
        print(f"| {m['condicao']} | {m['tentativas']} | {m['cortes_antes']} ({pt(m['pct_cortes_antes'])} %) "
              f"| {m['cortes_depois']} ({pt(m['pct_cortes_depois'])} %) |")


def markdown(medidas, args):
    comparacao(medidas)
    print()
    mistas = [m for m in medidas if m["condicao"].startswith("C-mista")]
    if mistas:
        cortes_mistas(mistas)
        print()
    print("| Condição | Pedidos duplicados (IC 95 %) | Linhas a mais | Pedidos sem efeito | % sem efeito (IC 95 %) "
          "| Duplicados com `ok` no cliente | Falhou para o cliente, mas com efeito |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for m in medidas:
        print(f"| {m['condicao']} | {pt(m['pct_pedidos_duplicados'])} % ({pt(m['dup_ic95_inf'])} a {pt(m['dup_ic95_sup'])}) "
              f"| {m['linhas_a_mais']} | {m['pedidos_sem_efeito']} "
              f"| {pt(m['pct_pedidos_sem_efeito'])} % ({pt(m['sem_ic95_inf'])} a {pt(m['sem_ic95_sup'])}) "
              f"| {m['pedidos_dup_com_ok']} de {m['pedidos_duplicados']} | {m['pedidos_falha_com_efeito']} |")
    print()
    print("| Condição | Tentativas | Timeouts | Cortes antes / depois | Acertos da cache ou do registo "
          "| Operações incertas | Segundas tentativas apanhadas | Chegadas a a / b / c |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for m in medidas:
        apanhadas = (f"{m['segundas_apanhadas']} de {m['segundas_tentativas']} ({pt(m['pct_segundas_apanhadas'])} %)"
                     if m["pct_segundas_apanhadas"] != "" else "-")
        print(f"| {m['condicao']} | {m['tentativas']} | {m['timeouts']} | {m['cortes_antes']} / {m['cortes_depois']} "
              f"| {m['acertos_dedup'] if m['acertos_dedup'] != '' else '-'} "
              f"| {m['operacoes_incertas'] if m['operacoes_incertas'] != '' else '-'} | {apanhadas} "
              f"| {m['chegadas_server_a']} / {m['chegadas_server_b']} / {m['chegadas_server_c'] or '-'} |")
    print()
    print("- Pedidos sem efeito: pedidos lógicos sem nenhuma linha em `charges`.")
    print("- Falhou para o cliente, mas com efeito: o cliente não recebeu `ok` e há pelo menos uma linha.")
    print(f"- IC 95 %: bootstrap de percentis sobre as repetições, {args.reamostragens} reamostragens, semente")
    print(f"  {args.semente}. Um intervalo de 0 a 0 só diz que não se observou nenhum caso; não prova que não")
    print("  possa acontecer.")
    print("- Segundas tentativas apanhadas: a segunda tentativa do pedido encontrou o resultado guardado.")
    print("- Corte antes: a tentativa falhou e não há registo da sua chegada a nenhuma réplica. Corte depois:")
    print("  falhou, mas chegou. As percentagens são sobre o total de tentativas.")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--dir", required=True, type=pathlib.Path)
    p.add_argument("--reamostragens", type=int, default=10_000)
    p.add_argument("--semente", type=int, default=42)
    args = p.parse_args()

    linhas_charges = collections.Counter(
        (r["run_id"], int(r["request_no"])) for r in ler_csv(args.dir / "charges.csv"))
    resumo_sql = {r["condicao"]: r for r in ler_csv(args.dir / "resumo.csv")}
    presentes = {f.stem for f in args.dir.glob("C-*.csv")}
    conds = [c for c in ORDEM if c in presentes]
    verificar = Verificacoes()
    verificar("geral", "todas as condições presentes são conhecidas", presentes <= set(ORDEM),
              ", ".join(sorted(presentes - set(ORDEM))))
    medidas = [analisar(args.dir, c, linhas_charges, resumo_sql, verificar, args) for c in conds]

    with open(args.dir / "medidas_v3.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(medidas[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(medidas)
    (args.dir / "verificacao.txt").write_text("\n".join(verificar.linhas) + "\n", encoding="utf-8")
    markdown(medidas, args)
    print(f"verificações: {len(verificar.linhas) - verificar.falhas} OK, {verificar.falhas} falhas", file=sys.stderr)
    for l in verificar.linhas:
        if l.startswith("FALHA"):
            print(l, file=sys.stderr)
    sys.exit(1 if verificar.falhas else 0)


if __name__ == "__main__":
    main()
