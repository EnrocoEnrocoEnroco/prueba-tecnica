# Pipeline ETL Lakehouse — Prueba Técnica Practicante Data Engineer

Flujo completo **Ingesta → Limpieza (con Seguridad PII embebida) → Tablas Analíticas** sobre SQL Server, ejecutable con un solo comando.

---

## Arquitectura de Capas

```
CSV (raw files)
    │
    ▼
[RAW]   ── carga directa sin transformar (idempotente)
    │
    ▼
[STAGE] ── limpieza, tipado, dedup, validación de negocio + protección PII
    │
    ▼
[ANALYTICS] ── FACT_VENTAS · DIM_CLIENTE · DIM_PRODUCTO (esquema estrella)
```

### Nota de diseño: una sola FACT_VENTAS, no FACT_CLIENTE + FACT_PRODUCTO

El documento de la prueba describe "FACT_CLIENTE" y "FACT_PRODUCTO" como tablones separados, pero ambos se derivarían del mismo proceso de negocio (la venta) con el mismo grano (una fila por orden). Mantenerlos separados duplicaría la misma información agrupada de dos formas distintas, lo cual no corresponde a un modelo dimensional correcto (Kimball). Por eso se construyó una única **FACT_VENTAS** (grano: una fila por orden), con **DIM_CLIENTE** y **DIM_PRODUCTO** como dimensiones del esquema estrella. Las métricas agregadas por cliente o por producto (total de pedidos, revenue, ticket promedio, etc.) se calculan en tiempo de consulta —en SQL (ver `sql/examen.sql`) o en DAX dentro de Power BI— a partir de esta fact granular, en vez de precalcularse como columnas fijas.

---

## Estructura del Repositorio

```
lakehouse_etl/
├── main.py                  # Punto de entrada único del pipeline
├── requirements.txt         # Dependencias Python
├── .gitignore
├── README.md
├── src/
│   ├── db.py                # Conexión a SQL Server (SQLAlchemy)
│   ├── ingesta.py            # Criterio 1 — RAW
│   ├── limpieza.py            # Criterio 2 — STAGE (incluye Seguridad PII, ver criterio 8)
│   ├── seguridad.py             # Criterio 8 — protección PII (hash + enmascarado)
│   └── tablas_finales.py          # Criterio 3 — ANALYTICS (FACT_VENTAS + DIM_CLIENTE + DIM_PRODUCTO)
├── sql/
│   └── examen.sql           # Criterio 5 — Preguntas SQL de negocio + Z-score
├── data/
│   └── raw/                 # Coloca aquí los CSV (no versionados, ver .gitignore)
│       ├── customers.csv
│       ├── products.csv
│       └── orders.csv
└── logs/                     # Logs de ejecución del pipeline (no versionados)
```

---

## Requisitos Previos

| Herramienta | Versión mínima |
|---|---|
| Python | 3.10+ |
| SQL Server | 2019 / 2022 / 2025 |
| ODBC Driver | 17 o 18 for SQL Server |

---

## Instalación y Ejecución

### 1. Clonar el repositorio
```bash
git clone https://github.com/EnrocoEnrocoEnroco/prueba-tecnica.git
cd lakehouse_etl
```

### 2. Instalar dependencias
```bash
pip install -r requirements.txt
```

### 3. Crear la base de datos en SQL Server

Este paso es obligatorio y debe hacerse **antes** de ejecutar el pipeline: `src/db.py` crea los *schemas* (RAW, STAGE, ANALYTICS) dentro de la base, pero no crea la base de datos en sí.

Conéctate a tu instancia de SQL Server (con SQL Server Management Studio, Azure Data Studio, o `sqlcmd`) y ejecuta:

```sql
CREATE DATABASE lakehouse_db;
```

### 4. Configurar la conexión (si es necesario)

Por defecto, `src/db.py` está configurado para conectarse con autenticación de Windows a una instancia local:

```python
SERVER   = "localhost"      # o "localhost\\SQLEXPRESS"
DATABASE = "lakehouse_db"
DRIVER   = "ODBC Driver 18 for SQL Server"
```

Si tu instancia de SQL Server corre en otro servidor, con otro nombre de instancia, o necesitas autenticación con usuario/contraseña en vez de Windows, edita estos valores directamente en `src/db.py`.

### 5. Colocar los CSV

Copia `customers.csv`, `products.csv` y `orders.csv` en `data/raw/`. Estos archivos no se suben al repositorio (ver `.gitignore`); cada quien que clone el proyecto debe colocar sus propios CSV de origen ahí.

### 6. Ejecutar el pipeline completo

