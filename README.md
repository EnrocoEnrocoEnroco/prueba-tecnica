# Pipeline ETL Lakehouse — Prueba Técnica Practicante Data Engineer

Flujo completo **Ingesta → Limpieza → Tablas Analíticas → Seguridad PII** sobre SQL Server local, ejecutable con un solo comando.

---

## Arquitectura de Capas

```
CSV (raw files)
    │
    ▼
[RAW]  ── carga directa sin transformar (idempotente)
    │
    ▼
[STAGE] ── limpieza, tipado, dedup, validación de negocio
    │
    ▼
[ANALYTICS] ── FACT_CLIENTE · DIM_CLIENTE · FACT_PRODUCTO · DIM_PRODUCTO
```

---

## Estructura del Repositorio

```
lakehouse_etl/
├── main.py                  # Punto de entrada único del pipeline
├── requirements.txt         # Dependencias Python
├── .gitignore
├── src/
│   ├── db.py                # Conexión SQL Server (SQLAlchemy)
│   ├── ingesta.py           # Criterio 1 — RAW layer
│   ├── limpieza.py          # Criterio 2 — STAGE layer (paso más importante)
│   ├── tablas_finales.py    # Criterio 3 — ANALYTICS layer (FACT + DIM)
│   └── seguridad.py         # Criterio 8 — PII: hash SHA-256 + masking
├── sql/
│   └── examen.sql           # Criterio 5 — Preguntas SQL de negocio + Z-score
├── data/
│   └── raw/                 # Coloca aquí los CSVs (no versionados por .gitignore)
│       ├── customers.csv
│       ├── products.csv
│       └── orders.csv
└── reports/                 # Visualizaciones del Criterio 4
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
git clone <URL_DEL_REPO>
cd lakehouse_etl
```

### 2. Instalar dependencias
```bash
pip install -r requirements.txt
```

### 3. Crear la base de datos en SQL Server
```sql
CREATE DATABASE lakehouse_db;
```

### 4. Configurar la conexión (si es necesario)
Editar `src/db.py` → ajustar `SERVER` y `DATABASE`:
```python
SERVER   = "localhost"      # o "localhost\\SQLEXPRESS"
DATABASE = "lakehouse_db"
```

### 5. Colocar los CSVs
Copiar `customers.csv`, `products.csv` y `orders.csv` en `data/raw/`.

### 6. Ejecutar el pipeline completo
```bash
python main.py
```

El pipeline crea automáticamente los schemas `RAW`, `STAGE` y `ANALYTICS`.

---

## Criterios Evaluados

| # | Criterio | Archivo | Puntos |
|---|---|---|---|
| 1 | Ingesta → RAW | `src/ingesta.py` | 10 |
| 2 | Limpieza → STAGE | `src/limpieza.py` | 10 |
| 3 | Tablas finales FACT+DIM | `src/tablas_finales.py` | 10 |
| 4 | Reporte (3 visualizaciones) | `reports/` | 10 |
| 5 | Examen SQL (P1·P2·P3) | `sql/examen.sql` | 10 |
| 6 | Versionamiento Git | Historial de commits | 5 |
| 7 | Automatización pipeline | `main.py` | 5 |
| 8 | Seguridad PII | `src/seguridad.py` | 10 |

---

## Seguridad PII (Criterio 8)

### Columnas PII identificadas

| Columna | Clasificación | Técnica aplicada |
|---|---|---|
| `email` | Identificador único sensible | **SHA-256 hash** (irreversible) |
| `phone` | Dato de contacto personal | **Enmascaramiento** (`****XXXX`) |
| `card_number` | Dato financiero sensible | **Enmascaramiento** (`****XXXX`) |
| `first_name`, `last_name` | Nombre personal | Sin transformar (contexto analítico) |

### Dónde se aplica
La tabla `STAGE.customers_pii` contiene los datos con las transformaciones PII aplicadas.
El script se ejecuta automáticamente como último paso del pipeline (`src/seguridad.py`).

---

## Decisiones de Limpieza (Criterio 2)

| Problema | Decisión |
|---|---|
| Edades fuera de `[0, 120]` | `→ NULL` (no eliminar el cliente) |
| Precios / costos negativos | `→ NULL` (valor inválido de negocio) |
| Cantidad `≤ 0` en órdenes | `→ NULL` (pedido sin volumen es inválido) |
| Descuento `> 100%` | `→ NULL` (implicaría pago al cliente) |
| Duplicados por clave primaria | Mantener primer registro (`keep='first'`) |
| Filas 100% nulas | Eliminar (`dropna(how='all')`) |
| Textos | Trim + MAYÚSCULAS en todos los campos texto |
| Fechas | `pd.to_datetime(errors='coerce')` — inválidas → NaT |
| Re-procesamiento | `DELETE por PK → INSERT` (no duplica en cada ejecución) |

---

## Examen SQL (Criterio 5)

Ejecutar `sql/examen.sql` en SQL Server Management Studio o Azure Data Studio:

- **P1** — Top 3 clientes con más pedidos en el último trimestre disponible
- **P2** — Revenue mensual por categoría de producto (DESC)
- **P3** — Pedidos outlier: `total_amount_usd > 2σ` con Z-score calculado en SQL

---

*Desarrollado por Enrique — Prueba Técnica Practicante Data Engineer*
