from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from src.database.connection import get_connection
from src.services.exceptions import RegraNegocioError

UFS_VALIDAS = {
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS",
    "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC",
    "SP", "SE", "TO",
}

def listar_categorias_produto(apenas_ativas: bool = False) -> list[dict]:
    filtro = "WHERE ativo = TRUE" if apenas_ativas else ""
    with get_connection() as conn:
        rows = conn.execute(
            text(f"SELECT * FROM categorias_produto {filtro} ORDER BY tipo_padrao, nome")
        ).mappings().all()
    return [dict(r) for r in rows]

def criar_categoria_produto(nome: str, tipo_padrao: str, descricao: str = "") -> int:
    nome_clean = nome.strip()
    if len(nome_clean) < 2:
        raise RegraNegocioError("O nome da categoria deve ter pelo menos 2 caracteres.")
    if tipo_padrao not in {"INSUMO", "PRODUTO_ACABADO"}:
        raise RegraNegocioError("Tipo padrão inválido. Use INSUMO ou PRODUTO_ACABADO.")
    now = datetime.now(timezone.utc)
    try:
        with get_connection() as conn:
            return int(
                conn.execute(
                    text(
                        "INSERT INTO categorias_produto (nome, tipo_padrao, descricao, ativo, criado_em, atualizado_em) "
                        "VALUES (:nome, :tipo, :desc, TRUE, :now, :now) RETURNING id"
                    ),
                    {"nome": nome_clean, "tipo": tipo_padrao, "desc": descricao.strip(), "now": now},
                ).scalar_one()
            )
    except IntegrityError as exc:
        raise RegraNegocioError(f"Já existe uma categoria cadastrada com o nome '{nome_clean}'.") from exc

def alternar_status_categoria_produto(categoria_id: int, ativo: bool) -> None:
    with get_connection() as conn:
        conn.execute(
            text("UPDATE categorias_produto SET ativo = :ativo, atualizado_em = :now WHERE id = :id"),
            {"ativo": ativo, "now": datetime.now(timezone.utc), "id": categoria_id},
        )

def listar_localizacoes(apenas_ativas: bool = False) -> list[dict]:
    filtro = "WHERE ativo = TRUE" if apenas_ativas else ""
    with get_connection() as conn:
        rows = conn.execute(
            text(f"SELECT * FROM localizacoes_estoque {filtro} ORDER BY codigo")
        ).mappings().all()
    return [dict(r) for r in rows]

def criar_localizacao(codigo: str, nome: str, descricao: str = "") -> int:
    cod = codigo.strip().upper()
    nm = nome.strip()
    if len(cod) < 2 or len(nm) < 2:
        raise RegraNegocioError("Código e nome da localização devem ter pelo menos 2 caracteres.")
    now = datetime.now(timezone.utc)
    try:
        with get_connection() as conn:
            return int(
                conn.execute(
                    text(
                        "INSERT INTO localizacoes_estoque (codigo, nome, descricao, ativo, criado_em, atualizado_em) "
                        "VALUES (:cod, :nm, :desc, TRUE, :now, :now) RETURNING id"
                    ),
                    {"cod": cod, "nm": nm, "desc": descricao.strip(), "now": now},
                ).scalar_one()
            )
    except IntegrityError as exc:
        raise RegraNegocioError(f"Já existe uma localização com o código '{cod}'.") from exc

def listar_produtos(tipo: Optional[str] = None, apenas_ativos: bool = False) -> list[dict]:
    clauses = []
    params: dict = {}
    if tipo:
        clauses.append("p.tipo = :tipo")
        params["tipo"] = tipo
    if apenas_ativos:
        clauses.append("p.ativo = TRUE")
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    query = f"""
        SELECT
            p.*,
            c.nome AS categoria_nome,
            l.codigo AS localizacao_codigo,
            l.nome AS localizacao_nome
        FROM produtos p
        JOIN categorias_produto c ON c.id = p.categoria_id
        JOIN localizacoes_estoque l ON l.id = p.localizacao_id
        {where_sql}
        ORDER BY p.tipo, p.nome
    """
    with get_connection() as conn:
        rows = conn.execute(text(query), params).mappings().all()
    return [dict(r) for r in rows]

