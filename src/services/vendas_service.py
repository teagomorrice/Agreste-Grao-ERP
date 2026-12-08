from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import text

from src.database.connection import get_connection
from src.services.estoque_service import registrar_movimentacao_interna
from src.services.exceptions import RegraNegocioError
from src.services.financeiro_service import (
    criar_lancamento_interno,
    liquidar_lancamento_interno,
    obter_categoria_financeira_id,
)

def _gerar_numero_venda(conn) -> str:
    ano = date.today().year
    prefixo = f"VND-{ano}-"
    count = conn.execute(
        text("SELECT COUNT(*) FROM vendas WHERE numero_venda LIKE :pref"),
        {"pref": f"{prefixo}%"},
    ).scalar_one()
    seq = int(count) + 1
    while True:
        candidato = f"{prefixo}{seq:04d}"
        exists = conn.execute(
            text("SELECT 1 FROM vendas WHERE numero_venda = :num"),
            {"num": candidato},
        ).first()
        if not exists:
            return candidato
        seq += 1

def criar_venda(
    cliente_id: int,
    canal_venda: str,
    itens: list[dict],
    usuario_email: str,
    forma_pagamento: str = "PIX",
    prazo_pagamento_dias: int = 0,
    desconto_valor: float = 0.0,
    observacoes: str = "",
    status_inicial: str = "ORCAMENTO",
) -> dict:
    if canal_venda not in {"B2B_ATACADO", "LOJA_FISICA", "ECOMMERCE", "ASSINATURA"}:
        raise RegraNegocioError("Canal de venda inválido.")
    if status_inicial not in {"ORCAMENTO", "CONFIRMADA"}:
        raise RegraNegocioError("Status inicial inválido (use ORCAMENTO ou CONFIRMADA).")
    if not itens:
        raise RegraNegocioError("Adicione pelo menos um produto à venda.")
    if prazo_pagamento_dias < 0 or desconto_valor < 0:
        raise RegraNegocioError("Prazo de pagamento e desconto não podem ser negativos.")

    now = datetime.now(timezone.utc)
    with get_connection() as conn:
        cli = conn.execute(
            text("SELECT id, nome, ativo FROM clientes WHERE id = :id"),
            {"id": cliente_id},
        ).mappings().first()
        if not cli or not cli["ativo"]:
            raise RegraNegocioError("Cliente não encontrado ou inativo.")

        subtotal = 0.0
        itens_validados = []
        for item in itens:
            pid = int(item["produto_id"])
            qtd = round(float(item["quantidade"]), 3)
            preco = round(float(item["preco_unitario"]), 2)
            if qtd <= 0 or preco <= 0:
                raise RegraNegocioError("Quantidade e preço unitário de venda devem ser maiores que zero.")

            prod = conn.execute(
                text("SELECT id, nome, tipo, custo_medio, ativo FROM produtos WHERE id = :id"),
                {"id": pid},
            ).mappings().first()
            if not prod or not prod["ativo"]:
                raise RegraNegocioError(f"Produto ID {pid} não encontrado ou inativo.")
            if prod["tipo"] != "PRODUTO_ACABADO":
                raise RegraNegocioError(
                    f"O item '{prod['nome']}' é um INSUMO e não pode ser comercializado como produto acabado."
                )

            sub = round(qtd * preco, 2)
            subtotal = round(subtotal + sub, 2)
            itens_validados.append(
                {
                    "produto_id": pid,
                    "quantidade": qtd,
                    "preco_unitario": preco,
                    "custo_unitario_momento": float(prod["custo_medio"]),
                    "subtotal": sub,
                }
            )

        desc = round(float(desconto_valor), 2)
        if desc >= subtotal:
            raise RegraNegocioError("O desconto não pode ser igual ou superior ao subtotal da venda.")

        valor_total = round(subtotal - desc, 2)
        numero = _gerar_numero_venda(conn)

        venda_id = int(
            conn.execute(
                text(
                    """
                    INSERT INTO vendas (
                        numero_venda, cliente_id, canal_venda, data_venda, status,
                        forma_pagamento, prazo_pagamento_dias, desconto_valor,
                        valor_subtotal, valor_total, custo_total_mercadoria,
                        observacoes, criado_por, criado_em, atualizado_em
                    )
                    VALUES (
                        :num, :cid, :canal, :now, :st,
                        :forma, :prazo, :desc,
                        :sub, :tot, 0.00,
                        :obs, :usuario, :now, :now
                    )
                    RETURNING id
                    """
                ),
                {
                    "num": numero,
                    "cid": cliente_id,
                    "canal": canal_venda,
                    "now": now,
                    "st": status_inicial,
                    "forma": forma_pagamento,
                    "prazo": int(prazo_pagamento_dias),
                    "desc": desc,
                    "sub": subtotal,
                    "tot": valor_total,
                    "obs": observacoes.strip(),
                    "usuario": usuario_email,
                },
            ).scalar_one()
        )

        for it in itens_validados:
            conn.execute(
                text(
                    """
                    INSERT INTO vendas_itens (
                        venda_id, produto_id, quantidade, preco_unitario,
                        custo_unitario_momento, subtotal
                    )
                    VALUES (:vid, :pid, :qtd, :preco, :custo, :sub)
                    """
                ),
                {
                    "vid": venda_id,
                    "pid": it["produto_id"],
                    "qtd": it["quantidade"],
                    "preco": it["preco_unitario"],
                    "custo": it["custo_unitario_momento"],
                    "sub": it["subtotal"],
                },
            )

        return {"id": venda_id, "numero_venda": numero, "valor_total": valor_total}

