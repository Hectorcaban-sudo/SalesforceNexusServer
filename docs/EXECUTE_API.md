# Execute pipeline API

`POST /api/execute/{project}/pipeline/{pipeline_id}` runs a saved pipeline and returns its result.

- **project** — project id or unique name
- **pipeline_id** — pipeline id
- **Body** — `{ "payload": { }, "org_id": null }` (`org_id` optional)

## Auth

1. **Login JWT** — `Authorization: Bearer <token>` (role **operator** or **admin**), or
2. **API client** — headers `X-Consumer-Key` and `X-Consumer-Secret`

Create clients under **Administration → API clients**. Optionally limit a client to one project. The secret is shown once at creation.

## Response

On success: `project_id`, `project_name`, `pipeline_id`, `pipeline_name`, `transaction_id`, `result`, `trace`.

The run is stored as a transaction (`direction=api`) with `project_id` stamped so it appears under the project in the Transactions UI.

## Errors

| Code | Meaning |
|------|---------|
| 401 | Missing/invalid credentials |
| 403 | Client scoped to another project, or role too low |
| 404 | Project or pipeline not found |
| 400 | Ambiguous project name, pipeline has no flow, or execution failure |

The pipeline must have a saved **flow_graph** with at least one node.

## Related

- OpenAPI slice for gateways: [openapi-execute.json](openapi-execute.json)
- HTTP test file: [execute-pipeline.http](execute-pipeline.http)
- **MCP** (same auth, agent-friendly tools): [MCP.md](MCP.md)
