"""
src/ingesta.py — Criterio 1: Ingesta de datos CSV → capa RAW (10 pts)
Decisión: carga directa con pandas.to_sql(if_exists='replace') para idempotencia.
Los CSVs se leen tal cual —sin transformar— para preservar la capa RAW auténtica.
"""

import pandas as pd
import logging
from src.db import get_engine, ensure_schemas

log = logging.getLogger(__name__)

# Mapa: nombre de tabla → ruta al CSV
CSV_MAP = {
    "customers": "data/raw/customers.csv",
    "products":  "data/raw/products.csv",
    "orders":    "data/raw/orders.csv",
}


def run_ingesta():
    engine = get_engine()
    ensure_schemas(engine)  # Crea schemas RAW, STAGE, ANALYTICS si no existen

    for tabla, ruta in CSV_MAP.items():
        log.info(f"  Leyendo {ruta} ...")
        df = pd.read_csv(ruta, dtype=str)  # dtype=str → preserva datos raw sin conversiones
        filas, cols = df.shape
        log.info(f"  {tabla}: {filas} filas × {cols} columnas")

        # if_exists='replace' → idempotente: re-ejecutar no duplica datos
        df.to_sql(
            name=tabla,
            con=engine,
            schema="RAW",
            if_exists="replace",
            index=False,
            chunksize=500,
        )
        log.info(f"  [OK] RAW.{tabla} cargada ({filas} registros)")

    log.info("Ingesta RAW completada.")
