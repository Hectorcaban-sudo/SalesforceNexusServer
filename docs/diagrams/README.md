# Architecture diagrams

Mermaid versions of these flows live in [../ARCHITECTURE.md](../ARCHITECTURE.md) and render on GitHub.

## Suggested image assets

Drop the generated PNG/JPG posters here so docs and slides can reference them:

| File | Description |
|------|-------------|
| `system-architecture.jpg` | Clients → FastAPI → broker/workers → Salesforce |
| `execute-pipeline-flow.jpg` | High-level execute API steps |
| `execute-pipeline-flow-detailed.jpg` | Detailed execute API (auth, parent/child TX, response) |
| `scheduled-jobs-flow.jpg` | Cron → SOQL → inbound → pipelines |
| `end-to-end-pursuit-path.jpg` | Employee Agent / Hub → Nexus server → TechnoMile |

### How to add the images

1. Download the diagram images from the design chat (or export from your design tool).
2. Save them into this folder with the names above.
3. Commit on `feature/execute-pipeline` (or your docs branch).

Example markdown reference:

```markdown
![Execute Pipeline API Flow](diagrams/execute-pipeline-flow-detailed.jpg)
```

> **Note:** Binary image upload was not available through the automated GitHub connector used to create this folder; only the Markdown index and [ARCHITECTURE.md](../ARCHITECTURE.md) were committed automatically.
