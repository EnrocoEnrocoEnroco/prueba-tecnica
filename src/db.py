"""
src/db.py — Conexión a SQL Server con SQLAlchemy + pyodbc
Ajusta SERVER y DATABASE según tu entorno local.
"""

from sqlalchemy import create_engine, text
import urllib

# ── CONFIGURACIÓN ─────────────────────────────────────────────────
SERVER   = "localhost"          # o "localhost\\SQLEXPRESS"
DATABASE = "lakehouse_db"
DRIVER   = "ODBC Driver 18 for SQL Server"   

# Conexión con autenticación Windows (sin usuario/contraseña)
params = urllib.parse.quote_plus(
    f"DRIVER={{{DRIVER}}};"
    f"SERVER={SERVER};"
    f"DATABASE={DATABASE};"
    f"Trusted_Connection=yes;"
    f"Encrypt=no;"                 # <- Desactiva el cifrado obligatorio del Driver 18
    f"TrustServerCertificate=yes;" # <- Evita el error de cadena de certificación no confiable
)

CONNECTION_STRING = f"mssql+pyodbc:///?odbc_connect={params}"


def get_engine():
    """Devuelve el engine de SQLAlchemy. Llámalo una sola vez por módulo."""
    engine = create_engine(CONNECTION_STRING, fast_executemany=True)
    return engine


def ensure_schemas(engine):
    """Crea los schemas RAW, STAGE y ANALYTICS si no existen."""
    schemas = ["RAW", "STAGE", "ANALYTICS"]
    with engine.begin() as conn:
        for schema in schemas:
            conn.execute(text(
                f"IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = '{schema}') "
                f"EXEC('CREATE SCHEMA {schema}')"
            ))