```bash
python main.py
```

El pipeline ejecuta, en este orden:

1. **Ingesta** (`src/ingesta.py`): carga los 3 CSV a la capa `RAW`, sin transformar, e imprime un resumen de nulos por columna.
2. **Limpieza + Seguridad** (`src/limpieza.py`, que internamente llama a `src/seguridad.py`): limpia `customers` → `products` → `orders`, en ese orden obligatorio (`orders` depende de que las otras dos ya estén limpias, por integridad referencial y por el recálculo de `quantity`). Justo después de limpiar `customers`, se genera en la misma pasada `STAGE.customers_pii` (la versión protegida), para que nunca exista un momento donde solo la versión sin proteger esté disponible en `STAGE`.
3. **Tablas finales** (`src/tablas_finales.py`): construye `ANALYTICS.DIM_CLIENTE`, `ANALYTICS.DIM_PRODUCTO` y `ANALYTICS.FACT_VENTAS`.

El pipeline crea automáticamente los schemas `RAW`, `STAGE` y `ANALYTICS` si no existen, y es **re-procesable**: se puede volver a ejecutar sin duplicar datos (RAW usa `replace`; STAGE usa `DELETE` por clave primaria + `INSERT`; ANALYTICS recrea las tablas en cada corrida).

Cada ejecución genera un log con timestamp en `logs/`.

---

## Criterios Evaluados

| # | Criterio | Archivo | Puntos |
|---|---|---|---|
| 1 | Ingesta → RAW | `src/ingesta.py` | 10 |
| 2 | Limpieza → STAGE | `src/limpieza.py` | 10 |
| 3 | Tablas finales (FACT_VENTAS + DIM) | `src/tablas_finales.py` | 10 |
| 4 | Reporte (3 visualizaciones, Power BI) | — | 10 |
| 5 | Examen SQL (P1·P2·P3) | `sql/examen.sql` | 10 |
| 6 | Versionamiento Git | Historial de commits | 5 |
| 7 | Automatización pipeline | `main.py` | 5 |
| 8 | Seguridad PII | `src/seguridad.py` | 10 |

---

## Seguridad PII (Criterio 8)

### Columnas identificadas como datos personales

| Columna | Tabla de origen | Clasificación | ¿Por qué es PII? |
|---|---|---|---|
| `email` | `customers` | Identificador único sensible | Permite contactar directamente a la persona y correlacionarla con otras fuentes de datos |
| `phone` | `customers` | Dato de contacto personal | Permite contactar directamente a la persona |
| `first_name`, `last_name` | `customers` | Nombre personal | Identifican directamente a la persona; se dejan **sin transformar** en `STAGE`/`ANALYTICS` porque sin ellos el reporte de negocio pierde legibilidad (no se puede mostrar "qué cliente compró qué" en ningún dashboard) |
| `city` | `customers` | Quasi-identificador | Fuera del alcance de protección definido para esta prueba (se deja sin transformar) |
| `credit_card_last4` | `orders` | Dato financiero | Fuera del alcance de protección definido para esta prueba (no se aplicó ninguna técnica) |

### Técnica aplicada a cada columna protegida

| Columna | Técnica | Justificación |
|---|---|---|
| `email` | **Hash SHA-256** (irreversible) | Es un identificador único: lo que importa es poder distinguir "es este cliente" de "es otro", no que el valor sea legible. El hash es determinista, así que dos filas con el mismo email original siguen siendo identificables como la misma persona sin exponer el dato real. |
| `phone` | **Enmascaramiento**, conservando el código de país y los últimos 4 dígitos (formato `+57 ******0607`) | A diferencia del email, el teléfono sí mantiene utilidad operativa parcial (ej. confirmar con el cliente "termina en 0607") sin exponer el número completo. |

### Dónde se aplica

La protección ocurre dentro de `src/limpieza.py`, justo después de `limpiar_customers()` y antes de continuar con `products`/`orders` (ver `run_limpieza()`). Esto garantiza que `STAGE.customers_pii` se construye sobre el mismo DataFrame que ya se limpió, en la misma pasada, sin un paso intermedio donde solo exista la versión sin proteger.

**Se mantienen intencionalmente dos tablas en STAGE:**

- `STAGE.customers`: versión limpia, **sin** proteger. Existe con fines pedagógicos/de auditoría, para que se pueda observar la transformación de seguridad lado a lado (antes/después). Dado que esta prueba comparte los datos con personas fuera de la organización en un contexto de evaluación técnica, no de operación real, mantener esta tabla no representa un riesgo significativo.
- `STAGE.customers_pii`: versión protegida (email hasheado, phone enmascarado).

