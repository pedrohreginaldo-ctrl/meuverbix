"""Agent tools for querying iPhones, price tables, and trade-in calculations."""

import json
from typing import Any, Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.config import settings
from app.services.price_table import generate_price_table_text

################ GET DATA ################

# iPhone prices loading
with open(settings.iphone_prices_path, encoding="utf-8") as f:
    IPHONE_PRICES = json.load(f)

# Trade-in table loading
with open(settings.tradein_path, encoding="utf-8") as f:
    TRADEIN_TABLE = json.load(f)

###########################################


class QueryiPhonesArgs(BaseModel):
    """Schema for iPhone offer filtering and ranking.

    Defines the parameters for querying the iPhone catalog with
    various filtering and sorting options.

    Attributes:
        modelo: iPhone model name (e.g., '14 pro').
        armazenamento: Storage capacity without 'GB' suffix.
        estado: Condition - 'novo' (new) or 'seminovo' (refurbished).
        ordenar: Sort order - 'mais_barato' or 'mais_caro'.
        limite: Number of results when sorting is applied.
    """

    modelo: str | None = Field(None, description="Nome do modelo, por ex.: '14 pro'")
    armazenamento: str | None = Field(
        None, description="GB sem o sufixo 'GB', ex.: '128', '256', '1TB'"
    )
    estado: Literal["novo", "seminovo"] | None = Field(
        None, description="'novo' ou 'seminovo'"
    )
    ordenar: Literal["mais_barato", "mais_caro"] | None = Field(
        None, description="Quando vazio devolve lista bruta"
    )
    limite: int | None = Field(
        1, description="Qtde. de registros quando ordenar for usado"
    )


@tool(args_schema=QueryiPhonesArgs)
def query_iphones(
    modelo: str | None = None,
    armazenamento: str | None = None,
    estado: str | None = None,
    ordenar: str | None = None,
    limite: int = 1,
) -> list[dict]:
    """Query or rank the current iPhone catalog.

    Args:
        modelo: iPhone model name (e.g., '14 pro').
        armazenamento: Storage capacity without 'GB' suffix (e.g., '128', '256', '1TB').
        estado: Condition - either 'novo' (new) or 'seminovo' (refurbished).
        ordenar: Sort order - 'mais_barato' (cheapest) or 'mais_caro' (most expensive).
        limite: Number of results to return when sorting is applied.

    Returns:
        List of dictionaries containing iPhone details with numeric price/storage,
        battery health percentage, and helper fields (`price_brl`, `storage_label`).
    """
    try:
        # Use the pre-loaded iPhone prices data
        itens: list[dict] = IPHONE_PRICES.copy()

        # Helper to normalize price values which may arrive as float (new format)
        # or legacy Brazilian formatted strings.
        def get_price_value(item: dict) -> float:
            price_raw = item.get("price", 0)
            if isinstance(price_raw, (int, float)):
                return float(price_raw)
            if isinstance(price_raw, str):
                cleaned = (
                    price_raw.replace("R$", "")
                    .replace(".", "")
                    .replace(",", ".")
                    .strip()
                )
                return float(cleaned)
            return 0.0

        def format_price_brl(value: float) -> str:
            return "R$ " + f"{value:,.2f}".replace(",", "_").replace(".", ",").replace(
                "_", "."
            )

        def parse_storage_value(value: Any) -> int | None:
            if value is None:
                return None
            if isinstance(value, (int, float)):
                return int(value)
            if isinstance(value, str):
                cleaned = value.strip().lower().replace("gb", "")
                if not cleaned:
                    return None
                if cleaned.endswith("tb"):
                    amount = cleaned[:-2].strip() or "1"
                    try:
                        return int(float(amount) * 1024)
                    except ValueError:
                        return None
                cleaned = cleaned.replace(",", ".")
                return int(float(cleaned))

        def format_storage_label(value: int | None) -> str:
            if value is None:
                return ""
            if value >= 1024 and value % 1024 == 0:
                tb_value = value // 1024
                return f"{tb_value} TB"
            return f"{value} GB"

        target_storage = parse_storage_value(armazenamento) if armazenamento else None

        # Filter items
        def corresponde(it: dict) -> bool:
            """Check if an item matches the filter criteria."""
            item_storage = parse_storage_value(it.get("storage"))
            return all(
                [
                    modelo.lower() in it["model"].lower() if modelo else True,
                    (item_storage == target_storage)
                    if target_storage is not None
                    else True,
                    estado.lower() == it["condition"].lower() if estado else True,
                ]
            )

        itens = [it for it in itens if corresponde(it)]

        # Sort items if requested
        if ordenar:
            reverso = ordenar == "mais_caro"
            itens = sorted(itens, key=get_price_value, reverse=reverso)[:limite]

        # Normalise outgoing payload: numeric price plus Brazilian formatted helper
        formatted_items = []
        for item in itens:
            price_value = get_price_value(item)
            storage_value = parse_storage_value(item.get("storage"))
            battery_value = item.get("battery", 100)  # Default to 100 if not present
            formatted_items.append(
                {
                    **item,
                    "price": price_value,
                    "price_brl": format_price_brl(price_value),
                    "storage": storage_value,
                    "storage_label": format_storage_label(storage_value),
                    "battery": battery_value,
                }
            )

        return formatted_items

    except Exception:
        if settings.raise_on_tool_error:
            raise
        return []


