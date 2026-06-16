"""
src/tablas_finales.py — Criterio 3: Tablas FACT y DIM → capa ANALYTICS (10 pts)
Construye: FACT_CLIENTE, DIM_CLIENTE, FACT_PRODUCTO, DIM_PRODUCTO
"""

import logging
from sqlalchemy import text
from src.db import get_engine

log = logging.getLogger(__name__)

# ── DDL + INSERT de cada tabla ────────────────────────────────────

DDL_DIM_CLIENTE = """
IF OBJECT_ID('ANALYTICS.DIM_CLIENTE', 'U') IS NOT NULL DROP TABLE ANALYTICS.DIM_CLIENTE;
CREATE TABLE ANALYTICS.DIM_CLIENTE (
    customer_id       INT            NOT NULL PRIMARY KEY,  -- Clave de negocio
    nombre_completo   NVARCHAR(200),                        -- first_name + last_name
    email             NVARCHAR(200),                        -- Correo del cliente
    ciudad            NVARCHAR(100),                        -- Ciudad de residencia
    pais              NVARCHAR(100),                        -- País de residencia
    genero            NVARCHAR(20),                         -- Género declarado
    edad              INT,                                  -- Edad en años
    fecha_registro    DATE,                                 -- Fecha de alta en sistema
    updated_at        DATETIME                              -- Última actualización ETL
);
"""

INSERT_DIM_CLIENTE = """
INSERT INTO ANALYTICS.DIM_CLIENTE
SELECT
    customer_id,
    TRIM(first_name + ' ' + last_name)  AS nombre_completo,
    email,
    city                                AS ciudad,
    country                             AS pais,
    gender                              AS genero,
    CAST(age AS INT)                    AS edad,
    CAST(registration_date AS DATE)     AS fecha_registro,
    updated_at
FROM STAGE.customers;
"""

DDL_FACT_CLIENTE = """
IF OBJECT_ID('ANALYTICS.FACT_CLIENTE', 'U') IS NOT NULL DROP TABLE ANALYTICS.FACT_CLIENTE;
CREATE TABLE ANALYTICS.FACT_CLIENTE (
    customer_id           INT     NOT NULL PRIMARY KEY,  -- FK → DIM_CLIENTE
    total_pedidos         INT,                           -- Número total de órdenes
    total_revenue_usd     DECIMAL(18,2),                 -- Suma de total_amount_usd
    ticket_promedio_usd   DECIMAL(18,2),                 -- Revenue / pedidos
    pedidos_completados   INT,                           -- STATUS = 'COMPLETED'
    pedidos_cancelados    INT,                           -- STATUS = 'CANCELLED'
    primer_pedido         DATE,                          -- Fecha mínima de orden
    ultimo_pedido         DATE,                          -- Fecha máxima de orden
    updated_at            DATETIME                       -- Última actualización ETL
);
"""

INSERT_FACT_CLIENTE = """
INSERT INTO ANALYTICS.FACT_CLIENTE
SELECT
    o.customer_id,
    COUNT(o.order_id)                                                AS total_pedidos,
    SUM(o.total_amount_usd)                                          AS total_revenue_usd,
    AVG(o.total_amount_usd)                                          AS ticket_promedio_usd,
    SUM(CASE WHEN o.status = 'COMPLETED'  THEN 1 ELSE 0 END)        AS pedidos_completados,
    SUM(CASE WHEN o.status = 'CANCELLED'  THEN 1 ELSE 0 END)        AS pedidos_cancelados,
    MIN(CAST(o.order_date AS DATE))                                  AS primer_pedido,
    MAX(CAST(o.order_date AS DATE))                                  AS ultimo_pedido,
    GETDATE()                                                         AS updated_at
FROM STAGE.orders o
WHERE o.customer_id IS NOT NULL
GROUP BY o.customer_id;
"""

