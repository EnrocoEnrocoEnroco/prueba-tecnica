
import re
import pandas as pd
import logging
from datetime import datetime
from sqlalchemy import text
from src.db import get_engine
from src.seguridad import run_seguridad

log = logging.getLogger(__name__)
NOW = datetime.now()  


# ============================================================
# GENERICOS — conversion de tipo
# ============================================================

def convertir_a_entero(df: pd.DataFrame, columnas: list) -> pd.DataFrame:
    for col in columnas:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
    return df


def convertir_a_decimal(df: pd.DataFrame, columnas: list) -> pd.DataFrame:
    """Convierte columnas a float. Valores no convertibles -> NaN."""
    for col in columnas:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def convertir_a_fecha(df: pd.DataFrame, columnas: list) -> pd.DataFrame:
    """
    Acomoda las fechas para que se guarden en el formato correcto
    """
    for col in columnas:
        if col in df.columns:
            normalizado = df[col].astype(str).str.replace(r"[/.]", "-", regex=True)
            df[col] = pd.to_datetime(normalizado, format="%Y-%m-%d", errors="coerce")
    return df


# ============================================================
# GENERICOS — normalizacion de texto
# ============================================================

def normalizar_texto_mayuscula(df: pd.DataFrame, columnas: list) -> pd.DataFrame:
    for col in columnas:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip().str.upper()
            df.loc[df[col].isin(["NAN", ""]), col] = None
    return df


# ============================================================
# GENERICOS — imputacion con valor fijo
# ============================================================

#Asignar Colombia a todos
def imputar_valor_fijo(df: pd.DataFrame, columna: str, valor) -> pd.DataFrame:
    df[columna] = valor
    return df

#
def imputar_si_invalido(df: pd.DataFrame, columna: str, es_invalido, valor_imputado) -> pd.DataFrame:
    df.loc[es_invalido, columna] = valor_imputado
    return df


# ============================================================
# GENERICOS — nulificacion por condicion
# ============================================================

def nulificar_fuera_de_rango(df: pd.DataFrame, columna: str, minimo, maximo) -> tuple:
   
    en_rango = df[columna].between(minimo, maximo).fillna(False)
    fuera_de_rango = (~en_rango) & df[columna].notna()
    df.loc[fuera_de_rango, columna] = pd.NA
    return df, fuera_de_rango


def nulificar_si_invalido(df: pd.DataFrame, columna: str, es_invalido) -> pd.DataFrame:
    df.loc[es_invalido, columna] = pd.NA
    return df


# ============================================================
# GENERICOS — mapeo a conjunto cerrado de valores
# ============================================================

def mapear_a_conjunto_valido(df: pd.DataFrame, columna: str, valores_validos: set, valor_default: str) -> pd.DataFrame:
    df[columna] = df[columna].where(df[columna].isin(valores_validos), valor_default)
    return df


def mapear_con_funcion(df: pd.DataFrame, columna: str, funcion_normalizadora) -> pd.DataFrame:
    df[columna] = df[columna].apply(funcion_normalizadora)
    return df


# ============================================================
# GENERICOS — deduplicacion con criterio de orden
# ============================================================

def eliminar_duplicados(df: pd.DataFrame, clave: str, ordenar_por: str = None, ascendente: bool = True) -> tuple:

    antes = len(df)
    if ordenar_por:
        df = df.sort_values(ordenar_por, ascending=ascendente, na_position="last")
    df = df.drop_duplicates(subset=[clave], keep="first")
    eliminados = antes - len(df)
    return df, eliminados


# ============================================================
# GENERICOS — integridad referencial
# ============================================================

def nulificar_fk_huerfana(df: pd.DataFrame, columna_fk: str, ids_validos: set) -> tuple:
    es_huerfana = df[columna_fk].notna() & ~df[columna_fk].isin(ids_validos)
    df.loc[es_huerfana, columna_fk] = pd.NA
    return df, es_huerfana.sum()


# ============================================================
# GENERICOS — carga re-procesable a STAGE
# ============================================================

def cargar_stage(df: pd.DataFrame, tabla: str, engine, pk: str) -> None:
   
    with engine.begin() as conn:
        df.head(0).to_sql(tabla, conn, schema="STAGE", if_exists="append", index=False)

        ids = tuple(df[pk].dropna().astype(str).tolist())
        if ids:
            placeholders = ", ".join([f"'{i}'" for i in ids])
            conn.execute(text(f"DELETE FROM STAGE.{tabla} WHERE {pk} IN ({placeholders})"))

        df.to_sql(tabla, conn, schema="STAGE", if_exists="append", index=False, chunksize=500)
    log.info(f"    [OK] STAGE.{tabla} -> {len(df)} registros cargados")


# ============================================================
# LIMPIEZA POR TABLA: CUSTOMERS
# ============================================================

