# Changelog

## 1.6.0 — 2026-12-10
### MCP Server (Model Context Protocol)
- Streamable HTTP endpoint at `POST /mcp` for AI clients (Cursor, Claude, agents).
- Auth reuses API clients (`X-Consumer-Key` / `X-Consumer-Secret`) or operator+ JWT; project scope enforced like execute.
- Tools: `execute_pipeline`, `list_pipelines`, `list_projects` (on by default); `get_transaction`, `trigger_schedule` (off by default).
- Admin page **Administration → MCP Server**: enable/disable endpoint, tool allow-list, copy-paste client JSON.
- Admin API: `GET/PUT /api/mcp`.
- Docs: `docs/MCP.md`. App version **1.6.0**.

## 1.5.0 — 2026-11-17
### Execute a pipeline
- `POST /api/execute/{project}/pipeline/{pipeline_id}` runs a saved pipeline in that project and returns its result. `project` is an id or a name. Body is the payload, plus an optional `org_id`.
- The call is recorded as a transaction. The response includes that id and the node trace.
- Auth is a login token, or a consumer key and secret. Send `X-Consumer-Key` and `X-Consumer-Secret`. Create clients under Administration → API clients, or on the Security page. A client can be limited to one project. The secret is shown once.
- App version is 1.5.0. Docs: `docs/EXECUTE_API.md`. Swagger is at `/docs`.

### REST processors
- Administration and each project have a REST processor collection. Global ones are shared. Project ones belong to that project.
- A processor has a URL, method, timeout, custom headers, a verify-SSL switch, and a Jinja body template.
- Test sends a sample payload and shows the response. It does not start a pipeline.
- A flow processor node can select REST, the same way it selects Chroma. The response becomes Payload_Json__c.
- Processors in the sidebar is one expandable group: Python, Chroma, REST.

### Chroma metadata filter
- A Chroma processor holds a list of metadata fields. Each row is a field name and how to read it from the question: project number, keyword, after a word, or sort by date. Several matches are combined with `$and`.
- Questions that only name those fields ("latest modification for project 1234") use `collection.get(where=...)` and skip the embedding. Several fields are combined with `$and`.
- "Latest" / "last N" sorts the filtered hits by the configured date field.
- Other questions still embed and use semantic search.
- Administration has a Databases page. Postgres connections can be saved and tested. A Chroma processor can select one. Other engines can be added later.
- A metadata-only question no longer opens Chroma first. Postgres uses a 15s statement timeout, and Chroma open/query give up after 20s/30s instead of leaving the test on Running.

## 1.4.2 — 2026-10-19
### Flow transform
- A Transform node only changes the result for nodes downstream of it. Sibling branches, including publish, keep the original processor result.
- You can drop more than one Transform node. Each one keeps its own Jinja2 template.
- A transform that does not render valid JSON no longer adds `transformed_text` to the result. The error stays on that branch.
- `tojson` is not HTML-escaped, and `fromjson` can parse a JSON string such as Chroma `Payload_Json__c`.
- Example passthrough transform: `examples/mirror_input.j2`.
- Example that guarantees `replyText` for both DSS and Chroma: `examples/ensure_reply_text.j2`.

## 1.4.1 — 2026-10-19
### Salesforce connections
- A failed CometD handshake drops the cached Salesforce session and retries with a fresh login. `last_error` stores Salesforce's failure reason instead of the generic handshake message.
- Cached sessions expire after 90 minutes.
- Enabling, disabling, or editing one org restarts only that org. Event channel changes restart only the org that owns the channel. Manual resync and config import still restart every active org.

## 1.4.0 — 2026-10-08
### Flow designer and transactions
- Publish nodes on the continuing path wait until it finishes; `side` / `isolated` edges run as child transactions.
- Each visited node is recorded as `flow_trace`; Transactions has a **Trace** tab (input/output per node) and the timeline follows the trace.
- Transactions time filter adds Last 7d, Last 30d and a custom date range.
- **Flow action** node in the palette; Templates page (`/templates`) to list, import, edit and delete flow templates.
- Chroma pipeline results are published in the DSS event schema.

### Flow actions
- Reusable flow actions: Salesforce get, Salesforce delete, SharePoint file (optional replace existing), and Chroma.
- A Chroma action calls the saved Chroma processor and returns the hits, including document and metadata, to the next node.
- Flow actions page at `/flow-actions`, under the project navigation.
- Processor mode `flow_action` runs one saved action. Processor mode `pipeline` runs another saved pipeline and returns its result.

### Pipelines
- A pipeline can be created from the Pipelines page with no event. Source shows as standalone.
- NBF ContentDocument template: `examples/nbf_content_document_pipeline.json`. New pipeline can start from that template.

## 1.3.0 — 2026-10-07
### Chroma
- Chroma is now selectable as a processing mode: global mode pill (with processor picker), flow
  designer Processor node, and per-event routing.
- Fixed `/api/chroma/query`: `n_results` is honored and free text is no longer rendered as Jinja.
- `cert_id` validated against path traversal; CA cert PEMs are included in configuration
  export/import.
- Chroma page uses the toast system correctly and reports load/save errors.
- Removed dead `chroma_flow.py`.
- Example transform for publishing Chroma document and metadata in the DSS event schema: `examples/chroma_dss_transform.j2`.
- Chroma processors can be edited and deleted. Add, edit, and test open in dialogs. Administration holds global processors; the project page holds project processors.

### Admin console
- Toasts on saves across the admin console; read-only Processors viewer; two-pane Logs with
  transaction linking; `NEXUS_TRANSACTION_ID` passed to processors with unbuffered stderr.

## Transactions console
Three-pane Transactions page: stream filters (org, channel, time, hide skipped), Event group tabs (Related events / Pipeline run), Inspector (Payload / Result / Error).