def criar_produto(
    sku: str,
    nome: str,
    tipo: str,
    categoria_id: int,
    localizacao_id: int,
    unidade_medida: str,
    peso_unitario_kg: float,
    custo_medio: float,
    preco_venda: float,
    estoque_minimo: float,
    usuario_email: str,
) -> int:
    sku_clean = sku.strip().upper()
    nome_clean = nome.strip()
    if len(sku_clean) < 3:
        raise RegraNegocioError("O SKU deve possuir no mínimo 3 caracteres.")
    if len(nome_clean) < 3:
        raise RegraNegocioError("O nome do produto deve possuir no mínimo 3 caracteres.")
    if tipo not in {"INSUMO", "PRODUTO_ACABADO"}:
        raise RegraNegocioError("Tipo inválido. Utilize INSUMO ou PRODUTO_ACABADO.")
    if unidade_medida not in {"kg", "un", "pct", "cx"}:
        raise RegraNegocioError("Unidade de medida inválida.")
    if peso_unitario_kg <= 0:
        raise RegraNegocioError("Peso unitário deve ser maior que zero.")
    if custo_medio < 0 or preco_venda < 0 or estoque_minimo < 0:
        raise RegraNegocioError("Custo, preço de venda e estoque mínimo não podem ser negativos.")
    if tipo == "PRODUTO_ACABADO" and preco_venda <= 0:
        raise RegraNegocioError("Produtos acabados comercializáveis devem possuir preço de venda maior que zero.")

    now = datetime.now(timezone.utc)
    try:
        with get_connection() as conn:
            return int(
                conn.execute(
                    text(
                        """
                        INSERT INTO produtos (
                            sku, nome, tipo, categoria_id, localizacao_id, unidade_medida,
                            peso_unitario_kg, custo_medio, preco_venda, estoque_atual,
                            estoque_minimo, ativo, criado_por, criado_em, atualizado_em
                        )
                        VALUES (
                            :sku, :nome, :tipo, :cat_id, :loc_id, :un,
                            :peso, :custo, :preco, 0,
                            :emin, TRUE, :usuario, :now, :now
                        )
                        RETURNING id
                        """
                    ),
                    {
                        "sku": sku_clean,
                        "nome": nome_clean,
                        "tipo": tipo,
                        "cat_id": categoria_id,
                        "loc_id": localizacao_id,
                        "un": unidade_medida,
                        "peso": round(float(peso_unitario_kg), 4),
                        "custo": round(float(custo_medio), 4),
                        "preco": round(float(preco_venda), 2),
                        "emin": round(float(estoque_minimo), 3),
                        "usuario": usuario_email,
                        "now": now,
                    },
                ).scalar_one()
            )
    except IntegrityError as exc:
        raise RegraNegocioError(f"Já existe um produto cadastrado com o SKU '{sku_clean}'.") from exc