DDL_DIM_PRODUCTO = """
IF OBJECT_ID('ANALYTICS.DIM_PRODUCTO', 'U') IS NOT NULL DROP TABLE ANALYTICS.DIM_PRODUCTO;
CREATE TABLE ANALYTICS.DIM_PRODUCTO (
    product_id      INT              NOT NULL PRIMARY KEY,  -- Clave de negocio
    nombre_producto NVARCHAR(300),                          -- Nombre del producto
    categoria       NVARCHAR(100),                          -- Categoría comercial
    marca           NVARCHAR(100),                          -- Marca del producto
    proveedor       NVARCHAR(200),                          -- Nombre del proveedor
    precio_usd      DECIMAL(18,2),                          -- Precio de venta
    costo_usd       DECIMAL(18,2),                          -- Costo unitario
    stock           INT,                                    -- Stock disponible
    updated_at      DATETIME                                -- Última actualización ETL
);
"""

INSERT_DIM_PRODUCTO = """
INSERT INTO ANALYTICS.DIM_PRODUCTO
SELECT
    product_id,
    product_name    AS nombre_producto,
    category        AS categoria,
    brand           AS marca,
    supplier        AS proveedor,
    price           AS precio_usd,
    cost            AS costo_usd,
    stock_quantity  AS stock,
    updated_at
FROM STAGE.products;
"""

DDL_FACT_PRODUCTO = """
IF OBJECT_ID('ANALYTICS.FACT_PRODUCTO', 'U') IS NOT NULL DROP TABLE ANALYTICS.FACT_PRODUCTO;
CREATE TABLE ANALYTICS.FACT_PRODUCTO (
    product_id              INT     NOT NULL PRIMARY KEY,  -- FK → DIM_PRODUCTO
    total_unidades_vendidas INT,                           -- SUM(quantity)
    total_revenue_usd       DECIMAL(18,2),                 -- SUM(total_amount_usd)
    total_ordenes           INT,                           -- COUNT(order_id)
    descuento_promedio_pct  DECIMAL(10,2),                 -- AVG(discount_pct)
    margen_bruto_usd        DECIMAL(18,2),                 -- revenue − (cost × unidades)
    updated_at              DATETIME                       -- Última actualización ETL
);
"""

INSERT_FACT_PRODUCTO = """
INSERT INTO ANALYTICS.FACT_PRODUCTO
SELECT
    o.product_id,
    SUM(o.quantity)                                                   AS total_unidades_vendidas,
    SUM(o.total_amount_usd)                                           AS total_revenue_usd,
    COUNT(o.order_id)                                                 AS total_ordenes,
    AVG(o.discount_pct)                                               AS descuento_promedio_pct,
    SUM(o.total_amount_usd) - SUM(o.quantity * ISNULL(p.cost, 0))   AS margen_bruto_usd,
    GETDATE()                                                          AS updated_at
FROM STAGE.orders  o
LEFT JOIN STAGE.products p ON o.product_id = p.product_id
WHERE o.product_id IS NOT NULL
GROUP BY o.product_id;
"""

TODAS_LAS_TABLAS = [
    ("DIM_CLIENTE",   DDL_DIM_CLIENTE,  INSERT_DIM_CLIENTE),
    ("FACT_CLIENTE",  DDL_FACT_CLIENTE, INSERT_FACT_CLIENTE),
    ("DIM_PRODUCTO",  DDL_DIM_PRODUCTO, INSERT_DIM_PRODUCTO),
    ("FACT_PRODUCTO", DDL_FACT_PRODUCTO, INSERT_FACT_PRODUCTO),
]


def run_tablas_finales():
    engine = get_engine()
    with engine.begin() as conn:
        for nombre, ddl, insert_sql in TODAS_LAS_TABLAS:
            log.info(f"  Creando ANALYTICS.{nombre} ...")
            conn.execute(text(ddl))
            conn.execute(text(insert_sql))
            count = conn.execute(text(f"SELECT COUNT(*) FROM ANALYTICS.{nombre}")).scalar()
            log.info(f"  ✓ ANALYTICS.{nombre} → {count} registros")
    log.info("Tablas finales ANALYTICS completadas.")
