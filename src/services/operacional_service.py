from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import text

from src.database.connection import get_connection
from src.services.estoque_service import registrar_movimentacao_interna
from src.services.exceptions import RegraNegocioError
from src.services.financeiro_service import (
    criar_lancamento_interno,
    obter_categoria_financeira_id,
)

def _gerar_codigo_lote(conn) -> str:
    ano = date.today().year
    prefixo = f"OP-{ano}-"
    count = conn.execute(
        text("SELECT COUNT(*) FROM ordens_producao WHERE codigo_lote LIKE :pref"),
        {"pref": f"{prefixo}%"},
    ).scalar_one()
    seq = int(count) + 1
    while True:
        candidato = f"{prefixo}{seq:04d}"
        exists = conn.execute(
            text("SELECT 1 FROM ordens_producao WHERE codigo_lote = :cod"),
            {"cod": candidato},
        ).first()
        if not exists:
            return candidato
        seq += 1

def criar_ordem_producao(
    produto_acabado_id: int,
    perfil_torra: str,
    moagem: str,
    quantidade_planejada: float,
    insumos: list[dict],
    usuario_email: str,
    observacoes: str = "",
) -> dict:
    if perfil_torra not in {"CLARA", "MEDIA", "MEDIA_ESCURA", "ESCURA"}:
        raise RegraNegocioError("Perfil de torra inválido.")
    if moagem not in {"GRAOS", "MOIDO_COADO", "MOIDO_ESPRESSO"}:
        raise RegraNegocioError("Tipo de moagem inválido.")
    qtd_plan = round(float(quantidade_planejada), 3)
    if qtd_plan <= 0:
        raise RegraNegocioError("A quantidade planejada deve ser maior que zero.")
    if not insumos:
        raise RegraNegocioError("Informe pelo menos um insumo para a ordem de produção.")

    now = datetime.now(timezone.utc)
    with get_connection() as conn:
        pa = conn.execute(
            text("SELECT id, nome, tipo, ativo FROM produtos WHERE id = :id"),
            {"id": produto_acabado_id},
        ).mappings().first()
        if not pa or not pa["ativo"]:
            raise RegraNegocioError("Produto acabado não encontrado ou inativo.")
        if pa["tipo"] != "PRODUTO_ACABADO":
            raise RegraNegocioError("A ordem de produção deve gerar um item do tipo PRODUTO_ACABADO.")

        insumos_validados = []
        for ins in insumos:
            ins_id = int(ins["insumo_id"])
            qtd = round(float(ins["quantidade_planejada"]), 3)
            if qtd <= 0:
                raise RegraNegocioError("A quantidade de cada insumo deve ser maior que zero.")
            row_ins = conn.execute(
                text("SELECT id, nome, tipo, ativo FROM produtos WHERE id = :id"),
                {"id": ins_id},
            ).mappings().first()
            if not row_ins or not row_ins["ativo"]:
                raise RegraNegocioError(f"Insumo ID {ins_id} não encontrado ou inativo.")
            if row_ins["tipo"] != "INSUMO":
                raise RegraNegocioError(f"O item '{row_ins['nome']}' não é do tipo INSUMO.")
            insumos_validados.append({"insumo_id": ins_id, "quantidade_planejada": qtd})

        codigo = _gerar_codigo_lote(conn)
        ordem_id = int(
            conn.execute(
                text(
                    """
                    INSERT INTO ordens_producao (
                        codigo_lote, produto_acabado_id, perfil_torra, moagem,
                        quantidade_planejada, status, observacoes,
                        criado_por, criado_em, atualizado_em
                    )
                    VALUES (
                        :cod, :pa_id, :perfil, :moagem,
                        :qtd, 'PLANEJADA', :obs,
                        :usuario, :now, :now
                    )
                    RETURNING id
                    """
                ),
                {
                    "cod": codigo,
                    "pa_id": produto_acabado_id,
                    "perfil": perfil_torra,
                    "moagem": moagem,
                    "qtd": qtd_plan,
                    "obs": observacoes.strip(),
                    "usuario": usuario_email,
                    "now": now,
                },
            ).scalar_one()
        )

        for ins in insumos_validados:
            conn.execute(
                text(
                    "INSERT INTO ordens_producao_insumos (ordem_producao_id, insumo_id, quantidade_planejada) "
                    "VALUES (:oid, :iid, :qtd)"
                ),
                {"oid": ordem_id, "iid": ins["insumo_id"], "qtd": ins["quantidade_planejada"]},
            )

        return {"id": ordem_id, "codigo_lote": codigo}

