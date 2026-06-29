"""Read-only Postgres MCP server.

Exposes the core e-commerce schema (see db/init/001_schema.sql) to agents under
strict least privilege: it connects with the `mcp_readonly` role via
DATABASE_URL_RO and only ever runs *single* SELECT statements. Any attempt to
mutate data (INSERT/UPDATE/DELETE), run DDL, batch multiple statements, or smuggle
SQL via semicolons is rejected before it reaches the database. This is the primary
way the bandit/research agents inspect products, performance_events, bandit_state,
etc. without risking writes.
"""
from __future__ import annotations

import re

import psycopg
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel

from mcp.common.base import audit, env

app = FastMCP("postgres_ro")

ACTOR = "mcp.postgres_ro"

# Anything that is not a plain read is forbidden for the read-only role.
_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|truncate|grant|revoke|"
    r"merge|copy|call|do|vacuum|analyze|comment|reindex|cluster|"
    r"set|reset|begin|commit|rollback|savepoint|lock|listen|notify)\b",
    re.IGNORECASE,
)


class TableList(BaseModel):
    tables: list[str]


class Column(BaseModel):
    name: str
    data_type: str
    nullable: bool


class TableSchema(BaseModel):
    table: str
    columns: list[Column]


class QueryResult(BaseModel):
    columns: list[str]
    rows: list[list]
    row_count: int


def _connect() -> psycopg.Connection:
    return psycopg.connect(env("DATABASE_URL_RO"), autocommit=True)


def _reject_unless_single_select(sql: str) -> str:
    stripped = sql.strip().rstrip(";").strip()
    if not stripped:
        raise ValueError("empty query")
    # No multiple statements: only a trailing semicolon (already stripped) is ok.
    if ";" in stripped:
        raise ValueError("multiple statements are not allowed")
    if not re.match(r"^\s*(select|with)\b", stripped, re.IGNORECASE):
        raise ValueError("only SELECT/CTE queries are allowed")
    if _FORBIDDEN.search(stripped):
        raise ValueError("query contains a forbidden (non read-only) keyword")
    return stripped


@app.tool()
def list_tables() -> TableList:
    """List user tables visible to the read-only role in the public schema."""
    audit(ACTOR, "list_tables")
    with _connect() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
            "ORDER BY table_name"
        )
        return TableList(tables=[r[0] for r in cur.fetchall()])


@app.tool()
def describe_table(table: str) -> TableSchema:
    """Return column names, types and nullability for a single table."""
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", table):
        raise ValueError("invalid table name")
    audit(ACTOR, "describe_table", target=table)
    with _connect() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT column_name, data_type, is_nullable "
            "FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = %s "
            "ORDER BY ordinal_position",
            (table,),
        )
        cols = [
            Column(name=n, data_type=t, nullable=(nul == "YES"))
            for n, t, nul in cur.fetchall()
        ]
    if not cols:
        raise ValueError(f"table not found: {table}")
    return TableSchema(table=table, columns=cols)


@app.tool()
def run_select(sql: str) -> QueryResult:
    """Run a single read-only SELECT (or WITH ... SELECT) and return rows."""
    safe = _reject_unless_single_select(sql)
    audit(ACTOR, "run_select", target=safe[:200])
    with _connect() as conn, conn.cursor() as cur:
        cur.execute(safe)
        columns = [d.name for d in cur.description] if cur.description else []
        rows = [list(r) for r in cur.fetchall()]
    return QueryResult(columns=columns, rows=rows, row_count=len(rows))


if __name__ == "__main__":
    app.run()
