/*
=============================================================
examen.sql — Criterio 5: Examen SQL (10 pts)
Trabaja sobre las tablas ANALYTICS (FACT + DIM)
=============================================================
*/

USE lakehouse_db;
GO

-- ============================================================
-- P1. Top 3 clientes con más pedidos en el último trimestre
-- ============================================================
-- Lógica: identificar el trimestre más reciente en los datos,
-- filtrar órdenes de ese período, agrupar y ordenar.

WITH ultimo_trimestre AS (
    -- Determina dinámicamente el último trimestre disponible
    SELECT
        YEAR(MAX(ultimo_pedido))                     AS anio,
        DATEPART(QUARTER, MAX(ultimo_pedido))        AS trimestre
    FROM ANALYTICS.FACT_CLIENTE
    WHERE ultimo_pedido IS NOT NULL
),
pedidos_trimestre AS (
    SELECT
        o.customer_id,
        COUNT(o.order_id)                            AS cantidad_pedidos
    FROM STAGE.orders o
    CROSS JOIN ultimo_trimestre ut
    WHERE
        YEAR(o.order_date)              = ut.anio
        AND DATEPART(QUARTER, o.order_date) = ut.trimestre
        AND o.order_date IS NOT NULL
    GROUP BY o.customer_id
)
SELECT TOP 3
    pt.customer_id,
    dc.nombre_completo,
    pt.cantidad_pedidos
FROM pedidos_trimestre pt
JOIN ANALYTICS.DIM_CLIENTE dc ON pt.customer_id = dc.customer_id
ORDER BY pt.cantidad_pedidos DESC;
GO

-- ============================================================
-- P2. Revenue mensual por categoría de producto
-- ============================================================
-- Columnas: año, mes, categoria, revenue_total — ordenado DESC

SELECT
    YEAR(o.order_date)          AS anio,
    MONTH(o.order_date)         AS mes,
    dp.categoria,
    SUM(o.total_amount_usd)     AS revenue_total
FROM STAGE.orders o
JOIN ANALYTICS.DIM_PRODUCTO dp ON o.product_id = dp.product_id
WHERE
    o.order_date        IS NOT NULL
    AND o.total_amount_usd IS NOT NULL
GROUP BY
    YEAR(o.order_date),
    MONTH(o.order_date),
    dp.categoria
ORDER BY revenue_total DESC;
GO

-- ============================================================
-- P3. Pedidos con total_amount_usd > 2 desviaciones estándar
--     (Z-score calculado en SQL)
-- ============================================================
-- Fórmula Z-score: z = (x − µ) / σ
-- Decisión: usar STDEV() y AVG() sobre toda la tabla de órdenes.
-- Se filtran solo pedidos con z_score > 2 (outliers positivos).

WITH estadisticas AS (
    SELECT
        AVG(total_amount_usd)   AS media,
        STDEV(total_amount_usd) AS desviacion
    FROM STAGE.orders
    WHERE total_amount_usd IS NOT NULL
),
orders_zscore AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.total_amount_usd,
        ROUND(
            (o.total_amount_usd - e.media) / NULLIF(e.desviacion, 0),
            4
        )                       AS z_score
    FROM STAGE.orders o
    CROSS JOIN estadisticas e
    WHERE o.total_amount_usd IS NOT NULL
)
SELECT
    order_id,
    customer_id,
    total_amount_usd,
    z_score
FROM orders_zscore
WHERE ABS(z_score) > 2          -- pedidos que superan ±2σ
ORDER BY z_score DESC;
GO