def iniciar_ordem_producao(ordem_id: int, usuario_email: str) -> dict:
    now = datetime.now(timezone.utc)
    with get_connection() as conn:
        op = conn.execute(
            text("SELECT * FROM ordens_producao WHERE id = :id"), {"id": ordem_id}
        ).mappings().first()
        if not op:
            raise RegraNegocioError("Ordem de produção não encontrada.")
        if op["status"] != "PLANEJADA":
            raise RegraNegocioError(
                f"A ordem {op['codigo_lote']} está com status {op['status']} e não pode ser iniciada."
            )

        insumos = conn.execute(
            text(
                """
                SELECT opi.*, p.unidade_medida, p.nome AS insumo_nome, p.custo_medio
                FROM ordens_producao_insumos opi
                JOIN produtos p ON p.id = opi.insumo_id
                WHERE opi.ordem_producao_id = :oid
                ORDER BY opi.id
                """
            ),
            {"oid": ordem_id},
        ).mappings().all()

        custo_total_insumos = 0.0
        peso_verde_kg = 0.0

        for ins in insumos:
            qtd = float(ins["quantidade_planejada"])
            custo_unit = float(ins["custo_medio"])
            registrar_movimentacao_interna(
                conn=conn,
                produto_id=int(ins["insumo_id"]),
                tipo_movimentacao="SAIDA_PRODUCAO",
                quantidade=qtd,
                origem_modulo="OPERACIONAL",
                usuario_email=usuario_email,
                custo_unitario=custo_unit,
                origem_id=ordem_id,
                lote=op["codigo_lote"],
                observacao=f"Consumo de insumo na Ordem de Produção {op['codigo_lote']}",
            )
            sub = round(qtd * custo_unit, 2)
            custo_total_insumos = round(custo_total_insumos + sub, 2)
            if ins["unidade_medida"] == "kg":
                peso_verde_kg = round(peso_verde_kg + qtd, 3)

            conn.execute(
                text(
                    """
                    UPDATE ordens_producao_insumos
                    SET quantidade_consumida = :qtd,
                        custo_unitario_momento = :cu,
                        subtotal_custo = :sub
                    WHERE id = :id
                    """
                ),
                {"qtd": qtd, "cu": custo_unit, "sub": sub, "id": ins["id"]},
            )

        conn.execute(
            text(
                """
                UPDATE ordens_producao
                SET status = 'EM_PRODUCAO',
                    peso_grao_verde_kg = :pgv,
                    custo_insumos = :ci,
                    data_inicio = :now,
                    atualizado_em = :now
                WHERE id = :id
                """
            ),
            {"pgv": peso_verde_kg, "ci": custo_total_insumos, "now": now, "id": ordem_id},
        )

        return {
            "ordem_id": ordem_id,
            "codigo_lote": op["codigo_lote"],
            "custo_insumos": custo_total_insumos,
            "peso_grao_verde_kg": peso_verde_kg,
        }

def concluir_ordem_producao(
    ordem_id: int,
    quantidade_produzida: float,
    peso_torrado_kg: float,
    custo_operacional: float,
    usuario_email: str,
    observacoes: str = "",
) -> dict:
    qtd_prod = round(float(quantidade_produzida), 3)
    peso_torrado = round(float(peso_torrado_kg), 3)
    custo_op = round(float(custo_operacional), 2)

    if qtd_prod <= 0:
        raise RegraNegocioError("A quantidade produzida deve ser maior que zero.")
    if peso_torrado < 0:
        raise RegraNegocioError("O peso torrado não pode ser negativo.")
    if custo_op < 0:
        raise RegraNegocioError("O custo operacional não pode ser negativo.")

    now = datetime.now(timezone.utc)
    hoje = date.today()

    with get_connection() as conn:
        op = conn.execute(
            text(
                """
                SELECT op.*, p.nome AS produto_nome
                FROM ordens_producao op
                JOIN produtos p ON p.id = op.produto_acabado_id
                WHERE op.id = :id
                """
            ),
            {"id": ordem_id},
        ).mappings().first()
        if not op:
            raise RegraNegocioError("Ordem de produção não encontrada.")
        if op["status"] != "EM_PRODUCAO":
            raise RegraNegocioError(
                f"Apenas ordens EM_PRODUCAO podem ser concluídas (status atual: {op['status']})."
            )

        peso_verde = float(op["peso_grao_verde_kg"])
        if peso_verde > 0 and peso_torrado > peso_verde:
            raise RegraNegocioError(
                f"Peso torrado ({peso_torrado:.2f} kg) não pode ser superior ao peso de grão verde "
                f"consumido ({peso_verde:.2f} kg)."
            )

        perda_pct = (
            round(((peso_verde - peso_torrado) / peso_verde) * 100.0, 2)
            if peso_verde > 0 and peso_torrado > 0
            else 0.0
        )

        custo_insumos = float(op["custo_insumos"])
        custo_total_lote = round(custo_insumos + custo_op, 2)
        custo_unitario_final = round(custo_total_lote / qtd_prod, 4)

        registrar_movimentacao_interna(
            conn=conn,
            produto_id=int(op["produto_acabado_id"]),
            tipo_movimentacao="ENTRADA_PRODUCAO",
            quantidade=qtd_prod,
            origem_modulo="OPERACIONAL",
            usuario_email=usuario_email,
            custo_unitario=custo_unitario_final,
            origem_id=ordem_id,
            lote=op["codigo_lote"],
            observacao=f"Entrada de produção finalizada {op['codigo_lote']} (Perda torra: {perda_pct:.1f}%)",
            recalcular_custo_medio=True,
        )

        lancamento_fin_id = None
        if custo_op > 0:
            cat_op_id = obter_categoria_financeira_id(
                conn, "Custo Operacional de Torra e Produção", "DESPESA"
            )
            lancamento_fin_id = criar_lancamento_interno(
                conn=conn,
                tipo="PAGAR",
                categoria_financeira_id=cat_op_id,
                descricao=f"Custo operacional de torra - Lote {op['codigo_lote']} ({op['produto_nome']})",
                valor_original=custo_op,
                data_competencia=hoje,
                data_vencimento=hoje + timedelta(days=10),
                origem_modulo="OPERACIONAL",
                origem_id=ordem_id,
                forma_pagamento="PIX",
                observacoes=f"Gás/energia/operação do lote {op['codigo_lote']}.",
                usuario_email=usuario_email,
            )

        obs_final = op["observacoes"] or ""
        if observacoes.strip():
            obs_final = f"{obs_final}\n[Conclusão]: {observacoes.strip()}".strip()

        conn.execute(
            text(
                """
                UPDATE ordens_producao
                SET status = 'CONCLUIDA',
                    quantidade_produzida = :qp,
                    peso_torrado_kg = :pt,
                    perda_torra_percentual = :perda,
                    custo_operacional = :cop,
                    custo_unitario_final = :cuf,
                    data_conclusao = :now,
                    observacoes = :obs,
                    atualizado_em = :now
                WHERE id = :id
                """
            ),
            {
                "qp": qtd_prod,
                "pt": peso_torrado,
                "perda": perda_pct,
                "cop": custo_op,
                "cuf": custo_unitario_final,
                "now": now,
                "obs": obs_final,
                "id": ordem_id,
            },
        )

        return {
            "ordem_id": ordem_id,
            "codigo_lote": op["codigo_lote"],
            "quantidade_produzida": qtd_prod,
            "perda_torra_percentual": perda_pct,
            "custo_unitario_final": custo_unitario_final,
            "lancamento_financeiro_id": lancamento_fin_id,
        }

