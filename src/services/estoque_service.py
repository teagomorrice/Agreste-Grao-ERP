from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import text
from sqlalchemy.engine import Connection

from src.database.connection import get_connection
from src.services.exceptions import RegraNegocioError

TIPOS_ENTRADA = {"ENTRADA_COMPRA", "ENTRADA_PRODUCAO", "AJUSTE_ENTRADA", "ESTORNO_CANCELAMENTO"}
TIPOS_SAIDA = {"SAIDA_PRODUCAO", "SAIDA_VENDA", "AJUSTE_SAIDA"}

def registrar_movimentacao_interna(
    conn: Connection,
    produto_id: int,
    tipo_movimentacao: str,
    quantidade: float,
    origem_modulo: str,
    usuario_email: str,
    custo_unitario: Optional[float] = None,
    origem_id: Optional[int] = None,
    lote: Optional[str] = None,
    observacao: str = "",
    recalcular_custo_medio: bool = False,
) -> dict:
    qtd = round(float(quantidade), 3)
    if qtd <= 0:
        raise RegraNegocioError("A quantidade movimentada deve ser maior que zero.")

    if tipo_movimentacao in TIPOS_ENTRADA:
        direcao = "ENTRADA"
    elif tipo_movimentacao in TIPOS_SAIDA:
        direcao = "SAIDA"
    else:
        raise RegraNegocioError(f"Tipo de movimentação inválido: {tipo_movimentacao}")

    prod = conn.execute(
        text(
            "SELECT id, sku, nome, localizacao_id, estoque_atual, custo_medio, ativo "
            "FROM produtos WHERE id = :id"
        ),
        {"id": produto_id},
    ).mappings().first()

    if not prod:
        raise RegraNegocioError(f"Produto ID {produto_id} não encontrado.")
    if not prod["ativo"] and tipo_movimentacao != "ESTORNO_CANCELAMENTO":
        raise RegraNegocioError(f"Produto '{prod['nome']}' está inativo e não pode ser movimentado.")

    saldo_anterior = round(float(prod["estoque_atual"]), 3)
    custo_atual = float(prod["custo_medio"])
    custo_mov = float(custo_unitario) if custo_unitario is not None else custo_atual
    if custo_mov < 0:
        raise RegraNegocioError("Custo unitário da movimentação não pode ser negativo.")

    if direcao == "SAIDA":
        if saldo_anterior + 1e-9 < qtd:
            raise RegraNegocioError(
                f"Estoque insuficiente para '{prod['nome']}' ({prod['sku']}). "
                f"Disponível: {saldo_anterior:.3f} | Solicitado: {qtd:.3f}."
            )
        saldo_posterior = round(max(0.0, saldo_anterior - qtd), 3)
        novo_custo_medio = custo_atual
    else:
        saldo_posterior = round(saldo_anterior + qtd, 3)
        if recalcular_custo_medio and saldo_posterior > 0:
            novo_custo_medio = round(
                ((saldo_anterior * custo_atual) + (qtd * custo_mov)) / saldo_posterior,
                4,
            )
        else:
            novo_custo_medio = custo_atual

    now = datetime.now(timezone.utc)
    mov_id = conn.execute(
        text(
            """
            INSERT INTO movimentacoes_estoque (
                produto_id, localizacao_id, tipo_movimentacao, direcao, quantidade,
                custo_unitario, saldo_anterior, saldo_posterior, origem_modulo,
                origem_id, lote, observacao, criado_por, criado_em
            )
            VALUES (
                :pid, :loc, :tipo, :dir, :qtd,
                :custo, :s_ant, :s_pos, :orig_mod,
                :orig_id, :lote, :obs, :usuario, :now
            )
            RETURNING id
            """
        ),
        {
            "pid": produto_id,
            "loc": prod["localizacao_id"],
            "tipo": tipo_movimentacao,
            "dir": direcao,
            "qtd": qtd,
            "custo": round(custo_mov, 4),
            "s_ant": saldo_anterior,
            "s_pos": saldo_posterior,
            "orig_mod": origem_modulo,
            "orig_id": origem_id,
            "lote": lote.strip() if lote else None,
            "obs": observacao.strip() if observacao else "",
            "usuario": usuario_email,
            "now": now,
        },
    ).scalar_one()

    conn.execute(
        text(
            """
            UPDATE produtos
            SET estoque_atual = :saldo,
                custo_medio = :custo_medio,
                atualizado_em = :now
            WHERE id = :id
            """
        ),
        {
            "saldo": saldo_posterior,
            "custo_medio": round(novo_custo_medio, 4),
            "now": now,
            "id": produto_id,
        },
    )

    return {
        "movimentacao_id": int(mov_id),
        "saldo_anterior": saldo_anterior,
        "saldo_posterior": saldo_posterior,
        "custo_medio": round(novo_custo_medio, 4),
        "custo_unitario": round(custo_mov, 4),
    }