def limpiar_customers(engine) -> pd.DataFrame:
    """
    Orden:
      1. customer_id entero, filas sin PK se descartan (no se pueden
         vincular a nada ni deduplicar).
      2. Texto en mayuscula (first_name, last_name, email, city).
      3. country -> valor fijo "COLOMBIA" 
      4. registration_date -> fecha estandar.
      5. age fuera de [0, 120] -> nulo 
      6. loyalty_tier fuera de {GOLD, SILVER, BRONZE} -> "NO DETERMINADO".
      7. Duplicados por customer_id -> conservar el de registration_date
         mas antigua.
    """
    log.info("  [customers] Iniciando limpieza...")
    df = pd.read_sql("SELECT * FROM RAW.customers", engine)

    df = convertir_a_entero(df, ["customer_id"])
    antes = len(df)
    df = df.dropna(subset=["customer_id"])
    if antes - len(df):
        log.info(f"    Eliminadas {antes - len(df)} filas sin customer_id (registros vacios)")

    df = normalizar_texto_mayuscula(df, ["first_name", "last_name", "email", "city"])

    df = imputar_valor_fijo(df, "country", "COLOMBIA")

    df = convertir_a_fecha(df, ["registration_date"])

    df = convertir_a_entero(df, ["age"])
    df, fuera_de_rango = nulificar_fuera_de_rango(df, "age", minimo=0, maximo=120)
    if fuera_de_rango.sum():
        log.info(f"    {fuera_de_rango.sum()} edades fuera de [0,120] -> NULL")

    df = normalizar_texto_mayuscula(df, ["loyalty_tier"])
    df = mapear_a_conjunto_valido(df, "loyalty_tier", {"GOLD", "SILVER", "BRONZE"}, "NO DETERMINADO")

    df, duplicados = eliminar_duplicados(df, clave="customer_id", ordenar_por="registration_date", ascendente=True)
    if duplicados:
        log.info(f"    Eliminados {duplicados} duplicados de customer_id (se conservo el de registro mas antiguo)")

    df["updated_at"] = NOW
    cargar_stage(df, "customers", engine, pk="customer_id")
    return df


# ============================================================
# LIMPIEZA POR TABLA: PRODUCTS
# ============================================================

def _normalizar_proveedor(valor) -> str:
    if pd.isna(valor):
        return "NO DETERMINADO"
    texto = str(valor).strip().upper()
    match = re.search(r"PROVEEDOR[_\s]?([A-Z])$", texto)
    return f"PROVEEDOR {match.group(1)}" if match else "NO DETERMINADO"


def _normalizar_active(valor) -> int:
    texto = str(valor).strip().upper()
    return 1 if texto in ("TRUE", "1") else 0


def limpiar_products(engine) -> pd.DataFrame:
    """
    Orden:
      1. product_id entero, filas sin PK se descartan.
      2. Texto en mayuscula (product_name, category).
      3. price_usd / cost_usd negativos -> 0 (no nulo: regla de negocio
         explicita pide reemplazo con 0, distinto del enfoque de
         nulificacion usado en customers.age).
      4. stock_units negativo -> 0.
      5. supplier normalizado a "PROVEEDOR [LETRA]" o "NO DETERMINADO".
      6. active colapsado a exactamente 2 valores (0/1).
      7. Duplicados por product_id -> eliminar 1, sin criterio de
         desempate especial.
    """
    log.info("  [products] Iniciando limpieza...")
    df = pd.read_sql("SELECT * FROM RAW.products", engine)

    df = convertir_a_entero(df, ["product_id"])
    antes = len(df)
    df = df.dropna(subset=["product_id"])
    if antes - len(df):
        log.info(f"    Eliminadas {antes - len(df)} filas sin product_id")

    df = normalizar_texto_mayuscula(df, ["product_name", "category"])

    df = convertir_a_decimal(df, ["price_usd", "cost_usd"])
    df = imputar_si_invalido(df, "price_usd", es_invalido=df["price_usd"] < 0, valor_imputado=pd.NA)
    df["price_usd"] = df["price_usd"].fillna(0)
    df = imputar_si_invalido(df, "cost_usd", es_invalido=df["cost_usd"] < 0, valor_imputado=pd.NA)
    df["cost_usd"] = df["cost_usd"].fillna(0)

    df = convertir_a_entero(df, ["stock_units"])
    df = imputar_si_invalido(df, "stock_units", es_invalido=df["stock_units"] < 0, valor_imputado=pd.NA)
    df["stock_units"] = df["stock_units"].fillna(0)

    df = mapear_con_funcion(df, "supplier", _normalizar_proveedor)

    df = mapear_con_funcion(df, "active", _normalizar_active)
    df["active"] = df["active"].astype("Int64")

    df, duplicados = eliminar_duplicados(df, clave="product_id")
    if duplicados:
        log.info(f"    Eliminados {duplicados} duplicados de product_id")

    df["updated_at"] = NOW
    cargar_stage(df, "products", engine, pk="product_id")
    return df


