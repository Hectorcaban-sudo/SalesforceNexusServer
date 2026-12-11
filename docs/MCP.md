# MCP Server (Model Context Protocol)

Version **1.6.0** adds a **Streamable HTTP** MCP endpoint so AI clients (Cursor, Claude Desktop, custom agents) can discover and call Nexus tools with the same credentials as the Execute API.

## Endpoint

```http
POST /mcp
```

- Protocol: Streamable HTTP (JSON-RPC 2.0 body)
- Disable from **Administration → MCP Server** (returns 503 when off)

## Authentication

Same model as [EXECUTE_API.md](EXECUTE_API.md):

| Method | Headers |
|--------|---------|
| API client | `X-Consumer-Key` + `X-Consumer-Secret` |
| Operator / admin | `Authorization: Bearer <JWT>` |

Optional **project scope** on an API client applies to every MCP tool call.

Manage clients under **Administration → API clients**. MCP does not store separate secrets.

## Tools

| Tool | Default | Description |
|------|---------|-------------|
| `execute_pipeline` | on | Run a pipeline (`project`, `pipeline_id`, `payload`, optional `org_id`) |
| `list_pipelines` | on | List pipelines for a project |
| `list_projects` | on | List projects visible to the credential |
| `get_transaction` | off | Fetch a transaction by id |
| `trigger_schedule` | off | Run a scheduled job now |

Enable/disable tools on the MCP Server admin page. Execution uses the same `run_subflow` path and transaction recording as REST execute.

## Client config example

```json
{
  "mcpServers": {
    "nexus": {
      "url": "http://localhost:8000/mcp",
      "headers": {
        "X-Consumer-Key": "YOUR_KEY",
        "X-Consumer-Secret": "YOUR_SECRET"
      }
    }
  }
}
```

Copy a filled template from **Administration → MCP Server**.

## Admin API

| Method | Path | Role |
|--------|------|------|
| GET | `/api/mcp` | admin |
| PUT | `/api/mcp` | admin |

Body for PUT may include `enabled`, `path`, and `tools` flags.

## Related

- [EXECUTE_API.md](EXECUTE_API.md) — REST execute + consumer keys
- [ARCHITECTURE.md](ARCHITECTURE.md) — system flows
