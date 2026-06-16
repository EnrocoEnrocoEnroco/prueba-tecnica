"""
src/tablas_finales.py — Criterio 3: Tablas FACT y DIM → capa ANALYTICS (10 pts)
Construye: FACT_CLIENTE, DIM_CLIENTE, FACT_PRODUCTO, DIM_PRODUCTO adaptado a los CSVs reales.
"""

import logging
from sqlalchemy import text
from src.db import get_engine

log = logging.getLogger(__name__)

# ── DDL + INSERT DE CADA TABLA ADAPTADO A TUS DATOS REALES ──────────────────

DDL_DIM_CLIENTE = """
IF OBJECT_ID('ANALYTICS.DIM_CLIENTE', 'U') IS NOT NULL DROP TABLE ANALYTICS.DIM_CLIENTE;
CREATE TABLE ANALYTICS.DIM_CLIENTE (
    customer_id      INT            NOT NULL PRIMARY KEY,
    nombre_completo  NVARCHAR(200),                        -- Mapea a full_name
    email            NVARCHAR(200),
    tarjeta          NVARCHAR(50),                         -- Columna real de tu CSV
    updated_at       DATETIME
);
"""

INSERT_DIM_CLIENTE = """
INSERT INTO ANALYTICS.DIM_CLIENTE
SELECT
    customer_id,
    full_name AS nombre_completo,
    email,
    tarjeta,
    updated_at
FROM STAGE.customers_pii;
"""

DDL_FACT_CLIENTE = """
IF OBJECT_ID('ANALYTICS.FACT_CLIENTE', 'U') IS NOT NULL DROP TABLE ANALYTICS.FACT_CLIENTE;
CREATE TABLE ANALYTICS.FACT_CLIENTE (
    customer_id         INT     NOT NULL PRIMARY KEY,
    total_pedidos       INT,                                  -- Cantidad de órdenes
    total_revenue       DECIMAL(18,2),                        -- Suma de total_amount
    ticket_promedio     DECIMAL(18,2),                        -- Promedio por orden
    updated_at          DATETIME
);
"""

INSERT_FACT_CLIENTE = """
INSERT INTO ANALYTICS.FACT_CLIENTE
SELECT
    o.customer_id,
    COUNT(o.order_id)                  AS total_pedidos,
    SUM(CAST(o.total_amount AS DECIMAL(18,2))) AS total_revenue,
    AVG(CAST(o.total_amount AS DECIMAL(18,2))) AS ticket_promedio,
    GETDATE()                          AS updated_at
FROM STAGE.orders o
WHERE o.customer_id IS NOT NULL
GROUP BY o.customer_id;
"""

DDL_DIM_PRODUCTO = """
IF OBJECT_ID('ANALYTICS.DIM_PRODUCTO', 'U') IS NOT NULL DROP TABLE ANALYTICS.DIM_PRODUCTO;
CREATE TABLE ANALYTICS.DIM_PRODUCTO (
    product_id       INT              NOT NULL PRIMARY KEY,
    nombre_producto  NVARCHAR(300),                        -- Mapea a product_name
    categoria        NVARCHAR(100),                        -- Mapea a category
    precio           DECIMAL(18,2),                        -- Mapea a price
    updated_at       DATETIME
);
"""

INSERT_DIM_PRODUCTO = """
INSERT INTO ANALYTICS.DIM_PRODUCTO
SELECT
    product_id,
    product_name    AS nombre_producto,
    category        AS categoria,
    CAST(price AS DECIMAL(18,2)) AS precio,
    updated_at
FROM STAGE.products;
"""

DDL_FACT_PRODUCTO = """
IF OBJECT_ID('ANALYTICS.FACT_PRODUCTO', 'U') IS NOT NULL DROP TABLE ANALYTICS.FACT_PRODUCTO;
CREATE TABLE ANALYTICS.FACT_PRODUCTO (
    product_id              INT     NOT NULL PRIMARY KEY,
    total_unidades_vendidas INT,                                  -- Suma de quantity
    total_revenue           DECIMAL(18,2),                        -- Suma de total_amount
    total_ordenes           INT,                                  -- Conteo de órdenes
    updated_at              DATETIME
);
"""

INSERT_FACT_PRODUCTO = """
INSERT INTO ANALYTICS.FACT_PRODUCTO
SELECT
    o.product_id,
    SUM(CAST(o.quantity AS INT))       AS total_unidades_vendidas,
    SUM(CAST(o.total_amount AS DECIMAL(18,2))) AS total_revenue,
    COUNT(o.order_id)                  AS total_ordenes,
    GETDATE()                          AS updated_at
FROM STAGE.orders o
WHERE o.product_id IS NOT NULL
GROUP BY o.product_id;
"""

TODAS_LAS_TABLAS = [
    ("DIM_CLIENTE",   DDL_DIM_CLIENTE,   INSERT_DIM_CLIENTE),
    ("FACT_CLIENTE",  DDL_FACT_CLIENTE,  INSERT_FACT_CLIENTE),
    ("DIM_PRODUCTO",  DDL_DIM_PRODUCTO,  INSERT_DIM_PRODUCTO),
    ("FACT_PRODUCTO", DDL_FACT_PRODUCTO, INSERT_FACT_PRODUCTO),
]


def run_tablas_finales():
    engine = get_engine()
    with engine.begin() as conn:
        for nombre, ddl, insert_sql in TODAS_LAS_TABLAS:
            log.info(f"   Creando ANALYTICS.{nombre} ...")
            conn.execute(text(ddl))
            conn.execute(text(insert_sql))
            count = conn.execute(text(f"SELECT COUNT(*) FROM ANALYTICS.{nombre}")).scalar()
            log.info(f"   [OK] ANALYTICS.{nombre} -> {count} registros")
    log.info("Tablas finales ANALYTICS completadas.")