def cancelar_ordem_producao(ordem_id: int, usuario_email: str, motivo: str = "") -> None:
    now = datetime.now(timezone.utc)
    with get_connection() as conn:
        op = conn.execute(
            text("SELECT * FROM ordens_producao WHERE id = :id"), {"id": ordem_id}
        ).mappings().first()
        if not op:
            raise RegraNegocioError("Ordem de produção não encontrada.")
        if op["status"] == "CONCLUIDA":
            raise RegraNegocioError("Não é possível cancelar uma ordem de produção já concluída.")
        if op["status"] == "CANCELADA":
            raise RegraNegocioError("Ordem de produção já está cancelada.")

        if op["status"] == "EM_PRODUCAO":
            insumos = conn.execute(
                text("SELECT * FROM ordens_producao_insumos WHERE ordem_producao_id = :oid"),
                {"oid": ordem_id},
            ).mappings().all()
            for ins in insumos:
                qtd_cons = float(ins["quantidade_consumida"])
                if qtd_cons > 0:
                    registrar_movimentacao_interna(
                        conn=conn,
                        produto_id=int(ins["insumo_id"]),
                        tipo_movimentacao="ESTORNO_CANCELAMENTO",
                        quantidade=qtd_cons,
                        origem_modulo="OPERACIONAL",
                        usuario_email=usuario_email,
                        custo_unitario=float(ins["custo_unitario_momento"]),
                        origem_id=ordem_id,
                        lote=op["codigo_lote"],
                        observacao=f"Estorno de insumos por cancelamento da OP {op['codigo_lote']}",
                    )

        obs_final = f"{op['observacoes'] or ''}\n[Cancelada por {usuario_email}: {motivo.strip()}]".strip()
        conn.execute(
            text(
                "UPDATE ordens_producao SET status = 'CANCELADA', observacoes = :obs, atualizado_em = :now "
                "WHERE id = :id"
            ),
            {"obs": obs_final, "now": now, "id": ordem_id},
        )

def listar_ordens_producao(status: Optional[str] = None) -> list[dict]:
    filtro = "WHERE op.status = :st" if status else ""
    params = {"st": status} if status else {}
    query = f"""
        SELECT
            op.*,
            p.sku AS produto_sku,
            p.nome AS produto_nome,
            p.unidade_medida
        FROM ordens_producao op
        JOIN produtos p ON p.id = op.produto_acabado_id
        {filtro}
        ORDER BY op.criado_em DESC, op.id DESC
    """
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(text(query), params).mappings().all()]

def obter_insumos_ordem(ordem_id: int) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            text(
                """
                SELECT opi.*, p.sku, p.nome AS insumo_nome, p.unidade_medida, p.estoque_atual
                FROM ordens_producao_insumos opi
                JOIN produtos p ON p.id = opi.insumo_id
                WHERE opi.ordem_producao_id = :oid
                ORDER BY opi.id
                """
            ),
            {"oid": ordem_id},
        ).mappings().all()
    return [dict(r) for r in rows]