**Regla crítica para la capa final:** `ANALYTICS.DIM_CLIENTE` lee **exclusivamente** de `STAGE.customers_pii`, nunca de `STAGE.customers` (ver el comentario explícito al inicio de `src/tablas_finales.py`). La capa `ANALYTICS` es la que se conecta a Power BI y se entrega al evaluador, por lo que no debe exponer `email` ni `phone` sin proteger bajo ninguna circunstancia.

---

## Decisiones de Limpieza (Criterio 2)

`src/limpieza.py` está organizado en dos capas: métodos genéricos reutilizables (conversión de tipo, normalización de texto, imputación, nulificación por condición, mapeo a conjunto cerrado de valores, deduplicación con criterio de orden, integridad referencial) y funciones de orquestación por tabla, que solo encadenan llamadas a esos métodos genéricos.

| Tabla | Regla | Decisión |
|---|---|---|
| customers | País | Valor fijo `COLOMBIA` (único país real en el dataset; el resto eran variantes de formato/capitalización) |
| customers | Edad fuera de `[0, 120]` | → `NULL` (no se elimina el cliente, solo se nullifica el campo) |
| customers | `loyalty_tier` inválido | → `"NO DETERMINADO"` |
| customers | Duplicados por `customer_id` | Se conserva el de `registration_date` más antigua |
| products | `price_usd` / `cost_usd` / `stock_units` inválidos | → `0` |
| products | `supplier` | Normalizado al formato `"PROVEEDOR [LETRA]"`; inválido → `"NO DETERMINADO"` |
| products | `active` | Colapsado a exactamente 2 valores (`0`/`1`) desde 6 variantes de origen |
| products | Duplicados por `product_id` | Eliminar 1, sin criterio de desempate especial |
| orders | `order_id` nulo | Fila eliminada (cubre también las filas 100% vacías) |
| orders | `quantity` inválido (`<= 0` o nulo) | Recalculado como `total_amount_usd / unit_price_usd`; si el denominador no es válido, queda `NULL` |
| orders | `ship_date` anterior a `order_date` | `ship_date` → `NULL` |
| orders | `status` / `payment_method` inválido (tras estandarizar) | → `"NO DETERMINADO"` |
| orders | `customer_id` / `product_id` que no existen en las tablas limpias | → `NULL` (FK huérfana; no se elimina el pedido completo) |
| orders | Duplicados por `order_id` | Eliminar 1 |
| orders | `discount_pct` nulo | Se mantiene como `NULL` (no se estandariza a `0`): un nulo significa "dato desconocido", distinto de un `0%` de descuento confirmado. Convertir todo a `0` sesgaría hacia abajo cualquier promedio calculado sobre esta columna |
| Todas | Texto | `MAYÚSCULA` + `strip` |
| Todas | Re-procesamiento | `DELETE` por PK → `INSERT` (no duplica en cada ejecución) |
| Todas | Timestamp | Columna `updated_at`, agregada en `STAGE` (requerimiento explícito del documento) |

---

## Examen SQL (Criterio 5)

Ejecutar `sql/examen.sql` en SQL Server Management Studio o Azure Data Studio, sobre las tablas `ANALYTICS`:

- **P1** — Top 3 clientes con más pedidos en el último trimestre disponible
- **P2** — Revenue mensual por categoría de producto (DESC)
- **P3** — Pedidos outlier: `total_amount_usd > 2σ`, con Z-score calculado en SQL

---

## Reporte (Criterio 4)

Dashboard construido en Power BI, conectado directamente a las tablas `ANALYTICS`. Incluye 3 visualizaciones:

1. **Top 5 productos por ingresos** (barras horizontales agrupadas): compara ingresos de pedidos `COMPLETED` contra `COMPLETED + RETURNED` para los mismos 5 productos (seleccionados por ingreso bruto vía filtro Top N), evidenciando qué productos tienen mayor pérdida de ingreso por devoluciones.
2. **Evolución de ventas confirmadas mes a mes** (gráfico de líneas): ingresos de pedidos `COMPLETED` por mes.
3. **Distribución de pedidos por estado** (pie chart, excluye devueltos): proporción de pedidos `COMPLETED`/`PENDING`/`CANCELLED`.

Las medidas de ingresos (`Ingresos Completados`, `Ingresos Completados + Devueltos`, `Total Pedidos`, etc.) se calculan con DAX directamente sobre `FACT_VENTAS`, no se precalculan en el pipeline de Python.

---

*Desarrollado por Enrique — Prueba Técnica Practicante Data Engineer*
