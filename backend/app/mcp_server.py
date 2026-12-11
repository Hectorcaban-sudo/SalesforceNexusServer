"""
Streamable HTTP MCP endpoint for Nexus.

POST /mcp  (JSON-RPC). Auth: X-Consumer-Key + X-Consumer-Secret, or Bearer JWT (operator+).
Same project scope rules as POST /api/execute/.../pipeline/...
"""
from __future__ import annotations

import json
from typing import Any, Optional

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from jose import JWTError, jwt

from .api_clients import verify_client
from .config import settings
from .database import projects_table, event_pipelines_table, event_configs_table, transactions_table, Q
from .logging_config import log_event
from .mcp_settings import get_mcp_settings, tool_enabled

router = APIRouter(tags=["mcp"])

PROTOCOL_VERSION = "2025-03-26"
SERVER_INFO = {"name": "nexus-ai-server", "version": getattr(settings, "app_version", "1.6.0")}


def _auth_from_request(request: Request) -> dict:
    key = (request.headers.get("x-consumer-key") or "").strip()
    secret = (request.headers.get("x-consumer-secret") or "").strip()
    authz = request.headers.get("authorization") or ""

    if key or secret:
        client = verify_client(key, secret)
        if not client:
            raise PermissionError("Invalid consumer key or secret")
        return {
            "kind": "client",
            "client_id": client.get("id"),
            "name": client.get("name"),
            "project_id": client.get("project_id"),
        }

    if authz.lower().startswith("bearer "):
        token = authz.split(" ", 1)[1].strip()
        try:
            payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        except JWTError as exc:
            raise PermissionError("Invalid token") from exc
        username = payload.get("sub")
        if not username:
            raise PermissionError("Invalid token")
        from .database import users_table

        user = users_table.get(Q.username == username)
        if not user:
            raise PermissionError("Invalid token")
        role = user.get("role") or "viewer"
        rank = {"viewer": 0, "operator": 1, "admin": 2}.get(role, -1)
        if rank < 1:
            raise PermissionError("Operator role or higher required")
        return {"kind": "user", "user_id": username, "role": role, "project_id": None}

    raise PermissionError("Provide X-Consumer-Key/Secret or Authorization Bearer")


def _assert_project(auth: dict, project_id: str):
    scoped = auth.get("project_id")
    if scoped and scoped != project_id:
        raise PermissionError("Client not scoped to this project")


def _resolve_project(project: str) -> dict:
    row = projects_table.get(Q.id == project)
    if row:
        return row
    matches = [
        p for p in projects_table.all()
        if (p.get("name") or "").strip().lower() == project.strip().lower()
    ]
    if not matches:
        raise ValueError(f"Project not found: {project}")
    if len(matches) > 1:
        raise ValueError(f"Ambiguous project name '{project}'; use project id")
    return matches[0]


def _resolve_pipeline(pipeline_id: str, project_id: str) -> dict:
    row = event_pipelines_table.get(Q.id == pipeline_id)
    if not row:
        raise ValueError(f"Pipeline not found: {pipeline_id}")
    owner = row.get("project_id")
    if not owner and row.get("event_id"):
        ev = event_configs_table.get(Q.id == row.get("event_id")) or {}
        owner = ev.get("project_id")
    if owner and owner != project_id:
        raise ValueError("Pipeline is not in this project")
    return row


def _child_trace(parent_id: str) -> list:
    children = transactions_table.search(Q.parent_transaction_id == parent_id) or []
    if not children:
        return []
    child = sorted(children, key=lambda r: r.get("created_at") or 0, reverse=True)[0]
    return (child.get("result") or {}).get("flow_trace") or child.get("flow_trace") or []


async def tool_list_projects(auth: dict, _args: dict) -> list:
    rows = projects_table.all()
    if auth.get("project_id"):
        rows = [p for p in rows if p.get("id") == auth["project_id"]]
    return [{"id": p["id"], "name": p.get("name"), "enabled": p.get("enabled", True)} for p in rows]


