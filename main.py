"""
main.py — Punto de entrada único del pipeline ETL Lakehouse
Ejecutar: python main.py
Orden: Ingesta (RAW) → Limpieza (STAGE) → Tablas finales (ANALYTICS) → PII
"""

import sys
import logging
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(f"logs/pipeline_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"),
    ],
)
log = logging.getLogger(__name__)


def main():
    log.info("=" * 60)
    log.info("INICIO DE PIPELINE ETL — LAKEHOUSE PRACTICANTE")
    log.info("=" * 60)

    # ── PASO 1: INGESTA → capa RAW ────────────────────────────────
    log.info("[1/4] Ingesta de datos CSV -> RAW")
    from src.ingesta import run_ingesta
    run_ingesta()

    # ── PASO 2: LIMPIEZA → capa STAGE ────────────────────────────
    log.info("[2/4] Limpieza y transformación -> STAGE")
    from src.limpieza import run_limpieza
    run_limpieza()

    # ── PASO 3: SEGUIDAD PII → Capa STAGE Protegida ──────────────
    # Al moverlo aquí, la tabla STAGE.customers_pii se creará primero
    log.info("[3/4] Seguridad PII -> hash SHA-256 y enmascaramiento")
    from src.seguridad import run_seguridad
    run_seguridad()

    # ── PASO 4: TABLAS FINALES → capa ANALYTICS ──────────────────
    # Ahora este paso podrá leer los datos ya enmascarados
    log.info("[4/4] Construcción de tablas FACT y DIM -> ANALYTICS")
    from src.tablas_finales import run_tablas_finales
    run_tablas_finales()

    log.info("=" * 60)
    log.info("PIPELINE COMPLETADO EXITOSAMENTE")
    log.info("=" * 60)


if __name__ == "__main__":
    import os
    os.makedirs("logs", exist_ok=True)
    main()
