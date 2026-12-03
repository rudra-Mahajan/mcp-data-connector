import pytest
from mcp_server import MCPDataConnector


def test_mcp_connector_lists_and_queries_safely():
    srv = MCPDataConnector(":memory:")
    srv.conn.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, region TEXT, amount REAL)")
    srv.conn.execute("INSERT INTO orders VALUES (1, 'APAC', 420.5), (2, 'EMEA', 190.0)")
    srv.conn.commit()

    resp = srv.handle_jsonrpc({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "query_readonly", "arguments": {"sql": "SELECT region, amount FROM orders ORDER BY amount DESC"}}})
    assert resp["result"]["rows"][0]["region"] == "APAC"

    blocked = srv.handle_jsonrpc({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "query_readonly", "arguments": {"sql": "DROP TABLE orders"}}})
    assert "error" in blocked
