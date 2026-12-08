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

def _gerar_numero_compra(conn) -> str:
    ano = date.today().year
    prefixo = f"CMP-{ano}-"
    count = conn.execute(
        text("SELECT COUNT(*) FROM compras WHERE numero_pedido LIKE :pref"),
        {"pref": f"{prefixo}%"},
    ).scalar_one()
    seq = int(count) + 1
    while True:
        candidato = f"{prefixo}{seq:04d}"
        exists = conn.execute(
            text("SELECT 1 FROM compras WHERE numero_pedido = :num"),
            {"num": candidato},
        ).first()
        if not exists:
            return candidato
        seq += 1

def criar_compra(
    fornecedor_id: int,
    itens: list[dict],
    usuario_email: str,
    data_pedido: Optional[date] = None,
    data_previsao_entrega: Optional[date] = None,
    forma_pagamento: str = "BOLETO",
    prazo_pagamento_dias: int = 30,
    valor_frete: float = 0.0,
    observacoes: str = "",
    status_inicial: str = "PEDIDO_ENVIADO",
) -> dict:
    if not itens:
        raise RegraNegocioError("Adicione pelo menos um item ao pedido de compra.")
    if prazo_pagamento_dias < 0:
        raise RegraNegocioError("Prazo de pagamento não pode ser negativo.")
    if valor_frete < 0:
        raise RegraNegocioError("Valor do frete não pode ser negativo.")
    if status_inicial not in {"RASCUNHO", "PEDIDO_ENVIADO"}:
        raise RegraNegocioError("Status inicial inválido para pedido de compra.")

    dp = data_pedido or date.today()
    now = datetime.now(timezone.utc)

    with get_connection() as conn:
        forn = conn.execute(
            text("SELECT id, nome_fantasia, prazo_entrega_dias, ativo FROM fornecedores WHERE id = :id"),
            {"id": fornecedor_id},
        ).mappings().first()
        if not forn:
            raise RegraNegocioError("Fornecedor não encontrado.")
        if not forn["ativo"]:
            raise RegraNegocioError(f"Fornecedor '{forn['nome_fantasia']}' está inativo.")

        dpe = data_previsao_entrega or (dp + timedelta(days=int(forn["prazo_entrega_dias"])))
        subtotal_itens = 0.0
        itens_validados = []

        for item in itens:
            pid = int(item["produto_id"])
            qtd = round(float(item["quantidade"]), 3)
            custo = round(float(item["custo_unitario"]), 4)
            if qtd <= 0:
                raise RegraNegocioError("A quantidade de cada item da compra deve ser maior que zero.")
            if custo <= 0:
                raise RegraNegocioError("O custo unitário de cada item da compra deve ser maior que zero.")

            prod = conn.execute(
                text("SELECT id, nome, ativo FROM produtos WHERE id = :id"),
                {"id": pid},
            ).mappings().first()
            if not prod or not prod["ativo"]:
                raise RegraNegocioError(f"Produto ID {pid} inexistente ou inativo.")

            sub = round(qtd * custo, 2)
            subtotal_itens = round(subtotal_itens + sub, 2)
            itens_validados.append({"produto_id": pid, "quantidade": qtd, "custo_unitario": custo, "subtotal": sub})

        valor_total = round(subtotal_itens + float(valor_frete), 2)
        numero = _gerar_numero_compra(conn)

        compra_id = int(
            conn.execute(
                text(
                    """
                    INSERT INTO compras (
                        numero_pedido, fornecedor_id, data_pedido, data_previsao_entrega,
                        status, forma_pagamento, prazo_pagamento_dias, valor_frete,
                        valor_total, observacoes, criado_por, criado_em, atualizado_em
                    )
                    VALUES (
                        :num, :fid, :dp, :dpe,
                        :st, :forma, :prazo, :frete,
                        :total, :obs, :usuario, :now, :now
                    )
                    RETURNING id
                    """
                ),
                {
                    "num": numero,
                    "fid": fornecedor_id,
                    "dp": dp,
                    "dpe": dpe,
                    "st": status_inicial,
                    "forma": forma_pagamento,
                    "prazo": int(prazo_pagamento_dias),
                    "frete": round(float(valor_frete), 2),
                    "total": valor_total,
                    "obs": observacoes.strip(),
                    "usuario": usuario_email,
                    "now": now,
                },
            ).scalar_one()
        )

        for it in itens_validados:
            conn.execute(
                text(
                    "INSERT INTO compras_itens (compra_id, produto_id, quantidade, custo_unitario, subtotal) "
                    "VALUES (:cid, :pid, :qtd, :custo, :sub)"
                ),
                {
                    "cid": compra_id,
                    "pid": it["produto_id"],
                    "qtd": it["quantidade"],
                    "custo": it["custo_unitario"],
                    "sub": it["subtotal"],
                },
            )

        return {"id": compra_id, "numero_pedido": numero, "valor_total": valor_total}

