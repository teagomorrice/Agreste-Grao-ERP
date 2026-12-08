from __future__ import annotations

from datetime import date, datetime
from typing import Any

import streamlit as st

def render_module_header(icon: str, title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="module-header">
            <h2>{icon} {title}</h2>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

def fmt_brl(valor: Any) -> str:
    try:
        num = float(valor or 0.0)
    except (TypeError, ValueError):
        num = 0.0
    sinal = "-" if num < 0 else ""
    num_abs = abs(num)
    formatted = f"{num_abs:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{sinal}R$ {formatted}"

def fmt_qtd(valor: Any, unidade: str = "") -> str:
    try:
        num = float(valor or 0.0)
    except (TypeError, ValueError):
        num = 0.0
    txt = f"{num:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{txt} {unidade}".strip()

def fmt_data(valor: Any, com_hora: bool = False) -> str:
    if valor is None or valor == "":
        return "—"
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y %H:%M" if com_hora else "%d/%m/%Y")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    texto = str(valor)
    try:
        if len(texto) >= 19 and com_hora:
            dt = datetime.fromisoformat(texto.replace("Z", "+00:00"))
            return dt.strftime("%d/%m/%Y %H:%M")
        d = date.fromisoformat(texto[:10])
        return d.strftime("%d/%m/%Y")
    except ValueError:
        return texto[:16]

FORMAS_PAGAMENTO = ["PIX", "BOLETO", "TRANSFERENCIA", "CARTAO_CREDITO", "CARTAO_DEBITO", "DINHEIRO"]
CANAIS_VENDA = ["B2B_ATACADO", "LOJA_FISICA", "ECOMMERCE", "ASSINATURA"]
PERFIS_TORRA = ["CLARA", "MEDIA", "MEDIA_ESCURA", "ESCURA"]
TIPOS_MOAGEM = ["GRAOS", "MOIDO_COADO", "MOIDO_ESPRESSO"]
SEGMENTOS_CLIENTE = ["B2B_CAFETERIA", "B2B_MERCADO", "B2B_RESTAURANTE", "B2C_VAREJO"]
UNIDADES_MEDIDA = ["kg", "un", "pct", "cx"]