# ============================================================
# LIMPIEZA POR TABLA: ORDERS
# ============================================================

def limpiar_orders(engine, customers_limpios: pd.DataFrame, products_limpios: pd.DataFrame) -> pd.DataFrame:
    """
    Orden:
      1. Identificadores a entero; order_id nulo -> fila descartada
      2. Precios y descuento a decimal.
      3. quantity invalido -> recalcular como total_amount_usd /
         unit_price_usd; si el denominador no es valido, queda NULL.
      4. order_date / ship_date -> fecha estandar.
      5. ship_date anterior a order_date -> ship_date a NULL (orden
         logico invertido, confirmado como la interpretacion correcta
         de la regla de negocio).
      6. status / payment_method fuera del conjunto valido -> "NO
         DETERMINADO".
      7. customer_id / product_id que no existan en las tablas limpias
         -> NULL (FK huerfana).
      8. Duplicados por order_id -> eliminar 1.
    """
    log.info("  [orders] Iniciando limpieza...")
    df = pd.read_sql("SELECT * FROM RAW.orders", engine)

    df = convertir_a_entero(df, ["order_id", "customer_id", "product_id"])
    antes = len(df)
    df = df.dropna(subset=["order_id"])
    if antes - len(df):
        log.info(f"    Eliminadas {antes - len(df)} filas sin order_id")

    df = convertir_a_decimal(df, ["unit_price_usd", "total_amount_usd", "discount_pct"])
    df = convertir_a_entero(df, ["quantity"])

    quantity_invalido = df["quantity"].isna() | (df["quantity"] <= 0)
    denominador_valido = df["unit_price_usd"].notna() & (df["unit_price_usd"] != 0)

    recalcular = quantity_invalido & denominador_valido
    df.loc[recalcular, "quantity"] = (
        df.loc[recalcular, "total_amount_usd"] / df.loc[recalcular, "unit_price_usd"]
    ).round().astype("Int64")
    if recalcular.sum():
        log.info(f"    {recalcular.sum()} valores de quantity invalidos recalculados desde total_amount_usd/unit_price_usd")

    no_recuperable = quantity_invalido & ~denominador_valido
    df = nulificar_si_invalido(df, "quantity", no_recuperable)
    if no_recuperable.sum():
        log.info(f"    {no_recuperable.sum()} filas con quantity invalido y sin unit_price_usd valido: quedan en NULL")

    df = convertir_a_fecha(df, ["order_date", "ship_date"])

    ship_antes_de_order = (
        (df["ship_date"] < df["order_date"]) & df["ship_date"].notna() & df["order_date"].notna()
    )
    df = nulificar_si_invalido(df, "ship_date", ship_antes_de_order)
    if ship_antes_de_order.sum():
        log.info(f"    {ship_antes_de_order.sum()} filas con ship_date anterior a order_date: ship_date -> NULL")

    df = normalizar_texto_mayuscula(df, ["status"])
    df = mapear_a_conjunto_valido(df, "status", {"COMPLETED", "PENDING", "CANCELLED", "RETURNED"}, "NO DETERMINADO")

    # payment_method normaliza espacio -> guion bajo ANTES de mapear,
    # porque el origen mezcla "credit_card" y "Credit Card": una simple
    # mayuscula no resuelve esa inconsistencia de formato.
    df = normalizar_texto_mayuscula(df, ["payment_method"])
    df["payment_method"] = df["payment_method"].astype(str).str.replace(" ", "_", regex=False)
    df = mapear_a_conjunto_valido(df, "payment_method", {"PAYPAL", "CASH", "CREDIT_CARD", "DEBIT_CARD"}, "NO DETERMINADO")

    ids_clientes_validos = set(customers_limpios["customer_id"].dropna())
    ids_productos_validos = set(products_limpios["product_id"].dropna())

    df, huerfanos_cliente = nulificar_fk_huerfana(df, "customer_id", ids_clientes_validos)
    if huerfanos_cliente:
        log.info(f"    {huerfanos_cliente} pedidos con customer_id que no existe en customers: customer_id -> NULL")

    df, huerfanos_producto = nulificar_fk_huerfana(df, "product_id", ids_productos_validos)
    if huerfanos_producto:
        log.info(f"    {huerfanos_producto} pedidos con product_id que no existe en products: product_id -> NULL")

    df, duplicados = eliminar_duplicados(df, clave="order_id")
    if duplicados:
        log.info(f"    Eliminados {duplicados} duplicados de order_id")

    df["updated_at"] = NOW
    cargar_stage(df, "orders", engine, pk="order_id")
    return df


# ============================================================
# PUNTO DE ENTRADA
# ============================================================

def run_limpieza():
    engine = get_engine()
    customers_limpios = limpiar_customers(engine)
    run_seguridad(customers_limpios, engine)
    products_limpios = limpiar_products(engine)
    limpiar_orders(engine, customers_limpios, products_limpios)
    log.info("Limpieza STAGE completada.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    run_limpieza()