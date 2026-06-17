import logging
from sqlalchemy import text
from src.db import get_engine

log = logging.getLogger(__name__)


# ============================================================
# DIM_CLIENTE
# ============================================================

DDL_DIM_CLIENTE = """
IF OBJECT_ID('ANALYTICS.DIM_CLIENTE', 'U') IS NOT NULL DROP TABLE ANALYTICS.DIM_CLIENTE;
CREATE TABLE ANALYTICS.DIM_CLIENTE (
    customer_id        INT            NOT NULL PRIMARY KEY,  -- Identificador unico del cliente
    first_name         NVARCHAR(100),                        -- Nombre del cliente
    last_name          NVARCHAR(100),                        -- Apellido del cliente
    email               NVARCHAR(64),                        -- Email hasheado con SHA-256 (irreversible)
    phone               NVARCHAR(20),                        -- Telefono enmascarado (codigo de pais + ultimos 4 digitos)
    city                NVARCHAR(100),                       -- Ciudad de residencia
    country             NVARCHAR(100),                       -- Pais de residencia (valor fijo: COLOMBIA)
    age                 INT,                                 -- Edad del cliente; NULL si la edad de origen era invalida
    registration_date   DATE,                                -- Fecha de registro del cliente en el sistema
    loyalty_tier        NVARCHAR(20)                         -- Nivel de fidelizacion: GOLD, SILVER, BRONZE o NO DETERMINADO
);
"""

INSERT_DIM_CLIENTE = """
INSERT INTO ANALYTICS.DIM_CLIENTE
SELECT
    customer_id,
    first_name,
    last_name,
    email,
    phone,
    city,
    country,
    age,
    registration_date,
    loyalty_tier
FROM STAGE.customers_pii;
"""


# ============================================================
# DIM_PRODUCTO
# ============================================================

DDL_DIM_PRODUCTO = """
IF OBJECT_ID('ANALYTICS.DIM_PRODUCTO', 'U') IS NOT NULL DROP TABLE ANALYTICS.DIM_PRODUCTO;
CREATE TABLE ANALYTICS.DIM_PRODUCTO (
    product_id     INT            NOT NULL PRIMARY KEY,  -- Identificador unico del producto
    product_name   NVARCHAR(300),                        -- Nombre del producto
    category        NVARCHAR(100),                       -- Categoria comercial del producto
    price_usd       DECIMAL(18,2),                       -- Precio de venta unitario en USD
    cost_usd        DECIMAL(18,2),                       -- Costo unitario en USD (permite calcular margen en reporting)
    stock_units     INT,                                 -- Unidades disponibles en inventario
    supplier        NVARCHAR(50),                        -- Proveedor: formato "PROVEEDOR [LETRA]" o NO DETERMINADO
    active          INT                                  -- 1 = activo, 0 = inactivo
);
"""

INSERT_DIM_PRODUCTO = """
INSERT INTO ANALYTICS.DIM_PRODUCTO
SELECT
    product_id,
    product_name,
    category,
    price_usd,
    cost_usd,
    stock_units,
    supplier,
    active
FROM STAGE.products;
"""


# ============================================================
# FACT_VENTAS
# ============================================================

DDL_FACT_VENTAS = """
IF OBJECT_ID('ANALYTICS.FACT_VENTAS', 'U') IS NOT NULL DROP TABLE ANALYTICS.FACT_VENTAS;
CREATE TABLE ANALYTICS.FACT_VENTAS (
    order_id          INT            NOT NULL PRIMARY KEY,                                    -- Identificador unico de la orden (degenerate dimension)
    customer_id       INT            NULL REFERENCES ANALYTICS.DIM_CLIENTE(customer_id),       -- FK; NULL si era huerfana en origen
    product_id        INT            NULL REFERENCES ANALYTICS.DIM_PRODUCTO(product_id),       -- FK; NULL si era huerfana en origen
    quantity          INT,                                                                     -- Cantidad de unidades compradas
    unit_price_usd    DECIMAL(18,2),                                                           -- Precio unitario aplicado en la orden
    discount_pct      DECIMAL(5,2),                                                            -- Porcentaje de descuento aplicado (0-100)
    total_amount_usd  DECIMAL(18,2),                                                           -- Monto total segun origen (no aplica el descuento matematicamente, ver nota en README)
    order_date        DATE,                                                                    -- Fecha en que se realizo la orden
    ship_date         DATE,                                                                    -- Fecha de envio; NULL si era inconsistente con order_date
    status            NVARCHAR(20),                                                            -- COMPLETED, PENDING, CANCELLED, RETURNED o NO DETERMINADO
    payment_method    NVARCHAR(20)                                                             -- PAYPAL, CASH, CREDIT_CARD, DEBIT_CARD o NO DETERMINADO
);
"""

INSERT_FACT_VENTAS = """
INSERT INTO ANALYTICS.FACT_VENTAS
SELECT
    order_id,
    customer_id,
    product_id,
    quantity,
    unit_price_usd,
    discount_pct,
    total_amount_usd,
    order_date,
    ship_date,
    status,
    payment_method
FROM STAGE.orders;
"""


# ============================================================
# ORQUESTACION
# ============================================================

# Orden de creacion: las dimensiones deben existir ANTES de FACT_VENTAS,
# porque la fact declara FOREIGN KEY hacia ambas dimensiones.
TABLAS = [
    ("DIM_CLIENTE", DDL_DIM_CLIENTE, INSERT_DIM_CLIENTE),
    ("DIM_PRODUCTO", DDL_DIM_PRODUCTO, INSERT_DIM_PRODUCTO),
    ("FACT_VENTAS", DDL_FACT_VENTAS, INSERT_FACT_VENTAS),
]

# FACT_VENTAS tiene llaves foraneas hacia DIM_CLIENTE y DIM_PRODUCTO.
# Si ya existe de una corrida anterior, hay que eliminarla ANTES de
# tocar las dimensiones. Si no se hace esto, SQL Server rechaza el
# DROP de las DIM porque todavia estan siendo referenciadas
# (error 3726: "Could not drop object ... FOREIGN KEY constraint").
DROP_FACT_VENTAS_PREVIA = """
IF OBJECT_ID('ANALYTICS.FACT_VENTAS', 'U') IS NOT NULL DROP TABLE ANALYTICS.FACT_VENTAS;
"""


def run_tablas_finales():
    engine = get_engine()
    with engine.begin() as conn:
        log.info("  Liberando llaves foraneas: eliminando ANALYTICS.FACT_VENTAS si ya existia...")
        conn.execute(text(DROP_FACT_VENTAS_PREVIA))

        for nombre, ddl, insert_sql in TABLAS:
            log.info(f"  Creando ANALYTICS.{nombre} ...")
            conn.execute(text(ddl))
            conn.execute(text(insert_sql))
            count = conn.execute(text(f"SELECT COUNT(*) FROM ANALYTICS.{nombre}")).scalar()
            log.info(f"  [OK] ANALYTICS.{nombre} -> {count} registros")
    log.info("Tablas finales ANALYTICS completadas.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    run_tablas_finales()