async def tool_list_pipelines(auth: dict, args: dict) -> list:
    project = args.get("project")
    if not project:
        raise ValueError("project is required")
    proj = _resolve_project(str(project))
    _assert_project(auth, proj["id"])
    rows = []
    for p in event_pipelines_table.all():
        owner = p.get("project_id")
        if not owner and p.get("event_id"):
            ev = event_configs_table.get(Q.id == p.get("event_id")) or {}
            owner = ev.get("project_id")
        if owner == proj["id"] or (not owner and not auth.get("project_id")):
            if owner == proj["id"]:
                rows.append(p)
    return [
        {
            "id": p["id"],
            "name": p.get("name"),
            "enabled": p.get("enabled", True),
            "has_flow": bool((p.get("flow_graph") or {}).get("nodes")),
        }
        for p in rows
    ]


async def tool_execute_pipeline(auth: dict, args: dict) -> dict:
    from . import transactions as tx
    from .pipeline_mode import run_subflow

    project = args.get("project")
    pipeline_id = args.get("pipeline_id")
    payload = args.get("payload") if isinstance(args.get("payload"), dict) else {}
    org_id = args.get("org_id")

    if not project or not pipeline_id:
        raise ValueError("project and pipeline_id are required")

    proj = _resolve_project(str(project))
    _assert_project(auth, proj["id"])
    row = _resolve_pipeline(str(pipeline_id), proj["id"])
    graph = row.get("flow_graph") or {}
    if not graph.get("nodes"):
        raise ValueError(f"Pipeline {row.get('name') or pipeline_id} has no flow")

    org = org_id or row.get("org_id") or ""
    parent = tx.record_transaction(
        org_id=org,
        org_name=None,
        direction="api",
        channel=row.get("name") or "execute/pipeline",
        status="processing",
        payload=payload or {},
        pipeline_id=str(pipeline_id),
        pipeline_name=row.get("name"),
        project_id=proj["id"],
        project_name=proj.get("name"),
    )
    try:
        result = await run_subflow(str(pipeline_id), payload or {}, org, parent["id"])
        tx.update_transaction(parent["id"], status="published", result=result or {})
        log_event("info", f"MCP execute_pipeline finished", transaction_id=parent["id"], project_id=proj["id"])
        return {
            "project_id": proj["id"],
            "project_name": proj.get("name"),
            "pipeline_id": str(pipeline_id),
            "pipeline_name": row.get("name"),
            "transaction_id": parent["id"],
            "result": result or {},
            "trace": _child_trace(parent["id"]),
        }
    except Exception as exc:
        tx.update_transaction(parent["id"], status="failed", error=str(exc))
        log_event("error", f"MCP execute_pipeline failed: {exc}", transaction_id=parent["id"])
        raise


async def tool_get_transaction(auth: dict, args: dict) -> dict:
    tid = args.get("transaction_id")
    if not tid:
        raise ValueError("transaction_id is required")
    row = transactions_table.get(Q.id == tid)
    if not row:
        raise ValueError("Transaction not found")
    if auth.get("project_id") and row.get("project_id") and row["project_id"] != auth["project_id"]:
        raise PermissionError("Client not scoped to this transaction's project")
    return {
        "id": row.get("id"),
        "status": row.get("status"),
        "direction": row.get("direction"),
        "channel": row.get("channel"),
        "project_id": row.get("project_id"),
        "pipeline_id": row.get("pipeline_id"),
        "error": row.get("error"),
        "result": row.get("result"),
        "created_at": row.get("created_at"),
    }


async def tool_trigger_schedule(auth: dict, args: dict) -> dict:
    from .database import scheduled_jobs_table

    job_id = args.get("job_id")
    if not job_id:
        raise ValueError("job_id is required")
    job = scheduled_jobs_table.get(Q.id == job_id)
    if not job:
        raise ValueError("Scheduled job not found")
    if auth.get("project_id") and job.get("project_id") and job["project_id"] != auth["project_id"]:
        raise PermissionError("Client not scoped to this job's project")
    from .scheduler import run_job_now

    await run_job_now(job_id)
    return {"detail": "ok", "job_id": job_id}