def registrar_ajuste_inventario(
    produto_id: int,
    direcao: str,
    quantidade: float,
    observacao: str,
    usuario_email: str,
    custo_unitario: Optional[float] = None,
    lote: Optional[str] = None,
) -> dict:
    if len(observacao.strip()) < 5:
        raise RegraNegocioError("Informe uma justificativa com pelo menos 5 caracteres para o ajuste de inventário.")
    if direcao not in {"ENTRADA", "SAIDA"}:
        raise RegraNegocioError("Direção do ajuste deve ser ENTRADA ou SAIDA.")

    tipo = "AJUSTE_ENTRADA" if direcao == "ENTRADA" else "AJUSTE_SAIDA"
    with get_connection() as conn:
        return registrar_movimentacao_interna(
            conn=conn,
            produto_id=produto_id,
            tipo_movimentacao=tipo,
            quantidade=quantidade,
            origem_modulo="ESTOQUE",
            usuario_email=usuario_email,
            custo_unitario=custo_unitario,
            lote=lote,
            observacao=observacao,
            recalcular_custo_medio=(direcao == "ENTRADA" and custo_unitario is not None and custo_unitario > 0),
        )

def listar_posicao_estoque(tipo: Optional[str] = None, apenas_ativos: bool = True) -> list[dict]:
    clauses = []
    params: dict = {}
    if tipo:
        clauses.append("tipo = :tipo")
        params["tipo"] = tipo
    if apenas_ativos:
        clauses.append("ativo = TRUE")
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with get_connection() as conn:
        rows = conn.execute(
            text(f"SELECT * FROM vw_posicao_estoque {where_sql} ORDER BY tipo, nome"),
            params,
        ).mappings().all()
    return [dict(r) for r in rows]

def listar_alertas_reposicao() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            text(
                """
                SELECT * FROM vw_posicao_estoque
                WHERE ativo = TRUE AND status_estoque IN ('SEM_ESTOQUE', 'CRITICO', 'ATENCAO')
                ORDER BY
                    CASE status_estoque
                        WHEN 'SEM_ESTOQUE' THEN 1
                        WHEN 'CRITICO' THEN 2
                        ELSE 3
                    END,
                    nome
                """
            )
        ).mappings().all()
    return [dict(r) for r in rows]

def listar_movimentacoes(
    produto_id: Optional[int] = None,
    origem_modulo: Optional[str] = None,
    limite: int = 200,
) -> list[dict]:
    clauses = []
    params: dict = {"limite": int(limite)}
    if produto_id:
        clauses.append("m.produto_id = :pid")
        params["pid"] = produto_id
    if origem_modulo:
        clauses.append("m.origem_modulo = :orig")
        params["orig"] = origem_modulo
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    query = f"""
        SELECT
            m.*,
            p.sku,
            p.nome AS produto_nome,
            p.unidade_medida,
            l.codigo AS localizacao_codigo
        FROM movimentacoes_estoque m
        JOIN produtos p ON p.id = m.produto_id
        JOIN localizacoes_estoque l ON l.id = m.localizacao_id
        {where_sql}
        ORDER BY m.criado_em DESC, m.id DESC
        LIMIT :limite
    """
    with get_connection() as conn:
        rows = conn.execute(text(query), params).mappings().all()
    return [dict(r) for r in rows]