def receber_compra(compra_id: int, usuario_email: str, lote: Optional[str] = None) -> dict:
    now = datetime.now(timezone.utc)
    hoje = date.today()

    with get_connection() as conn:
        compra = conn.execute(
            text(
                """
                SELECT c.*, f.nome_fantasia AS fornecedor_nome
                FROM compras c
                JOIN fornecedores f ON f.id = c.fornecedor_id
                WHERE c.id = :id
                """
            ),
            {"id": compra_id},
        ).mappings().first()

        if not compra:
            raise RegraNegocioError(f"Pedido de compra #{compra_id} não encontrado.")
        if compra["status"] == "RECEBIDA":
            raise RegraNegocioError(f"Pedido {compra['numero_pedido']} já foi recebido anteriormente.")
        if compra["status"] == "CANCELADA":
            raise RegraNegocioError(f"Pedido {compra['numero_pedido']} está cancelado e não pode ser recebido.")

        itens = conn.execute(
            text("SELECT * FROM compras_itens WHERE compra_id = :cid ORDER BY id"),
            {"cid": compra_id},
        ).mappings().all()
        if not itens:
            raise RegraNegocioError("Pedido de compra não possui itens para recebimento.")

        soma_subtotais = sum(float(i["subtotal"]) for i in itens)
        frete_total = float(compra["valor_frete"])

        movimentacoes = []
        for it in itens:
            qtd = float(it["quantidade"])
            sub = float(it["subtotal"])
            frete_item = (frete_total * (sub / soma_subtotais)) if soma_subtotais > 0 else 0.0
            custo_efetivo_unit = round((sub + frete_item) / qtd, 4)

            mov = registrar_movimentacao_interna(
                conn=conn,
                produto_id=int(it["produto_id"]),
                tipo_movimentacao="ENTRADA_COMPRA",
                quantidade=qtd,
                origem_modulo="COMPRAS",
                usuario_email=usuario_email,
                custo_unitario=custo_efetivo_unit,
                origem_id=compra_id,
                lote=lote or compra["numero_pedido"],
                observacao=f"Recebimento {compra['numero_pedido']} ({compra['fornecedor_nome']})",
                recalcular_custo_medio=True,
            )
            movimentacoes.append(mov)

        cat_desp_id = obter_categoria_financeira_id(
            conn, "Compra de Matéria-Prima e Insumos", "DESPESA"
        )
        vencimento = hoje + timedelta(days=int(compra["prazo_pagamento_dias"]))
        lancamento_id = criar_lancamento_interno(
            conn=conn,
            tipo="PAGAR",
            categoria_financeira_id=cat_desp_id,
            descricao=f"Compra {compra['numero_pedido']} - {compra['fornecedor_nome']}",
            valor_original=float(compra["valor_total"]),
            data_competencia=hoje,
            data_vencimento=vencimento,
            origem_modulo="COMPRAS",
            origem_id=compra_id,
            fornecedor_id=int(compra["fornecedor_id"]),
            forma_pagamento=str(compra["forma_pagamento"]),
            observacoes=f"Gerado automaticamente no recebimento do pedido {compra['numero_pedido']}.",
            usuario_email=usuario_email,
        )

        conn.execute(
            text(
                """
                UPDATE compras
                SET status = 'RECEBIDA',
                    data_recebimento = :now,
                    atualizado_em = :now
                WHERE id = :id
                """
            ),
            {"now": now, "id": compra_id},
        )

        return {
            "compra_id": compra_id,
            "numero_pedido": compra["numero_pedido"],
            "itens_recebidos": len(movimentacoes),
            "lancamento_financeiro_id": lancamento_id,
            "valor_total": float(compra["valor_total"]),
            "vencimento": vencimento,
        }

def cancelar_compra(compra_id: int, usuario_email: str, motivo: str = "") -> None:
    with get_connection() as conn:
        compra = conn.execute(
            text("SELECT id, numero_pedido, status, observacoes FROM compras WHERE id = :id"),
            {"id": compra_id},
        ).mappings().first()
        if not compra:
            raise RegraNegocioError("Pedido de compra não encontrado.")
        if compra["status"] == "RECEBIDA":
            raise RegraNegocioError(
                "Não é possível cancelar uma compra já recebida, pois o estoque e o contas a pagar "
                "já foram sensibilizados."
            )
        if compra["status"] == "CANCELADA":
            raise RegraNegocioError("Esta compra já está cancelada.")

        obs_final = f"{compra['observacoes'] or ''}\n[Cancelada por {usuario_email}: {motivo.strip()}]".strip()
        conn.execute(
            text(
                "UPDATE compras SET status = 'CANCELADA', observacoes = :obs, atualizado_em = :now "
                "WHERE id = :id"
            ),
            {"obs": obs_final, "now": datetime.now(timezone.utc), "id": compra_id},
        )

def listar_compras(status: Optional[str] = None) -> list[dict]:
    filtro = "WHERE c.status = :st" if status else ""
    params = {"st": status} if status else {}
    query = f"""
        SELECT
            c.*,
            f.nome_fantasia AS fornecedor_nome,
            (SELECT COUNT(*) FROM compras_itens ci WHERE ci.compra_id = c.id) AS qtd_itens
        FROM compras c
        JOIN fornecedores f ON f.id = c.fornecedor_id
        {filtro}
        ORDER BY c.criado_em DESC, c.id DESC
    """
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(text(query), params).mappings().all()]

def obter_itens_compra(compra_id: int) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            text(
                """
                SELECT ci.*, p.sku, p.nome AS produto_nome, p.unidade_medida
                FROM compras_itens ci
                JOIN produtos p ON p.id = ci.produto_id
                WHERE ci.compra_id = :cid
                ORDER BY ci.id
                """
            ),
            {"cid": compra_id},
        ).mappings().all()
    return [dict(r) for r in rows]
