from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import text
from sqlalchemy.engine import Connection

from src.database.connection import get_connection
from src.services.exceptions import RegraNegocioError

def obter_categoria_financeira_id(conn: Connection, nome_preferido: str, tipo_fallback: str) -> int:
    row = conn.execute(
        text("SELECT id FROM categorias_financeiras WHERE nome = :nome AND ativo = TRUE"),
        {"nome": nome_preferido},
    ).first()
    if row:
        return int(row[0])

    fallback = conn.execute(
        text("SELECT id FROM categorias_financeiras WHERE tipo = :tipo AND ativo = TRUE ORDER BY id LIMIT 1"),
        {"tipo": tipo_fallback},
    ).first()
    if fallback:
        return int(fallback[0])

    raise RegraNegocioError(f"Nenhuma categoria financeira ativa encontrada para o tipo {tipo_fallback}.")

def criar_lancamento_interno(
    conn: Connection,
    tipo: str,
    categoria_financeira_id: int,
    descricao: str,
    valor_original: float,
    data_vencimento: date,
    origem_modulo: str,
    usuario_email: str,
    data_competencia: Optional[date] = None,
    origem_id: Optional[int] = None,
    fornecedor_id: Optional[int] = None,
    cliente_id: Optional[int] = None,
    forma_pagamento: str = "PIX",
    observacoes: str = "",
) -> int:
    if tipo not in {"PAGAR", "RECEBER"}:
        raise RegraNegocioError("Tipo financeiro deve ser PAGAR ou RECEBER.")
    valor = round(float(valor_original), 2)
    if valor <= 0:
        raise RegraNegocioError("O valor do lançamento financeiro deve ser maior que zero.")
    if len(descricao.strip()) < 3:
        raise RegraNegocioError("Descrição do lançamento financeiro é obrigatória.")

    now = datetime.now(timezone.utc)
    comp = data_competencia or date.today()
    return int(
        conn.execute(
            text(
                """
                INSERT INTO lancamentos_financeiros (
                    tipo, categoria_financeira_id, descricao, fornecedor_id, cliente_id,
                    origem_modulo, origem_id, data_competencia, data_vencimento,
                    valor_original, valor_pago, status, forma_pagamento, observacoes,
                    criado_por, criado_em, atualizado_em
                )
                VALUES (
                    :tipo, :cat_id, :desc, :forn_id, :cli_id,
                    :orig_mod, :orig_id, :comp, :venc,
                    :val, 0.00, 'PENDENTE', :forma, :obs,
                    :usuario, :now, :now
                )
                RETURNING id
                """
            ),
            {
                "tipo": tipo,
                "cat_id": categoria_financeira_id,
                "desc": descricao.strip(),
                "forn_id": fornecedor_id,
                "cli_id": cliente_id,
                "orig_mod": origem_modulo,
                "orig_id": origem_id,
                "comp": comp,
                "venc": data_vencimento,
                "val": valor,
                "forma": forma_pagamento,
                "obs": observacoes.strip(),
                "usuario": usuario_email,
                "now": now,
            },
        ).scalar_one()
    )

def criar_lancamento_manual(
    tipo: str,
    categoria_financeira_id: int,
    descricao: str,
    valor_original: float,
    data_vencimento: date,
    usuario_email: str,
    data_competencia: Optional[date] = None,
    fornecedor_id: Optional[int] = None,
    cliente_id: Optional[int] = None,
    forma_pagamento: str = "PIX",
    observacoes: str = "",
    liquidar_agora: bool = False,
    conta_bancaria: str = "Conta Corrente Principal",
) -> int:
    with get_connection() as conn:
        lanc_id = criar_lancamento_interno(
            conn=conn,
            tipo=tipo,
            categoria_financeira_id=categoria_financeira_id,
            descricao=descricao,
            valor_original=valor_original,
            data_vencimento=data_vencimento,
            origem_modulo="MANUAL",
            usuario_email=usuario_email,
            data_competencia=data_competencia,
            fornecedor_id=fornecedor_id,
            cliente_id=cliente_id,
            forma_pagamento=forma_pagamento,
            observacoes=observacoes,
        )
        if liquidar_agora:
            liquidar_lancamento_interno(
                conn=conn,
                lancamento_id=lanc_id,
                valor_liquidado=valor_original,
                forma_pagamento=forma_pagamento,
                usuario_email=usuario_email,
                conta_bancaria=conta_bancaria,
                observacao="Liquidação imediata no lançamento manual",
            )
        return lanc_id