def atualizar_produto(
    produto_id: int,
    nome: str,
    categoria_id: int,
    localizacao_id: int,
    peso_unitario_kg: float,
    preco_venda: float,
    estoque_minimo: float,
    ativo: bool,
) -> None:
    if len(nome.strip()) < 3:
        raise RegraNegocioError("O nome do produto deve possuir no mínimo 3 caracteres.")
    if peso_unitario_kg <= 0 or preco_venda < 0 or estoque_minimo < 0:
        raise RegraNegocioError("Peso deve ser positivo e preço/estoque mínimo não podem ser negativos.")

    with get_connection() as conn:
        prod = conn.execute(
            text("SELECT id, tipo, estoque_atual FROM produtos WHERE id = :id"),
            {"id": produto_id},
        ).mappings().first()
        if not prod:
            raise RegraNegocioError("Produto não encontrado.")
        if prod["tipo"] == "PRODUTO_ACABADO" and preco_venda <= 0:
            raise RegraNegocioError("Produto acabado deve manter preço de venda maior que zero.")
        if not ativo and float(prod["estoque_atual"]) > 0:
            raise RegraNegocioError(
                "Não é permitido inativar um produto que ainda possui saldo positivo em estoque. "
                "Realize um ajuste ou movimentação de saída antes."
            )

        conn.execute(
            text(
                """
                UPDATE produtos
                SET nome = :nome,
                    categoria_id = :cat_id,
                    localizacao_id = :loc_id,
                    peso_unitario_kg = :peso,
                    preco_venda = :preco,
                    estoque_minimo = :emin,
                    ativo = :ativo,
                    atualizado_em = :now
                WHERE id = :id
                """
            ),
            {
                "nome": nome.strip(),
                "cat_id": categoria_id,
                "loc_id": localizacao_id,
                "peso": round(float(peso_unitario_kg), 4),
                "preco": round(float(preco_venda), 2),
                "emin": round(float(estoque_minimo), 3),
                "ativo": ativo,
                "now": datetime.now(timezone.utc),
                "id": produto_id,
            },
        )

def remover_ou_inativar_produto(produto_id: int) -> str:
    with get_connection() as conn:
        prod = conn.execute(
            text("SELECT id, estoque_atual FROM produtos WHERE id = :id"), {"id": produto_id}
        ).mappings().first()
        if not prod:
            raise RegraNegocioError("Produto não encontrado.")
        if float(prod["estoque_atual"]) > 0:
            raise RegraNegocioError("Não é possível remover/inativar produto com saldo em estoque.")

        refs = conn.execute(
            text(
                """
                SELECT
                    (SELECT COUNT(*) FROM movimentacoes_estoque WHERE produto_id = :id) +
                    (SELECT COUNT(*) FROM compras_itens WHERE produto_id = :id) +
                    (SELECT COUNT(*) FROM vendas_itens WHERE produto_id = :id) +
                    (SELECT COUNT(*) FROM ordens_producao WHERE produto_acabado_id = :id) +
                    (SELECT COUNT(*) FROM ordens_producao_insumos WHERE insumo_id = :id) AS total
                """
            ),
            {"id": produto_id},
        ).scalar_one()

        if int(refs) > 0:
            conn.execute(
                text("UPDATE produtos SET ativo = FALSE, atualizado_em = :now WHERE id = :id"),
                {"now": datetime.now(timezone.utc), "id": produto_id},
            )
            return "INATIVADO"

        conn.execute(text("DELETE FROM produtos WHERE id = :id"), {"id": produto_id})
        return "REMOVIDO"

def listar_fornecedores(apenas_ativos: bool = False) -> list[dict]:
    filtro = "WHERE ativo = TRUE" if apenas_ativos else ""
    with get_connection() as conn:
        rows = conn.execute(
            text(f"SELECT * FROM fornecedores {filtro} ORDER BY nome_fantasia")
        ).mappings().all()
    return [dict(r) for r in rows]

