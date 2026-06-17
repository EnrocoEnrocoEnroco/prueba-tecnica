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

    log.info("[1/3] Ingesta de datos CSV -> RAW")
    from src.ingesta import run_ingesta
    run_ingesta()

    log.info("[2/3] Limpieza -> STAGE (incluye Seguridad PII embebida)")
    from src.limpieza import run_limpieza
    run_limpieza()

    log.info("[3/3] Construccion de tablas FACT y DIM -> ANALYTICS")
    from src.tablas_finales import run_tablas_finales
    run_tablas_finales()

    log.info("=" * 60)
    log.info("PIPELINE COMPLETADO EXITOSAMENTE")
    log.info("=" * 60)


if __name__ == "__main__":
    import os
    os.makedirs("logs", exist_ok=True)
    main()