def liquidar_lancamento_interno(
    conn: Connection,
    lancamento_id: int,
    valor_liquidado: float,
    forma_pagamento: str,
    usuario_email: str,
    conta_bancaria: str = "Conta Corrente Principal",
    observacao: str = "",
    data_liquidacao: Optional[datetime] = None,
) -> dict:
    row = conn.execute(
        text(
            "SELECT id, valor_original, valor_pago, status "
            "FROM lancamentos_financeiros WHERE id = :id"
        ),
        {"id": lancamento_id},
    ).mappings().first()
    if not row:
        raise RegraNegocioError(f"Lançamento financeiro #{lancamento_id} não encontrado.")
    if row["status"] == "CANCELADO":
        raise RegraNegocioError("Não é possível liquidar um lançamento cancelado.")
    if row["status"] == "LIQUIDADO":
        raise RegraNegocioError("Este lançamento já está totalmente liquidado.")

    val_liq = round(float(valor_liquidado), 2)
    if val_liq <= 0:
        raise RegraNegocioError("O valor da liquidação deve ser maior que zero.")

    restante = round(float(row["valor_original"]) - float(row["valor_pago"]), 2)
    if val_liq > restante + 0.001:
        raise RegraNegocioError(
            f"Valor informado (R$ {val_liq:.2f}) excede o saldo em aberto (R$ {restante:.2f})."
        )

    novo_valor_pago = round(min(float(row["valor_original"]), float(row["valor_pago"]) + val_liq), 2)
    novo_status = "LIQUIDADO" if novo_valor_pago >= round(float(row["valor_original"]), 2) - 0.001 else "PARCIAL"
    now = datetime.now(timezone.utc)
    dt_liq = data_liquidacao or now

    liq_id = conn.execute(
        text(
            """
            INSERT INTO liquidacoes_financeiras (
                lancamento_id, data_liquidacao, valor_liquidado, forma_pagamento,
                conta_bancaria, observacao, criado_por, criado_em
            )
            VALUES (:lid, :dt, :val, :forma, :conta, :obs, :usuario, :now)
            RETURNING id
            """
        ),
        {
            "lid": lancamento_id,
            "dt": dt_liq,
            "val": val_liq,
            "forma": forma_pagamento,
            "conta": conta_bancaria.strip() or "Conta Corrente Principal",
            "obs": observacao.strip(),
            "usuario": usuario_email,
            "now": now,
        },
    ).scalar_one()

    conn.execute(
        text(
            """
            UPDATE lancamentos_financeiros
            SET valor_pago = :vp,
                status = :st,
                atualizado_em = :now
            WHERE id = :id
            """
        ),
        {"vp": novo_valor_pago, "st": novo_status, "now": now, "id": lancamento_id},
    )

    return {
        "liquidacao_id": int(liq_id),
        "novo_status": novo_status,
        "valor_pago": novo_valor_pago,
        "saldo_restante": round(float(row["valor_original"]) - novo_valor_pago, 2),
    }

def liquidar_lancamento(
    lancamento_id: int,
    valor_liquidado: float,
    forma_pagamento: str,
    usuario_email: str,
    conta_bancaria: str = "Conta Corrente Principal",
    observacao: str = "",
) -> dict:
    with get_connection() as conn:
        return liquidar_lancamento_interno(
            conn=conn,
            lancamento_id=lancamento_id,
            valor_liquidado=valor_liquidado,
            forma_pagamento=forma_pagamento,
            usuario_email=usuario_email,
            conta_bancaria=conta_bancaria,
            observacao=observacao,
        )

def cancelar_lancamento(lancamento_id: int, motivo: str, usuario_email: str) -> None:
    with get_connection() as conn:
        row = conn.execute(
            text("SELECT id, origem_modulo, valor_pago, status FROM lancamentos_financeiros WHERE id = :id"),
            {"id": lancamento_id},
        ).mappings().first()
        if not row:
            raise RegraNegocioError("Lançamento financeiro não encontrado.")
        if row["origem_modulo"] != "MANUAL":
            raise RegraNegocioError(
                f"Lançamento gerado automaticamente pelo módulo {row['origem_modulo']}. "
                "O cancelamento deve ser efetuado na operação de origem para manter integridade."
            )
        if float(row["valor_pago"]) > 0:
            raise RegraNegocioError("Não é possível cancelar um lançamento que já possui liquidações registradas.")
        if row["status"] == "CANCELADO":
            raise RegraNegocioError("Lançamento já se encontra cancelado.")

        conn.execute(
            text(
                "UPDATE lancamentos_financeiros "
                "SET status = 'CANCELADO', observacoes = :obs, atualizado_em = :now WHERE id = :id"
            ),
            {
                "obs": f"Cancelado por {usuario_email}: {motivo.strip()}",
                "now": datetime.now(timezone.utc),
                "id": lancamento_id,
            },
        )

