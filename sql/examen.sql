/*
=============================================================
examen.sql — Criterio 5: Examen SQL (10 pts)
Trabaja sobre las tablas ANALYTICS (FACT_VENTAS + DIM_CLIENTE + DIM_PRODUCTO)
=============================================================
*/

USE lakehouse_db;
GO

-- ============================================================
-- P1. Top 3 clientes con mas pedidos en el ultimo trimestre disponible
-- ============================================================

WITH ultimo_trimestre AS (
    SELECT
        YEAR(MAX(order_date))               AS anio,
        DATEPART(QUARTER, MAX(order_date))  AS trimestre
    FROM ANALYTICS.FACT_VENTAS
    WHERE order_date IS NOT NULL
),
pedidos_trimestre AS (
    SELECT
        f.customer_id,
        COUNT(f.order_id) AS cantidad_pedidos
    FROM ANALYTICS.FACT_VENTAS f
    CROSS JOIN ultimo_trimestre ut
    WHERE
        f.customer_id IS NOT NULL
        AND f.order_date IS NOT NULL
        AND YEAR(f.order_date) = ut.anio
        AND DATEPART(QUARTER, f.order_date) = ut.trimestre
    GROUP BY f.customer_id
)
SELECT TOP 3
    pt.customer_id,
    CONCAT(dc.first_name, ' ', dc.last_name) AS nombre_completo,
    pt.cantidad_pedidos
FROM pedidos_trimestre pt
JOIN ANALYTICS.DIM_CLIENTE dc ON pt.customer_id = dc.customer_id
ORDER BY pt.cantidad_pedidos DESC;
GO

-- ============================================================
-- P2. Revenue mensual por categoria de producto
-- ============================================================

SELECT
    YEAR(f.order_date)        AS anio,
    MONTH(f.order_date)       AS mes,
    dp.category                AS categoria,
    SUM(f.total_amount_usd)   AS revenue_total
FROM ANALYTICS.FACT_VENTAS f
JOIN ANALYTICS.DIM_PRODUCTO dp ON f.product_id = dp.product_id
WHERE
    f.order_date IS NOT NULL
    AND f.total_amount_usd IS NOT NULL
GROUP BY
    YEAR(f.order_date),
    MONTH(f.order_date),
    dp.category
ORDER BY revenue_total DESC;
GO

-- ============================================================
-- P3. Pedidos con total_amount_usd > 2 desviaciones estandar (Z-score)
-- ============================================================

WITH estadisticas AS (
    SELECT
        AVG(total_amount_usd)    AS media,
        STDEV(total_amount_usd)  AS desviacion
    FROM ANALYTICS.FACT_VENTAS
    WHERE total_amount_usd IS NOT NULL
),
orders_zscore AS (
    SELECT
        f.order_id,
        f.customer_id,
        f.total_amount_usd,
        ROUND(
            (f.total_amount_usd - e.media) / NULLIF(e.desviacion, 0),
            4
        ) AS z_score
    FROM ANALYTICS.FACT_VENTAS f
    CROSS JOIN estadisticas e
    WHERE f.total_amount_usd IS NOT NULL
)
SELECT
    order_id,
    customer_id,
    total_amount_usd,
    z_score
FROM orders_zscore
WHERE ABS(z_score) > 2
ORDER BY z_score DESC;
GO