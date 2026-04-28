from contextlib import contextmanager
from typing import Any

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine

from app.config import get_settings


settings = get_settings()

write_engine = create_engine(settings.database_url, pool_pre_ping=True, future=True)
read_engine = create_engine(
    settings.effective_readonly_database_url,
    pool_pre_ping=True,
    future=True,
)


@contextmanager
def readonly_connection():
    with read_engine.connect() as conn:
        with conn.begin():
            conn.execute(text("SET TRANSACTION READ ONLY"))
            conn.execute(text(f"SET LOCAL statement_timeout = {int(settings.query_timeout_ms)}"))
            yield conn


def get_schema_snapshot(engine: Engine | None = None) -> list[dict[str, Any]]:
    inspector = inspect(engine or read_engine)
    tables: list[dict[str, Any]] = []
    for table_name in inspector.get_table_names(schema="public"):
        columns = inspector.get_columns(table_name, schema="public")
        foreign_keys = inspector.get_foreign_keys(table_name, schema="public")
        indexes = inspector.get_indexes(table_name, schema="public")
        tables.append(
            {
                "table": table_name,
                "columns": [
                    {
                        "name": column["name"],
                        "type": str(column["type"]),
                        "nullable": bool(column.get("nullable", True)),
                        "default": str(column.get("default")) if column.get("default") is not None else None,
                    }
                    for column in columns
                ],
                "foreign_keys": foreign_keys,
                "indexes": indexes,
            }
        )
    return tables


def execute_select(sql: str) -> list[dict[str, Any]]:
    limited_sql = sql.rstrip().rstrip(";")
    with readonly_connection() as conn:
        result = conn.execute(text(limited_sql))
        rows = result.mappings().fetchmany(settings.max_rows)
        return [dict(row) for row in rows]


def explain_select(sql: str) -> None:
    with readonly_connection() as conn:
        conn.execute(text(f"EXPLAIN {sql.rstrip().rstrip(';')}"))