class GeneratePriceTableArgs(BaseModel):
    """Schema for price table text export."""

    value: str = Field(
        ..., description="Valor total da venda, ex.: '3500,00' ou '3500'."
    )


@tool(args_schema=GeneratePriceTableArgs)
def build_price_table_text(value: str) -> str:
    """Produce the installment table as Markdown text."""
    try:
        return generate_price_table_text(value)
    except Exception:
        if settings.raise_on_tool_error:
            raise
        return ""


#### TRADE-IN


class TradeInDeductionArgs(BaseModel):
    """Entrada para cálculo de troca."""

    iphone_model: str = Field(
        ...,
        description="Nome exato do modelo, igual ao troca.json. Ex: 'iPhone 11', 'iPhone 12 Pro Max'.",
    )
    storage_gb: int = Field(
        ...,
        description="Capacidade em GB. Ex: 64, 128, 256.",
    )

    low_wear_signs: bool = Field(
        False,
        description="Só sinais LEVES de uso (riscos superficiais, desgaste normal).",
    )
    mild_wear_signs: bool = Field(
        False,
        description="Sinais MÉDIOS/FORTES de uso (riscos mais marcados, pequenas batidas). Não combine com low_wear_signs.",
    )
    battery_under_85: bool = Field(
        False,
        description="Bateria com saúde abaixo de 85%.",
    )
    screen: bool = Field(
        False,
        description="Qualquer problema relevante de tela (trinca, mancha, burn-in, pixels mortos).",
    )
    back: bool = Field(
        False,
        description="Trinca ou dano visível na parte de trás (vidro/capa traseira).",
    )
    face_id: bool = Field(
        False,
        description="Face ID com defeito ou não funcionando corretamente.",
    )
    charge_dock: bool = Field(
        False,
        description="Entrada de carregamento com falha (não conecta ou carrega direito).",
    )
    camera: bool = Field(
        False,
        description="Alguma câmera (frontal ou traseira) com defeito relevante.",
    )


@tool(args_schema=TradeInDeductionArgs)
def calc_tradein_price(
    iphone_model: str,
    storage_gb: int,
    low_wear_signs: bool = False,
    mild_wear_signs: bool = False,
    battery_under_85: bool = False,
    screen: bool = False,
    back: bool = False,
    face_id: bool = False,
    charge_dock: bool = False,
    camera: bool = False,
) -> int:
    """Calcula o valor pago pelo iPhone do cliente em troca.

    Lógica:
    - Busca o preço base do modelo/armazenamento em troca.json.
    - Soma os descontos dos problemas marcados (usando a chave 'deductions').
    - Retorna preço final = preço base - descontos (mínimo 0).

    Retorno:
    - Inteiro em reais, ex: 1040 (R$ 1040,00).
    """
    # Monta chave de armazenamento igual ao JSON, ex: "64GB"
    storage_key = f"{storage_gb}GB"

    try:
        model_data = TRADEIN_TABLE[iphone_model]
        storage_data = model_data[storage_key]
    except KeyError:
        raise ValueError(
            f"Modelo ou armazenamento não encontrado em troca.json: "
            f"{iphone_model} {storage_key}"
        )

    base_price = storage_data["trade_in_price"]
    ded = storage_data["deductions"]

    # Desgaste cosmético: prioriza mild se os dois vierem True.
    if mild_wear_signs:
        cosmetic = ded["mild_wear_signs"]
    elif low_wear_signs:
        cosmetic = ded["low_wear_signs"]
    else:
        cosmetic = 0

    total_deduction = cosmetic

    if battery_under_85:
        total_deduction += ded["battery_under_85"]
    if screen:
        total_deduction += ded["screen"]
    if back:
        total_deduction += ded["back"]
    if face_id:
        total_deduction += ded["face_id"]
    if charge_dock:
        total_deduction += ded["charge_dock"]
    if camera:
        total_deduction += ded["camera"]

    final_price = max(base_price - total_deduction, 0)
    return final_price
