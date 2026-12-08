from __future__ import annotations

from sqlalchemy import text

from src.database.connection import get_connection
from src.services.financeiro_service import obter_resumo_financeiro

def obter_visao_operacional() -> dict:
    fin = obter_resumo_financeiro()
    with get_connection() as conn:
        produtos_ativos = int(
            conn.execute(text("SELECT COUNT(*) FROM produtos WHERE ativo = TRUE")).scalar_one()
        )
        itens_criticos = int(
            conn.execute(
                text(
                    "SELECT COUNT(*) FROM vw_posicao_estoque "
                    "WHERE ativo = TRUE AND status_estoque IN ('SEM_ESTOQUE', 'CRITICO')"
                )
            ).scalar_one()
        )
        valor_estoque = float(
            conn.execute(
                text("SELECT COALESCE(SUM(valor_estoque), 0) FROM vw_posicao_estoque WHERE ativo = TRUE")
            ).scalar_one()
        )
        compras_abertas = int(
            conn.execute(
                text("SELECT COUNT(*) FROM compras WHERE status IN ('RASCUNHO', 'PEDIDO_ENVIADO')")
            ).scalar_one()
        )
        ops_ativas = int(
            conn.execute(
                text("SELECT COUNT(*) FROM ordens_producao WHERE status IN ('PLANEJADA', 'EM_PRODUCAO')")
            ).scalar_one()
        )
        vendas_faturadas_total = float(
            conn.execute(
                text("SELECT COALESCE(SUM(valor_total), 0) FROM vendas WHERE status = 'FATURADA'")
            ).scalar_one()
        )
        vendas_faturadas_qtd = int(
            conn.execute(
                text("SELECT COUNT(*) FROM vendas WHERE status = 'FATURADA'")
            ).scalar_one()
        )
        total_movimentacoes = int(
            conn.execute(text("SELECT COUNT(*) FROM movimentacoes_estoque")).scalar_one()
        )

    return {
        "produtos_ativos": produtos_ativos,
        "itens_criticos": itens_criticos,
        "valor_estoque": round(valor_estoque, 2),
        "compras_abertas": compras_abertas,
        "ops_ativas": ops_ativas,
        "vendas_faturadas_qtd": vendas_faturadas_qtd,
        "vendas_faturadas_total": round(vendas_faturadas_total, 2),
        "total_movimentacoes": total_movimentacoes,
        "financeiro": fin,
    }

def listar_auditoria_acessos(limite: int = 100) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            text(
                """
                SELECT a.*, COALESCE(u.nome, a.usuario_email) AS usuario_nome, u.perfil
                FROM auditoria_acessos a
                LEFT JOIN usuarios u ON u.id = a.usuario_id
                ORDER BY a.criado_em DESC, a.id DESC
                LIMIT :lim
                """
            ),
            {"lim": int(limite)},
        ).mappings().all()
    return [dict(r) for r in rows]

def listar_usuarios() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            text("SELECT id, email, nome, perfil, ativo, ultimo_acesso, criado_em FROM usuarios ORDER BY ultimo_acesso DESC")
        ).mappings().all()
    return [dict(r) for r in rows]
