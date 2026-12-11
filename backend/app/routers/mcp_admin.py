"""Admin API for MCP server settings."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from typing import Dict, Optional

from ..auth import require_role
from ..mcp_settings import get_mcp_settings, save_mcp_settings, DEFAULT_TOOLS
from ..config import settings

router = APIRouter(prefix="/api/mcp", tags=["mcp-admin"])


class McpToolsModel(BaseModel):
    execute_pipeline: Optional[bool] = None
    list_pipelines: Optional[bool] = None
    list_projects: Optional[bool] = None
    get_transaction: Optional[bool] = None
    trigger_schedule: Optional[bool] = None


class McpSettingsUpdate(BaseModel):
    enabled: Optional[bool] = None
    path: Optional[str] = None
    tools: Optional[McpToolsModel] = None


@router.get("", dependencies=[Depends(require_role("admin"))])
def read_mcp_settings():
    cfg = get_mcp_settings()
    base = (settings.frontend_base_url or "http://localhost:8000").rstrip("/")
    path = cfg.get("path") or "/mcp"
    return {
        **cfg,
        "endpoint_url": f"{base}{path}",
        "protocol": "Streamable HTTP",
        "protocol_version": "2025-03-26",
        "auth": ["X-Consumer-Key + X-Consumer-Secret", "Bearer JWT (operator+)"],
        "available_tools": list(DEFAULT_TOOLS.keys()),
    }


@router.put("", dependencies=[Depends(require_role("admin"))])
def update_mcp_settings(body: McpSettingsUpdate):
    data = body.model_dump(exclude_unset=True)
    if isinstance(data.get("tools"), dict):
        data["tools"] = {k: v for k, v in data["tools"].items() if v is not None}
    return save_mcp_settings(data)
