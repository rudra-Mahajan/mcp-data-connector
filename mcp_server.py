"""Minimal Model Context Protocol (MCP) JSON-RPC tool server for safe SQLite data inspection."""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any, Dict, List


MUTATING_SQL_RE = re.compile(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|ATTACH|DETACH|PRAGMA)\b", re.I)


class MCPDataConnector:
    def __init__(self, db_path: str = ":memory:") -> None:
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row

    def list_tools(self) -> List[Dict[str, Any]]:
        return [
            {"name": "list_tables", "description": "List all tables in the connected SQLite database."},
            {"name": "describe_table", "description": "Inspect column names and types for a table."},
            {"name": "query_readonly", "description": "Execute a safe read-only SELECT query (max 100 rows)."},
        ]

    def list_tables(self) -> List[str]:
        rows = self.conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
        return [r["name"] for r in rows]

    def describe_table(self, table_name: str) -> List[Dict[str, Any]]:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", table_name):
            raise ValueError("Invalid table identifier")
        rows = self.conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        return [{"name": r["name"], "type": r["type"], "notnull": bool(r["notnull"])} for r in rows]

    def query_readonly(self, sql: str, limit: int = 100) -> List[Dict[str, Any]]:
        cleaned = sql.strip().rstrip(";")
        if not cleaned.upper().startswith("SELECT") or ";" in cleaned or MUTATING_SQL_RE.search(cleaned):
            raise PermissionError("Only single-statement read-only SELECT queries are permitted.")
        rows = self.conn.execute(f"SELECT * FROM ({cleaned}) LIMIT ?", (min(limit, 100),)).fetchall()
        return [dict(r) for r in rows]

    def handle_jsonrpc(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        req_id = payload.get("id")
        method = payload.get("method")
        params = payload.get("params") or {}
        try:
            if method == "tools/list":
                result: Any = {"tools": self.list_tools()}
            elif method == "tools/call":
                name = params.get("name")
                args = params.get("arguments") or {}
                if name == "list_tables":
                    result = {"tables": self.list_tables()}
                elif name == "describe_table":
                    result = {"columns": self.describe_table(args["table_name"])}
                elif name == "query_readonly":
                    result = {"rows": self.query_readonly(args["sql"])}
                else:
                    raise ValueError(f"Unknown tool: {name}")
            else:
                raise ValueError(f"Unsupported method: {method}")
            return {"jsonrpc": "2.0", "id": req_id, "result": result}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32000, "message": str(exc)}}


if __name__ == "__main__":
    server = MCPDataConnector()
    print(json.dumps(server.handle_jsonrpc({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}), indent=2))