def criar_fornecedor(
    razao_social: str,
    nome_fantasia: str,
    documento: str,
    email: str,
    telefone: str,
    cidade: str,
    estado: str,
    prazo_entrega_dias: int,
    usuario_email: str,
) -> int:
    uf = estado.strip().upper()
    doc = documento.strip()
    if len(razao_social.strip()) < 3 or len(nome_fantasia.strip()) < 2:
        raise RegraNegocioError("Razão social e nome fantasia são obrigatórios.")
    if len(doc) < 11:
        raise RegraNegocioError("Informe um CPF ou CNPJ válido.")
    if uf not in UFS_VALIDAS:
        raise RegraNegocioError(f"UF '{uf}' inválida.")
    if prazo_entrega_dias < 0:
        raise RegraNegocioError("Prazo de entrega não pode ser negativo.")

    now = datetime.now(timezone.utc)
    try:
        with get_connection() as conn:
            return int(
                conn.execute(
                    text(
                        """
                        INSERT INTO fornecedores (
                            razao_social, nome_fantasia, documento, email, telefone,
                            cidade, estado, prazo_entrega_dias, ativo, criado_por, criado_em, atualizado_em
                        )
                        VALUES (
                            :rs, :nf, :doc, :em, :tel,
                            :cid, :uf, :prazo, TRUE, :usuario, :now, :now
                        )
                        RETURNING id
                        """
                    ),
                    {
                        "rs": razao_social.strip(),
                        "nf": nome_fantasia.strip(),
                        "doc": doc,
                        "em": email.strip(),
                        "tel": telefone.strip(),
                        "cid": cidade.strip(),
                        "uf": uf,
                        "prazo": int(prazo_entrega_dias),
                        "usuario": usuario_email,
                        "now": now,
                    },
                ).scalar_one()
            )
    except IntegrityError as exc:
        raise RegraNegocioError(f"Já existe um fornecedor cadastrado com o documento '{doc}'.") from exc

def atualizar_fornecedor(
    fornecedor_id: int,
    razao_social: str,
    nome_fantasia: str,
    email: str,
    telefone: str,
    cidade: str,
    estado: str,
    prazo_entrega_dias: int,
    ativo: bool,
) -> None:
    uf = estado.strip().upper()
    if uf not in UFS_VALIDAS:
        raise RegraNegocioError(f"UF '{uf}' inválida.")
    if prazo_entrega_dias < 0:
        raise RegraNegocioError("Prazo de entrega não pode ser negativo.")

    with get_connection() as conn:
        conn.execute(
            text(
                """
                UPDATE fornecedores
                SET razao_social = :rs,
                    nome_fantasia = :nf,
                    email = :em,
                    telefone = :tel,
                    cidade = :cid,
                    estado = :uf,
                    prazo_entrega_dias = :prazo,
                    ativo = :ativo,
                    atualizado_em = :now
                WHERE id = :id
                """
            ),
            {
                "rs": razao_social.strip(),
                "nf": nome_fantasia.strip(),
                "em": email.strip(),
                "tel": telefone.strip(),
                "cid": cidade.strip(),
                "uf": uf,
                "prazo": int(prazo_entrega_dias),
                "ativo": ativo,
                "now": datetime.now(timezone.utc),
                "id": fornecedor_id,
            },
        )

def listar_clientes(apenas_ativos: bool = False) -> list[dict]:
    filtro = "WHERE ativo = TRUE" if apenas_ativos else ""
    with get_connection() as conn:
        rows = conn.execute(
            text(f"SELECT * FROM clientes {filtro} ORDER BY nome")
        ).mappings().all()
    return [dict(r) for r in rows]

