"""
src/limpieza.py — Criterio 2: Limpieza / Transformación → capa STAGE (10 pts)
ESTE ES EL PASO MÁS IMPORTANTE. Cada decisión está justificada con comentarios.
Decisión de carga: MERGE/UPSERT simulado con DELETE+INSERT por lote para soportar
re-procesamiento y registros nuevos sin duplicar.
"""

import pandas as pd
import logging
from datetime import datetime
from sqlalchemy import text
from src.db import get_engine

log = logging.getLogger(__name__)
NOW = datetime.now()  # Timestamp de actualización, se inyecta en todas las tablas


# ══════════════════════════════════════════════════════════════════
# HELPERS COMPARTIDOS
# ══════════════════════════════════════════════════════════════════

def limpiar_textos(df: pd.DataFrame, columnas: list) -> pd.DataFrame:
    """Texto → MAYÚSCULAS, strip de espacios. Requerimiento explícito de la prueba."""
    for col in columnas:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip().str.upper()
    return df


def a_numerico(df: pd.DataFrame, columnas: list, tipo=float) -> pd.DataFrame:
    """Convierte columnas a numérico; valores no convertibles → NaN."""
    for col in columnas:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype(tipo if tipo == float else "Int64")
    return df


def a_fecha(df: pd.DataFrame, columnas: list) -> pd.DataFrame:
    """Parsea fechas con inferencia automática de formato."""
    for col in columnas:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce", infer_datetime_format=True)
    return df


def eliminar_nulos_totales(df: pd.DataFrame) -> pd.DataFrame:
    """Elimina filas donde TODOS los campos son nulos. Requerimiento explícito."""
    before = len(df)
    df = df.dropna(how="all")
    dropped = before - len(df)
    if dropped:
        log.info(f"    Eliminadas {dropped} filas con todos los campos nulos")
    return df


def eliminar_duplicados(df: pd.DataFrame, subset: list) -> pd.DataFrame:
    """En caso de duplicados por clave, queda el primer registro."""
    before = len(df)
    df = df.drop_duplicates(subset=subset, keep="first")
    dropped = before - len(df)
    if dropped:
        log.info(f"    Eliminados {dropped} duplicados (clave: {subset})")
    return df


def cargar_stage(df: pd.DataFrame, tabla: str, engine, pk: str):
    """
    Carga a STAGE con lógica re-procesable:
    DELETE registros existentes por PK → INSERT nuevos.
    Soporta re-ejecución y nuevos registros sin duplicar.
    """
    with engine.begin() as conn:
        # Crear tabla si no existe (primera ejecución)
        df.head(0).to_sql(tabla, conn, schema="STAGE", if_exists="append", index=False)

        ids = tuple(df[pk].dropna().astype(str).tolist())
        if ids:
            placeholders = ", ".join([f"'{i}'" for i in ids])
            conn.execute(text(f"DELETE FROM STAGE.{tabla} WHERE {pk} IN ({placeholders})"))

        df.to_sql(tabla, conn, schema="STAGE", if_exists="append", index=False, chunksize=500)
    log.info(f"    [OK] STAGE.{tabla} -> {len(df)} registros cargados")


# ══════════════════════════════════════════════════════════════════
# LIMPIEZA: CUSTOMERS
# ══════════════════════════════════════════════════════════════════

def limpiar_customers(engine) -> pd.DataFrame:
    log.info("  [customers] Iniciando limpieza...")
    df = pd.read_sql("SELECT * FROM RAW.customers", engine)

    # IDs deben ser enteros
    df = a_numerico(df, ["customer_id"], tipo=int)

    # Textos en mayúsculas
    df = limpiar_textos(df, ["full_name", "email"])

    # Edad: debe ser entero positivo entre 0 y 120 (edades imposibles → NaN)
    #df = a_numerico(df, ["age"], tipo=float)
    #df.loc[~df["age"].between(0, 120), "age"] = None
    # Decisión: no eliminar clientes por edad inválida, sólo nullificar el campo

    # Fechas
    #df = a_fecha(df, ["registration_date"])

    # Filas completamente nulas
    df = eliminar_nulos_totales(df)

    # Duplicados por clave primaria
    df = eliminar_duplicados(df, subset=["customer_id"])

    # Timestamp de actualización (requerimiento explícito)
    df["updated_at"] = NOW

    cargar_stage(df, "customers", engine, pk="customer_id")
    return df


# ══════════════════════════════════════════════════════════════════
# LIMPIEZA: PRODUCTS
# ══════════════════════════════════════════════════════════════════

def limpiar_products(engine) -> pd.DataFrame:
    log.info("  [products] Iniciando limpieza...")
    df = pd.read_sql("SELECT * FROM RAW.products", engine)

    df = a_numerico(df, ["product_id"], tipo=int)
    df = limpiar_textos(df, ["product_name", "category"])
    
    # Precio: debe ser decimal positivo (precios negativos → NaN)
    df = a_numerico(df, ["price"], tipo=float)
    df.loc[df["price"] < 0, "price"] = None
    # Decisión: precio negativo es inválido; no podemos inferir el correcto

    #df.loc[df["cost"] < 0, "cost"] = None

    # Stock: entero no negativo
    #df = a_numerico(df, ["stock_quantity"], tipo=int)
    #df.loc[df["stock_quantity"] < 0, "stock_quantity"] = None

    df = eliminar_nulos_totales(df)
    df = eliminar_duplicados(df, subset=["product_id"])
    df["updated_at"] = NOW

    cargar_stage(df, "products", engine, pk="product_id")
    return df


# ══════════════════════════════════════════════════════════════════
# LIMPIEZA: ORDERS
# ══════════════════════════════════════════════════════════════════

def limpiar_orders(engine) -> pd.DataFrame:
    log.info("  [orders] Iniciando limpieza...")
    df = pd.read_sql("SELECT * FROM RAW.orders", engine)

    df = a_numerico(df, ["order_id", "customer_id", "product_id"], tipo=int)
    df = limpiar_textos(df, ["status", "payment_method", "shipping_country"])

    # Cantidades: deben ser > 0 (cantidad ≤ 0 es inválida)
    df = a_numerico(df, ["quantity"], tipo=float)
    df.loc[df["quantity"] <= 0, "quantity"] = None
    # Decisión: pedido con cantidad ≤ 0 no tiene sentido comercial → nullificar

    # Montos: decimales positivos
    #df = a_numerico(df, ["unit_price", "total_amount_usd", "discount_pct"], tipo=float)
    #df.loc[df["unit_price"] < 0, "unit_price"] = None
    #df.loc[df["total_amount_usd"] < 0, "total_amount_usd"] = None

    # Descuento: entre 0% y 100%
    #df.loc[~df["discount_pct"].between(0, 100), "discount_pct"] = None
    # Decisión: descuento > 100% implica que el cliente recibiría dinero → inválido

   # df = a_fecha(df, ["order_date", "delivery_date"])

    df = eliminar_nulos_totales(df)
    df = eliminar_duplicados(df, subset=["order_id"])
    df["updated_at"] = NOW

    cargar_stage(df, "orders", engine, pk="order_id")
    return df


# ══════════════════════════════════════════════════════════════════
# PUNTO DE ENTRADA
# ══════════════════════════════════════════════════════════════════

def run_limpieza():
    engine = get_engine()
    limpiar_customers(engine)
    limpiar_products(engine)
    limpiar_orders(engine)
    log.info("Limpieza STAGE completada.")
