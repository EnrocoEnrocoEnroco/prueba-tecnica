

import hashlib
import re
import pandas as pd
import logging
from sqlalchemy import text
from src.db import get_engine

log = logging.getLogger(__name__)


# ============================================================
# GENERICOS — transformaciones PII
# ============================================================

def hashear_sha256(df: pd.DataFrame, columna: str) -> pd.DataFrame:
    def _hash(valor):
        if pd.isna(valor) or str(valor).strip() == "":
            return None
        return hashlib.sha256(str(valor).strip().lower().encode("utf-8")).hexdigest()

    df[columna] = df[columna].apply(_hash)
    return df


def enmascarar_digitos(df: pd.DataFrame, columna: str, mostrar_ultimos: int = 4, conservar_prefijo: bool = False) -> pd.DataFrame:
    def _enmascarar(valor):
        if pd.isna(valor) or str(valor).strip() == "":
            return None
        texto = str(valor).strip()

        if conservar_prefijo:
            match = re.match(r"^(\+\d+)\s+(\d+)$", texto)
            if match:
                prefijo, numero = match.groups()
                visible = numero[-mostrar_ultimos:] if len(numero) >= mostrar_ultimos else numero
                ocultos = "*" * (len(numero) - len(visible))
                return f"{prefijo} {ocultos}{visible}"
            # Si no calza con el patron esperado, cae al formato generico

        visible = texto[-mostrar_ultimos:] if len(texto) >= mostrar_ultimos else texto
        return f"****{visible}"

    df[columna] = df[columna].apply(_enmascarar)
    return df


# ============================================================
# CUSTOMERS_PII — orquestacion
# ============================================================

def proteger_customers(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df = hashear_sha256(df, "email")
    df = enmascarar_digitos(df, "phone", mostrar_ultimos=4, conservar_prefijo=True)
    return df


def cargar_customers_pii(df: pd.DataFrame, engine) -> None:
    with engine.begin() as conn:
        conn.execute(text(
            "IF OBJECT_ID('STAGE.customers_pii','U') IS NOT NULL "
            "DROP TABLE STAGE.customers_pii"
        ))
    df.to_sql("customers_pii", engine, schema="STAGE", if_exists="replace", index=False, chunksize=500)
    log.info(f"    [OK] STAGE.customers_pii guardada ({len(df)} registros)")


def run_seguridad(customers_limpios: pd.DataFrame = None, engine=None) -> pd.DataFrame:
    if engine is None:
        engine = get_engine()
    if customers_limpios is None:
        customers_limpios = pd.read_sql("SELECT * FROM STAGE.customers", engine)

    df_protegido = proteger_customers(customers_limpios)
    log.info("    [OK] email -> SHA-256 aplicado")
    log.info("    [OK] phone -> enmascarado (+57 ******XXXX)")

    cargar_customers_pii(df_protegido, engine)
    log.info("Seguridad PII completada.")
    return df_protegido


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    run_seguridad()