def faturar_venda(
    venda_id: int,
    usuario_email: str,
    liquidar_imediato: bool = False,
    conta_bancaria: str = "Conta Corrente Principal",
) -> dict:
    now = datetime.now(timezone.utc)
    hoje = date.today()

    with get_connection() as conn:
        venda = conn.execute(
            text(
                """
                SELECT v.*, c.nome AS cliente_nome, c.limite_credito
                FROM vendas v
                JOIN clientes c ON c.id = v.cliente_id
                WHERE v.id = :id
                """
            ),
            {"id": venda_id},
        ).mappings().first()

        if not venda:
            raise RegraNegocioError("Venda não encontrada.")
        if venda["status"] == "FATURADA":
            raise RegraNegocioError(f"Venda {venda['numero_venda']} já foi faturada.")
        if venda["status"] == "CANCELADA":
            raise RegraNegocioError(f"Venda {venda['numero_venda']} está cancelada e não pode ser faturada.")

        prazo = int(venda["prazo_pagamento_dias"])
        limite = float(venda["limite_credito"])
        if prazo > 0 and not liquidar_imediato and limite > 0:
            em_aberto = float(
                conn.execute(
                    text(
                        """
                        SELECT COALESCE(SUM(valor_original - valor_pago), 0)
                        FROM lancamentos_financeiros
                        WHERE cliente_id = :cid
                          AND tipo = 'RECEBER'
                          AND status IN ('PENDENTE', 'PARCIAL')
                        """
                    ),
                    {"cid": venda["cliente_id"]},
                ).scalar_one()
            )
            if em_aberto + float(venda["valor_total"]) > limite + 0.01:
                raise RegraNegocioError(
                    f"Limite de crédito excedido para '{venda['cliente_nome']}'. "
                    f"Limite: R$ {limite:.2f} | Em aberto: R$ {em_aberto:.2f} | "
                    f"Nova venda: R$ {float(venda['valor_total']):.2f}. "
                    "Fature à vista ou solicite quitação de títulos pendentes."
                )

        itens = conn.execute(
            text(
                """
                SELECT vi.*, p.custo_medio AS custo_atual_prod
                FROM vendas_itens vi
                JOIN produtos p ON p.id = vi.produto_id
                WHERE vi.venda_id = :vid
                ORDER BY vi.id
                """
            ),
            {"vid": venda_id},
        ).mappings().all()
        if not itens:
            raise RegraNegocioError("A venda não possui itens para faturamento.")

        custo_total_cmv = 0.0
        for it in itens:
            custo_momento = float(it["custo_atual_prod"])
            qtd = float(it["quantidade"])
            registrar_movimentacao_interna(
                conn=conn,
                produto_id=int(it["produto_id"]),
                tipo_movimentacao="SAIDA_VENDA",
                quantidade=qtd,
                origem_modulo="VENDAS",
                usuario_email=usuario_email,
                custo_unitario=custo_momento,
                origem_id=venda_id,
                observacao=f"Faturamento {venda['numero_venda']} - {venda['cliente_nome']}",
            )
            conn.execute(
                text("UPDATE vendas_itens SET custo_unitario_momento = :cm WHERE id = :id"),
                {"cm": custo_momento, "id": it["id"]},
            )
            custo_total_cmv = round(custo_total_cmv + (qtd * custo_momento), 2)

        cat_nome = (
            "Venda de Café B2B (Atacado)"
            if venda["canal_venda"] == "B2B_ATACADO"
            else "Venda de Café Varejo / E-commerce"
        )
        cat_rec_id = obter_categoria_financeira_id(conn, cat_nome, "RECEITA")
        vencimento = hoje if liquidar_imediato else (hoje + timedelta(days=prazo))

        lanc_id = criar_lancamento_interno(
            conn=conn,
            tipo="RECEBER",
            categoria_financeira_id=cat_rec_id,
            descricao=f"Venda {venda['numero_venda']} - {venda['cliente_nome']}",
            valor_original=float(venda["valor_total"]),
            data_competencia=hoje,
            data_vencimento=vencimento,
            origem_modulo="VENDAS",
            origem_id=venda_id,
            cliente_id=int(venda["cliente_id"]),
            forma_pagamento=str(venda["forma_pagamento"]),
            observacoes=f"Faturamento automático da venda {venda['numero_venda']} ({venda['canal_venda']}).",
            usuario_email=usuario_email,
        )

        if liquidar_imediato:
            liquidar_lancamento_interno(
                conn=conn,
                lancamento_id=lanc_id,
                valor_liquidado=float(venda["valor_total"]),
                forma_pagamento=str(venda["forma_pagamento"]),
                usuario_email=usuario_email,
                conta_bancaria=conta_bancaria,
                observacao=f"Recebimento à vista da venda {venda['numero_venda']}",
            )

        conn.execute(
            text(
                """
                UPDATE vendas
                SET status = 'FATURADA',
                    data_venda = :now,
                    custo_total_mercadoria = :cmv,
                    atualizado_em = :now
                WHERE id = :id
                """
            ),
            {"now": now, "cmv": custo_total_cmv, "id": venda_id},
        )

        margem_bruta = round(float(venda["valor_total"]) - custo_total_cmv, 2)
        return {
            "venda_id": venda_id,
            "numero_venda": venda["numero_venda"],
            "valor_total": float(venda["valor_total"]),
            "custo_total_mercadoria": custo_total_cmv,
            "margem_bruta": margem_bruta,
            "lancamento_financeiro_id": lanc_id,
            "liquidado": liquidar_imediato,
        }

