"""
Atualiza PRODUTO.QtdProduto dos produtos NISSAN com quantidades aleatorias.

- Busca os produtos via query de partida (fabricante 73 = NISSAN, preco nao nulo).
- 15% dos produtos ficam com quantidade ZERO (sorteados aleatoriamente, sem padrao).
- Os demais 85% recebem um valor aleatorio entre 1 e 200.

Uso:
    python atualiza_qtd_produto.py              # executa e grava (commit)
    python atualiza_qtd_produto.py --dry-run    # simula, faz rollback
    python atualiza_qtd_produto.py --seed 42    # resultado reproduzivel
"""

import argparse
import random
import sqlite3
import sys

DB_PATH = r"C:\Projetos\Pos_Puc\proj_final_git\Database\SQLite\db_proj_final.db"

CODIGO_FABRICANTE_NISSAN = 73
PERCENTUAL_ZERO = 0.15
QTD_MIN = 1
QTD_MAX = 200

# DISTINCT: um produto pode ter varias aplicacoes NISSAN, o que geraria
# linhas duplicadas na query de partida.
QUERY_PRODUTOS = """
SELECT DISTINCT
    p.CodigoProduto,
    p.QtdProduto
FROM PRODUTO p
INNER JOIN PRODUTO_APLICACAO pa ON pa.CodigoProduto = p.CodigoProduto
INNER JOIN APLICACAO ap ON ap.CodigoAplicacao = pa.CodigoAplicacao
WHERE ap.CodigoFabricante = ?
  AND p.PrecoProduto IS NOT NULL
"""

UPDATE_SQL = "UPDATE PRODUTO SET QtdProduto = ? WHERE CodigoProduto = ?"


def gerar_quantidades(codigos, rng):
    """Retorna lista de (qtd, codigo). Exatamente 15% (arredondado) com zero."""
    total = len(codigos)
    qtd_zeros = round(total * PERCENTUAL_ZERO)

    # Sorteia, sem reposicao, quais produtos ficam zerados. Como o sorteio e
    # sobre a posicao na lista, os zeros ficam espalhados sem nenhum padrao.
    indices_zero = set(rng.sample(range(total), qtd_zeros))

    return [
        (0 if i in indices_zero else rng.randint(QTD_MIN, QTD_MAX), codigo)
        for i, codigo in enumerate(codigos)
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", default=DB_PATH, help="caminho da base SQLite")
    parser.add_argument("--seed", type=int, default=None,
                        help="semente do gerador aleatorio (opcional)")
    parser.add_argument("--dry-run", action="store_true",
                        help="nao grava: faz rollback ao final")
    args = parser.parse_args()

    rng = random.Random(args.seed)

    conn = sqlite3.connect(args.db)
    try:
        cur = conn.cursor()
        cur.execute(QUERY_PRODUTOS, (CODIGO_FABRICANTE_NISSAN,))
        codigos = [row[0] for row in cur.fetchall()]

        if not codigos:
            print("Nenhum produto encontrado com a query de partida. Nada a fazer.")
            return 0

        atualizacoes = gerar_quantidades(codigos, rng)

        # Transacao unica: ou atualiza tudo, ou nada.
        cur.executemany(UPDATE_SQL, atualizacoes)

        zerados = sum(1 for qtd, _ in atualizacoes if qtd == 0)
        total = len(atualizacoes)
        print(f"Produtos selecionados : {total}")
        print(f"Com quantidade zero   : {zerados} ({zerados / total:.1%})")
        print(f"Com quantidade 1-200  : {total - zerados}")

        if args.dry_run:
            conn.rollback()
            print("DRY-RUN: nenhuma alteracao foi gravada.")
        else:
            conn.commit()
            print("Alteracoes gravadas com sucesso.")
        return 0

    except sqlite3.Error as e:
        conn.rollback()
        print(f"Erro SQLite, alteracoes desfeitas: {e}", file=sys.stderr)
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
