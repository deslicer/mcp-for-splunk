# MCP Session Management in HTTP Mode

Streamable HTTP supports two client styles with this server:

1. **Sessionless** (default) — `MCP_STATELESS_HTTP=true`; no sticky session
   required; send `X-Splunk-*` on each request.
2. **Session-scoped** — let the SDK carry the server-issued `MCP-Session-ID`
   when required, and send the Splunk headers on every request.

For copy-paste client configs, see
**[HTTP Client Connection Modes](guides/configuration/http-client-modes.md)**.

HTTP clients should `GET /health` and read `http.session_mode` (or
`X-MCP-Session-Mode`) before `initialize`. `sessionless` means omit session
ids. When the discovery fields are missing, use the SDK's session handshake.

## Prefer a real MCP client

Use FastMCP Client, Cursor, Claude Desktop, or MCP Inspector. They perform the
protocol handshake correctly. Raw `httpx`/`curl` loops that POST `initialize`
and `tools/call` on separate connections often fail with:

```json
{
  "jsonrpc": "2.0",
  "id": "server-error",
  "error": {
    "code": -32600,
    "message": "Bad Request: Missing session ID"
  }
}
```

That error means the transport expected a handshake-era session that your raw
client did not continue. Fixes:

- Use FastMCP Client (recommended)
- Or run the server with `MCP_STATELESS_HTTP=true` (default) and still use a
  proper MCP client for the initialize handshake within one connection

## Sessionless vs session-scoped (quick)

### Sessionless

```python
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport

headers = {
    "X-Splunk-Host": "splunk.example.com",
    "X-Splunk-Port": "8089",
    "X-Splunk-Token": "<token>",
    "X-Splunk-Scheme": "https",
    "X-Splunk-Verify-SSL": "true",
}
# No X-Session-ID / MCP-Session-ID
transport = StreamableHttpTransport("http://localhost:8003/mcp", headers=headers)
async with Client(transport) as client:
    await client.call_tool("get_splunk_health", {})
```

### Session-scoped

```python
headers = {
    "X-Session-ID": "my-session-123",
    "X-Splunk-Host": "splunk.example.com",
    "X-Splunk-Port": "8089",
    "X-Splunk-Username": "admin",
    "X-Splunk-Password": "changeme",
    "X-Splunk-Scheme": "https",
    "X-Splunk-Verify-SSL": "false",
}
transport = StreamableHttpTransport("http://localhost:8003/mcp", headers=headers)
async with Client(transport) as client:
    await client.call_tool("list_indexes", {})
```

## Request credentials

Set `X-Splunk-*` in the HTTP transport's default headers. Tools resolve the
connection from the active request. A custom `X-Session-ID` is optional for
log correlation.

## Troubleshooting

| Error | Fix |
|-------|-----|
| Missing session ID | Use FastMCP Client; confirm `MCP_STATELESS_HTTP=true` for LB setups |
| Splunk connection not available | Send `X-Splunk-*` headers or set server `SPLUNK_*` defaults |

## Examples

- Sessionless token probe: `scripts/test_sessionless_http.py`
- Header smoke tests: `scripts/test_mcp_simple.py`, `scripts/test_mcp_with_headers.py`

## References

- [HTTP Client Connection Modes](guides/configuration/http-client-modes.md)
- [Client Configuration](guides/configuration/client_configuration.md)
- [FastMCP HTTP docs](https://gofastmcp.com)
- [MCP specification](https://modelcontextprotocol.io)