def listar_lancamentos(
    tipo: Optional[str] = None,
    status: Optional[str] = None,
    origem_modulo: Optional[str] = None,
) -> list[dict]:
    clauses = []
    params: dict = {}
    if tipo:
        clauses.append("lf.tipo = :tipo")
        params["tipo"] = tipo
    if status:
        clauses.append("lf.status = :status")
        params["status"] = status
    if origem_modulo:
        clauses.append("lf.origem_modulo = :orig")
        params["orig"] = origem_modulo
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    query = f"""
        SELECT
            lf.*,
            cf.nome AS categoria_nome,
            COALESCE(f.nome_fantasia, c.nome, '—') AS parceiro_nome
        FROM lancamentos_financeiros lf
        JOIN categorias_financeiras cf ON cf.id = lf.categoria_financeira_id
        LEFT JOIN fornecedores f ON f.id = lf.fornecedor_id
        LEFT JOIN clientes c ON c.id = lf.cliente_id
        {where_sql}
        ORDER BY lf.data_vencimento ASC, lf.id DESC
    """
    hoje = date.today()
    with get_connection() as conn:
        rows = [dict(r) for r in conn.execute(text(query), params).mappings().all()]

    for r in rows:
        venc = r["data_vencimento"]
        if isinstance(venc, str):
            venc = date.fromisoformat(venc[:10])
        elif isinstance(venc, datetime):
            venc = venc.date()
        r["saldo_aberto"] = round(float(r["valor_original"]) - float(r["valor_pago"]), 2)
        r["atrasado"] = bool(r["status"] in {"PENDENTE", "PARCIAL"} and venc < hoje)
        r["situacao_exibicao"] = "ATRASADO" if r["atrasado"] else r["status"]
    return rows

def listar_fluxo_caixa_realizado() -> list[dict]:
    with get_connection() as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                text(
                    "SELECT * FROM vw_fluxo_caixa_realizado "
                    "ORDER BY data_liquidacao ASC, liquidacao_id ASC"
                )
            ).mappings().all()
        ]

    saldo = 0.0
    for r in rows:
        saldo = round(saldo + float(r["impacto_caixa"]), 2)
        r["saldo_acumulado"] = saldo
    rows.reverse()
    return rows

def obter_resumo_financeiro() -> dict:
    hoje = date.today()
    with get_connection() as conn:
        lancs = conn.execute(
            text(
                "SELECT tipo, status, valor_original, valor_pago, data_vencimento "
                "FROM lancamentos_financeiros WHERE status <> 'CANCELADO'"
            )
        ).mappings().all()

        realizado_in = conn.execute(
            text(
                "SELECT COALESCE(SUM(valor_liquidado), 0) "
                "FROM vw_fluxo_caixa_realizado WHERE direcao = 'ENTRADA'"
            )
        ).scalar_one()
        realizado_out = conn.execute(
            text(
                "SELECT COALESCE(SUM(valor_liquidado), 0) "
                "FROM vw_fluxo_caixa_realizado WHERE direcao = 'SAIDA'"
            )
        ).scalar_one()

    a_receber_aberto = 0.0
    a_pagar_aberto = 0.0
    atrasado_receber = 0.0
    atrasado_pagar = 0.0

    for item in lancs:
        if item["status"] in {"PENDENTE", "PARCIAL"}:
            aberto = float(item["valor_original"]) - float(item["valor_pago"])
            venc = item["data_vencimento"]
            if isinstance(venc, str):
                venc = date.fromisoformat(venc[:10])
            elif isinstance(venc, datetime):
                venc = venc.date()
            if item["tipo"] == "RECEBER":
                a_receber_aberto += aberto
                if venc < hoje:
                    atrasado_receber += aberto
            else:
                a_pagar_aberto += aberto
                if venc < hoje:
                    atrasado_pagar += aberto

    entradas = round(float(realizado_in), 2)
    saidas = round(float(realizado_out), 2)
    saldo_caixa = round(entradas - saidas, 2)
    saldo_projetado = round(saldo_caixa + a_receber_aberto - a_pagar_aberto, 2)

    return {
        "entradas_realizadas": entradas,
        "saidas_realizadas": saidas,
        "saldo_caixa": saldo_caixa,
        "a_receber_aberto": round(a_receber_aberto, 2),
        "a_pagar_aberto": round(a_pagar_aberto, 2),
        "atrasado_receber": round(atrasado_receber, 2),
        "atrasado_pagar": round(atrasado_pagar, 2),
        "saldo_projetado": saldo_projetado,
    }
