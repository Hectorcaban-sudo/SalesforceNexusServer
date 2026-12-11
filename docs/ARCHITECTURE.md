# Nexus AI Server — Architecture

Product-style architecture and flow diagrams for the Nexus platform.

> **PNG posters:** High-resolution diagram images were generated in the design session.  
> Place them under `docs/diagrams/` (see [diagrams/README.md](diagrams/README.md)) if you want them in-repo.  
> The Mermaid diagrams below render natively on GitHub.

---

## 1. System Architecture

How clients connect into the FastAPI server and out to Salesforce and integrations.

```mermaid
flowchart LR
  subgraph Clients
    UI[Admin Console React]
    API[API Clients / Gateway]
    MCP[MCP Clients AI agents]
    SFUI[Salesforce Orgs]
  end

  subgraph Nexus["Nexus AI Server FastAPI"]
    REST[REST API\n/execute /schedules\n/transactions /orgs]
    MCPX[MCP Streamable HTTP\n/mcp]
    AUTH[Auth\nJWT + Consumer Key/Secret]
    BRK[Message Broker\ninbound / outbound]
    WRK[Workers\ninbound · outbound · flow walker]
    SCH[Scheduler APScheduler]
    CD[CometD Manager]
  end

  subgraph External
    SF[Salesforce\nPlatform Events · SOQL · Publish]
    SP[SharePoint / Integrations]
    PROC[DSS · Langflow · REST processors]
  end

  UI --> REST
  API --> REST
  MCP --> MCPX --> AUTH
  SFUI --> CD
  REST --> AUTH --> BRK --> WRK
  SCH --> BRK
  CD --> BRK
  WRK --> SF
  WRK --> SP
  WRK --> PROC
  SF --> CD
```

**Notes**

- Every pipeline/API/schedule run records a **transaction** (project-scoped, auditable).
- Auth: operator+ JWT **or** `X-Consumer-Key` + `X-Consumer-Secret` (REST execute and MCP).

---

## 2. Execute Pipeline API Flow

`POST /api/execute/{project}/pipeline/{pipeline_id}`

```mermaid
flowchart TD
  A[1 Client Request\nJWT or Consumer Key/Secret\npayload + optional org_id] --> B[2 Authentication\nverify client or JWT role]
  B -->|401/403| X[Reject]
  B --> C[3 Resolve Project and Pipeline\nid or name · ownership check]
  C -->|404/400| X
  C --> D[4 Parent Transaction\ndirection=api · status=processing\nstamp project_id]
  D --> E[5 Run Subflow\nchild tx direction=internal\nwalk flow_graph]
  E -->|no nodes| F[Parent failed · 400\nPipeline has no flow]
  E --> G[6 Finalize\nparent published or failed]
  G --> H[200 Response\ntransaction_id · result · trace]
```

### Detailed steps

| Step | What happens |
|------|----------------|
| **1. Client request** | Path: `project` (id or name), `pipeline_id`. Headers: Bearer JWT **or** consumer key + secret. Body: `{ "payload": {}, "org_id": null }`. |
| **2. Authentication** | Consumer path → `verify_client` (enabled, bcrypt). Scoped client must match project → else **403**. JWT path → role operator/admin. |
| **3. Resolve** | Project by id then name (ambiguous name → **400**). Pipeline load + project ownership → else **404**. |
| **4. Parent TX** | `direction=api`, channel = pipeline name, `status=processing`, **explicit `project_id`**, payload stored. |
| **5. Subflow** | Child TX `direction=internal`, inherits `project_id`. Requires `flow_graph.nodes`. Walk processors / transforms / rules. |
| **6. Finalize** | Success → parent `published` + **200** with result/trace. Failure → parent `failed` + **400**. |

**Requirements:** pipeline must have a saved flow with at least one node; consumer keys managed under **Admin → API clients**.

See also: [EXECUTE_API.md](EXECUTE_API.md), [openapi-execute.json](openapi-execute.json), [execute-pipeline.http](execute-pipeline.http), [MCP.md](MCP.md).

---

## 3. Scheduled Jobs Flow

Cron-driven SOQL poll that feeds the same inbound pipeline path as Platform Events.

```mermaid
flowchart LR
  A[1 Cron Tick\nAPScheduler · 5-field cron] --> B[2 Load Job and Org]
  B --> C[3 Run SOQL\nmax_records cap]
  C --> D[4 Build Payloads\nper_record or batch]
  D --> E[5 Queue Inbound\nTX direction=subscribe\nchannel=schedule:job_id]
  E --> F[6 Pipelines Run\ninbound worker]
```

| Field | Purpose |
|-------|---------|
| `cron` | 5 fields: min hour dom mon dow (default `0 2 * * *`) |
| `timezone` | Cron timezone (default UTC) |
| `mode` | `per_record` or `batch` |
| `pipeline_ids` | Pipelines to run for queued messages |
| `max_records` | Cap per run (default 500) |

**API:** `GET/POST/PUT/DELETE /api/schedules` · `POST /api/schedules/{id}/run` for an immediate run.

On each run the job is stamped with `last_run_at`, `last_count`, and `last_error`.

---

## 4. End-to-End Pursuit Path

Ties the Employee Agent / Pursuit Hub experience to the Nexus server and TechnoMile.

```mermaid
flowchart TB
  subgraph Experience["Employee Experience Salesforce"]
    EPA[Nexus Pursuit Assistant\nSearch Builder · Notice Briefing\nMarket Intel · Push]
    HUB[Pursuit Hub\nSaved Searches · Match Inbox · Alerts]
  end

  subgraph Server["Nexus AI Server"]
    PE[Platform Events / CometD]
    EXE[Execute API / Pipelines / MCP]
    SJ[Scheduled Jobs]
    TX[Transactions and Audit]
  end

  subgraph Out["Outbound"]
    PUSH[Push to TechnoMile Process\nPreview → Duplicate Check → Create/Link\n→ Docs → Log → Mark Pushed]
    TM[TechnoMile CRM]
  end

  EPA -->|Push / confirm| EXE
  HUB -->|events / auto-push| PE
  PE --> EXE
  SJ --> EXE
  EXE --> TX
  EXE --> PUSH
  PUSH --> TM
```

**Principles**

- Subagents **propose**; the employee **confirms**.
- Server **executes and audits** (transactions, project scope).
- TechnoMile is updated through the governed push process (including amendment path).

---

## Related docs

| Doc | Topic |
|-----|--------|
| [EXECUTE_API.md](EXECUTE_API.md) | Execute pipeline API reference |
| [MCP.md](MCP.md) | Model Context Protocol (Streamable HTTP) |
| [openapi-execute.json](openapi-execute.json) | Gateway-ready OpenAPI (execute only) |
| [execute-pipeline.http](execute-pipeline.http) | REST Client test file |
| [ADMINISTRATOR_MANUAL.md](ADMINISTRATOR_MANUAL.md) | Ops / security / API clients |