def cancelar_venda(venda_id: int, usuario_email: str, motivo: str = "") -> None:
    now = datetime.now(timezone.utc)
    with get_connection() as conn:
        venda = conn.execute(
            text("SELECT * FROM vendas WHERE id = :id"), {"id": venda_id}
        ).mappings().first()
        if not venda:
            raise RegraNegocioError("Venda não encontrada.")
        if venda["status"] == "CANCELADA":
            raise RegraNegocioError("Esta venda já está cancelada.")

        if venda["status"] == "FATURADA":
            lanc = conn.execute(
                text(
                    "SELECT id, valor_pago, status FROM lancamentos_financeiros "
                    "WHERE origem_modulo = 'VENDAS' AND origem_id = :vid AND status <> 'CANCELADO'"
                ),
                {"vid": venda_id},
            ).mappings().first()
            if lanc and float(lanc["valor_pago"]) > 0:
                raise RegraNegocioError(
                    "Esta venda já possui recebimento liquidado no Fluxo de Caixa. "
                    "Para preservar a integridade contábil, não é permitido cancelá-la diretamente."
                )

            itens = conn.execute(
                text("SELECT * FROM vendas_itens WHERE venda_id = :vid"),
                {"vid": venda_id},
            ).mappings().all()
            for it in itens:
                registrar_movimentacao_interna(
                    conn=conn,
                    produto_id=int(it["produto_id"]),
                    tipo_movimentacao="ESTORNO_CANCELAMENTO",
                    quantidade=float(it["quantidade"]),
                    origem_modulo="VENDAS",
                    usuario_email=usuario_email,
                    custo_unitario=float(it["custo_unitario_momento"]),
                    origem_id=venda_id,
                    observacao=f"Estorno de estoque por cancelamento da venda {venda['numero_venda']}",
                )

            if lanc:
                conn.execute(
                    text(
                        "UPDATE lancamentos_financeiros "
                        "SET status = 'CANCELADO', observacoes = :obs, atualizado_em = :now "
                        "WHERE id = :id"
                    ),
                    {
                        "obs": f"Cancelado automaticamente pelo estorno da venda {venda['numero_venda']}.",
                        "now": now,
                        "id": lanc["id"],
                    },
                )

        obs_final = f"{venda['observacoes'] or ''}\n[Cancelada por {usuario_email}: {motivo.strip()}]".strip()
        conn.execute(
            text(
                "UPDATE vendas SET status = 'CANCELADA', observacoes = :obs, atualizado_em = :now "
                "WHERE id = :id"
            ),
            {"obs": obs_final, "now": now, "id": venda_id},
        )

