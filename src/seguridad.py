"""
src/seguridad.py — Criterio 8 (Opcional): Seguridad PII (10 pts)
Adaptado a las columnas reales del proyecto:
  - email   → SHA-256 hash (identificador sensible)
  - tarjeta → enmascaramiento (mostrar solo últimos 4 dígitos)
"""

import hashlib
import pandas as pd
import logging
from sqlalchemy import text
from src.db import get_engine

log = logging.getLogger(__name__)


def sha256_hash(valor: str) -> str:
    """Aplica SHA-256 a un string. Retorna hex digest de 64 caracteres."""
    if pd.isna(valor) or str(valor).strip() == "":
        return None
    return hashlib.sha256(str(valor).strip().lower().encode("utf-8")).hexdigest()


def enmascarar(valor: str, mostrar_ultimos: int = 4) -> str:
    """Reemplaza todos los dígitos excepto los últimos N con asteriscos."""
    if pd.isna(valor) or str(valor).strip() == "":
        return None
    
    # Eliminar espacios o decimales flotantes si Pandas leyó la tarjeta como número
    s = str(valor).split('.')[0].strip() 
    
    visible = s[-mostrar_ultimos:] if len(s) >= mostrar_ultimos else s
    return f"****{visible}"


def run_seguridad():
    engine = get_engine()

    # ── Leer la tabla STAGE.customers ────────────────────────────
    df = pd.read_sql("SELECT * FROM STAGE.customers", engine)

    # ── Aplicar transformaciones PII ─────────────────────────────
    
    # 1. Hash SHA-256 en email
    if "email" in df.columns:
        df["email_hash"] = df["email"].apply(sha256_hash)
        df["email"] = df["email_hash"]          # Reemplaza el email original
        df = df.drop(columns=["email_hash"])
        log.info("    [OK] email -> SHA-256 aplicado")

    # 2. Enmascarar tarjeta (Columna real de tu CSV)
    if "tarjeta" in df.columns:
        df["tarjeta"] = df["tarjeta"].apply(enmascarar)
        log.info("    [OK] tarjeta -> enmascarado (****XXXX)")

    # ── Guardar en tabla STAGE.customers_pii ─────────────────────
    with engine.begin() as conn:
        conn.execute(text(
            "IF OBJECT_ID('STAGE.customers_pii','U') IS NOT NULL "
            "DROP TABLE STAGE.customers_pii"
        ))

    df.to_sql(
        "customers_pii",
        engine,
        schema="STAGE",
        if_exists="replace",
        index=False,
        chunksize=500,
    )
    log.info(f"    [OK] STAGE.customers_pii guardada ({len(df)} registros)")
    log.info("Seguridad PII completada.")


# ── Ejecutar independientemente si se llama directo ──────────────
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_seguridad()