TOOL_DEFS = {
    "list_projects": {
        "description": "List projects visible to this credential",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "handler": tool_list_projects,
    },
    "list_pipelines": {
        "description": "List pipelines for a project (id or name)",
        "inputSchema": {
            "type": "object",
            "properties": {"project": {"type": "string", "description": "Project id or name"}},
            "required": ["project"],
            "additionalProperties": False,
        },
        "handler": tool_list_pipelines,
    },
    "execute_pipeline": {
        "description": "Run a saved pipeline (same path as REST execute API)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string", "description": "Project id or name"},
                "pipeline_id": {"type": "string"},
                "payload": {"type": "object", "description": "Pipeline input payload"},
                "org_id": {"type": "string", "description": "Optional Salesforce org id"},
            },
            "required": ["project", "pipeline_id"],
            "additionalProperties": False,
        },
        "handler": tool_execute_pipeline,
    },
    "get_transaction": {
        "description": "Fetch a transaction by id",
        "inputSchema": {
            "type": "object",
            "properties": {"transaction_id": {"type": "string"}},
            "required": ["transaction_id"],
            "additionalProperties": False,
        },
        "handler": tool_get_transaction,
    },
    "trigger_schedule": {
        "description": "Run a scheduled job immediately",
        "inputSchema": {
            "type": "object",
            "properties": {"job_id": {"type": "string"}},
            "required": ["job_id"],
            "additionalProperties": False,
        },
        "handler": tool_trigger_schedule,
    },
}


def _enabled_tools() -> list[dict]:
    out = []
    for name, meta in TOOL_DEFS.items():
        if tool_enabled(name):
            out.append(
                {
                    "name": name,
                    "description": meta["description"],
                    "inputSchema": meta["inputSchema"],
                }
            )
    return out


def _rpc_error(id_val, code: int, message: str, status: int = 200):
    return JSONResponse(
        {"jsonrpc": "2.0", "id": id_val, "error": {"code": code, "message": message}},
        status_code=status,
    )


def _rpc_result(id_val, result: Any):
    return JSONResponse({"jsonrpc": "2.0", "id": id_val, "result": result})


@router.post("/mcp")
@router.post("/mcp/")
async def mcp_endpoint(request: Request):
    cfg = get_mcp_settings()
    if not cfg.get("enabled", True):
        return JSONResponse({"error": "MCP endpoint is disabled"}, status_code=503)

    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)

    if isinstance(body, list):
        # Batch not required for first ship; reject clearly
        return JSONResponse({"error": "Batch JSON-RPC not supported"}, status_code=400)

    msg_id = body.get("id")
    method = body.get("method") or ""
    params = body.get("params") if isinstance(body.get("params"), dict) else {}

    # Notifications (no id) — accept and return 202 empty
    if msg_id is None and method.startswith("notifications/"):
        return JSONResponse({} if False else None, status_code=202)

    try:
        auth = _auth_from_request(request)
    except PermissionError as exc:
        return _rpc_error(msg_id, -32001, str(exc), status=401)

    if method == "initialize":
        return _rpc_result(
            msg_id,
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
            },
        )

    if method == "ping":
        return _rpc_result(msg_id, {})

    if method == "tools/list":
        return _rpc_result(msg_id, {"tools": _enabled_tools()})

    if method == "tools/call":
        name = params.get("name") or ""
        arguments = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        if name not in TOOL_DEFS:
            return _rpc_error(msg_id, -32601, f"Unknown tool: {name}")
        if not tool_enabled(name):
            return _rpc_error(msg_id, -32601, f"Tool disabled: {name}")
        try:
            result = await TOOL_DEFS[name]["handler"](auth, arguments)
            # MCP tools/call result shape
            text = json.dumps(result, default=str)
            return _rpc_result(
                msg_id,
                {
                    "content": [{"type": "text", "text": text}],
                    "structuredContent": result,
                    "isError": False,
                },
            )
        except PermissionError as exc:
            return _rpc_error(msg_id, -32001, str(exc), status=403)
        except ValueError as exc:
            return _rpc_result(
                msg_id,
                {
                    "content": [{"type": "text", "text": str(exc)}],
                    "isError": True,
                },
            )
        except Exception as exc:
            log_event("error", f"MCP tools/call {name}: {exc}")
            return _rpc_result(
                msg_id,
                {
                    "content": [{"type": "text", "text": str(exc)}],
                    "isError": True,
                },
            )

    if method == "resources/list":
        return _rpc_result(msg_id, {"resources": []})

    if method == "prompts/list":
        return _rpc_result(msg_id, {"prompts": []})

    return _rpc_error(msg_id, -32601, f"Method not found: {method}")