def listar_vendas(status: Optional[str] = None) -> list[dict]:
    filtro = "WHERE v.status = :st" if status else ""
    params = {"st": status} if status else {}
    query = f"""
        SELECT
            v.*,
            c.nome AS cliente_nome,
            c.segmento AS cliente_segmento,
            (SELECT COUNT(*) FROM vendas_itens vi WHERE vi.venda_id = v.id) AS qtd_itens
        FROM vendas v
        JOIN clientes c ON c.id = v.cliente_id
        {filtro}
        ORDER BY v.data_venda DESC, v.id DESC
    """
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(text(query), params).mappings().all()]

def obter_itens_venda(venda_id: int) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            text(
                """
                SELECT vi.*, p.sku, p.nome AS produto_nome, p.unidade_medida
                FROM vendas_itens vi
                JOIN produtos p ON p.id = vi.produto_id
                WHERE vi.venda_id = :vid
                ORDER BY vi.id
                """
            ),
            {"vid": venda_id},
        ).mappings().all()
    return [dict(r) for r in rows]

def gerar_comprovante_texto(venda_id: int) -> str:
    with get_connection() as conn:
        venda = conn.execute(
            text(
                """
                SELECT v.*, c.nome AS cliente_nome, c.documento AS cliente_doc,
                       c.cidade AS cliente_cidade, c.estado AS cliente_uf
                FROM vendas v
                JOIN clientes c ON c.id = v.cliente_id
                WHERE v.id = :id
                """
            ),
            {"id": venda_id},
        ).mappings().first()
        if not venda:
            raise RegraNegocioError("Venda não encontrada.")

    itens = obter_itens_venda(venda_id)
    linhas = [
        "============================================================",
        "             AGRESTE GRÃO — TORREFAÇÃO ARTESANAL            ",
        "                 COMPROVANTE DE OPERAÇÃO                    ",
        "============================================================",
        f"Número:          {venda['numero_venda']}",
        f"Status:          {venda['status']}",
        f"Data/Hora:       {str(venda['data_venda'])[:19]}",
        f"Canal:           {venda['canal_venda']}",
        f"Cliente:         {venda['cliente_nome']} ({venda['cliente_doc']})",
        f"Localidade:      {venda['cliente_cidade']}/{venda['cliente_uf']}",
        f"Pagamento:       {venda['forma_pagamento']} (Prazo: {venda['prazo_pagamento_dias']} dias)",
        f"Responsável:     {venda['criado_por']}",
        "------------------------------------------------------------",
        "ITENS DA VENDA:",
    ]
    for idx, it in enumerate(itens, start=1):
        linhas.append(
            f" {idx:02d}. [{it['sku']}] {it['produto_nome']}\n"
            f"     Qtd: {float(it['quantidade']):.2f} {it['unidade_medida']} x "
            f"R$ {float(it['preco_unitario']):.2f} = R$ {float(it['subtotal']):.2f}"
        )
    linhas.extend(
        [
            "------------------------------------------------------------",
            f"Subtotal:        R$ {float(venda['valor_subtotal']):,.2f}",
            f"Desconto:        R$ {float(venda['desconto_valor']):,.2f}",
            f"TOTAL LIQUIDO:   R$ {float(venda['valor_total']):,.2f}",
            "============================================================",
            "Agreste Grão ERP • Garanhuns/PE • Documento sem valor fiscal",
        ]
    )
    return "\n".join(linhas)