def criar_cliente(
    nome: str,
    segmento: str,
    documento: str,
    email: str,
    telefone: str,
    cidade: str,
    estado: str,
    limite_credito: float,
    usuario_email: str,
) -> int:
    uf = estado.strip().upper()
    doc = documento.strip()
    if len(nome.strip()) < 3:
        raise RegraNegocioError("Nome do cliente deve ter pelo menos 3 caracteres.")
    if segmento not in {"B2B_CAFETERIA", "B2B_MERCADO", "B2B_RESTAURANTE", "B2C_VAREJO"}:
        raise RegraNegocioError("Segmento de cliente inválido.")
    if len(doc) < 11:
        raise RegraNegocioError("Informe um CPF ou CNPJ válido.")
    if uf not in UFS_VALIDAS:
        raise RegraNegocioError(f"UF '{uf}' inválida.")
    if limite_credito < 0:
        raise RegraNegocioError("Limite de crédito não pode ser negativo.")

    now = datetime.now(timezone.utc)
    try:
        with get_connection() as conn:
            return int(
                conn.execute(
                    text(
                        """
                        INSERT INTO clientes (
                            nome, segmento, documento, email, telefone, cidade, estado,
                            limite_credito, ativo, criado_por, criado_em, atualizado_em
                        )
                        VALUES (
                            :nm, :seg, :doc, :em, :tel, :cid, :uf,
                            :lim, TRUE, :usuario, :now, :now
                        )
                        RETURNING id
                        """
                    ),
                    {
                        "nm": nome.strip(),
                        "seg": segmento,
                        "doc": doc,
                        "em": email.strip(),
                        "tel": telefone.strip(),
                        "cid": cidade.strip(),
                        "uf": uf,
                        "lim": round(float(limite_credito), 2),
                        "usuario": usuario_email,
                        "now": now,
                    },
                ).scalar_one()
            )
    except IntegrityError as exc:
        raise RegraNegocioError(f"Já existe um cliente cadastrado com o documento '{doc}'.") from exc

def atualizar_cliente(
    cliente_id: int,
    nome: str,
    segmento: str,
    email: str,
    telefone: str,
    cidade: str,
    estado: str,
    limite_credito: float,
    ativo: bool,
) -> None:
    uf = estado.strip().upper()
    if uf not in UFS_VALIDAS:
        raise RegraNegocioError(f"UF '{uf}' inválida.")
    if limite_credito < 0:
        raise RegraNegocioError("Limite de crédito não pode ser negativo.")

    with get_connection() as conn:
        conn.execute(
            text(
                """
                UPDATE clientes
                SET nome = :nm,
                    segmento = :seg,
                    email = :em,
                    telefone = :tel,
                    cidade = :cid,
                    estado = :uf,
                    limite_credito = :lim,
                    ativo = :ativo,
                    atualizado_em = :now
                WHERE id = :id
                """
            ),
            {
                "nm": nome.strip(),
                "seg": segmento,
                "em": email.strip(),
                "tel": telefone.strip(),
                "cid": cidade.strip(),
                "uf": uf,
                "lim": round(float(limite_credito), 2),
                "ativo": ativo,
                "now": datetime.now(timezone.utc),
                "id": cliente_id,
            },
        )

def listar_categorias_financeiras(tipo: Optional[str] = None, apenas_ativas: bool = True) -> list[dict]:
    clauses = []
    params: dict = {}
    if tipo:
        clauses.append("tipo = :tipo")
        params["tipo"] = tipo
    if apenas_ativas:
        clauses.append("ativo = TRUE")
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection() as conn:
        rows = conn.execute(
            text(f"SELECT * FROM categorias_financeiras {where_sql} ORDER BY tipo, nome"),
            params,
        ).mappings().all()
    return [dict(r) for r in rows]

def criar_categoria_financeira(nome: str, tipo: str, descricao: str = "") -> int:
    nm = nome.strip()
    if len(nm) < 3:
        raise RegraNegocioError("Nome da categoria financeira deve ter no mínimo 3 caracteres.")
    if tipo not in {"RECEITA", "DESPESA"}:
        raise RegraNegocioError("Tipo deve ser RECEITA ou DESPESA.")
    try:
        with get_connection() as conn:
            return int(
                conn.execute(
                    text(
                        "INSERT INTO categorias_financeiras (nome, tipo, descricao, ativo, criado_em) "
                        "VALUES (:nm, :tp, :desc, TRUE, :now) RETURNING id"
                    ),
                    {"nm": nm, "tp": tipo, "desc": descricao.strip(), "now": datetime.now(timezone.utc)},
                ).scalar_one()
            )
    except IntegrityError as exc:
        raise RegraNegocioError(f"Categoria financeira '{nm}' já existe.") from exc
