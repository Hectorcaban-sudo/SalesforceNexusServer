"""MCP server settings stored in admin_settings (id=mcp_settings)."""
from .database import admin_settings_table, Q

SETTINGS_ID = "mcp_settings"

DEFAULT_TOOLS = {
    "execute_pipeline": True,
    "list_pipelines": True,
    "list_projects": True,
    "get_transaction": False,
    "trigger_schedule": False,
}

DEFAULTS = {
    "enabled": True,
    "path": "/mcp",
    "tools": dict(DEFAULT_TOOLS),
}


def get_mcp_settings() -> dict:
    row = admin_settings_table.get(Q.id == SETTINGS_ID) or {}
    tools = dict(DEFAULT_TOOLS)
    raw_tools = row.get("tools")
    if isinstance(raw_tools, dict):
        for k, v in raw_tools.items():
            if k in tools:
                tools[k] = bool(v)
    return {
        "enabled": bool(row.get("enabled", DEFAULTS["enabled"])) if row else DEFAULTS["enabled"],
        "path": (row.get("path") or DEFAULTS["path"]).rstrip("/") or "/mcp",
        "tools": tools,
    }


def save_mcp_settings(data: dict) -> dict:
    current = get_mcp_settings()
    if "enabled" in data:
        current["enabled"] = bool(data["enabled"])
    if "path" in data and data["path"]:
        p = str(data["path"]).strip()
        if not p.startswith("/"):
            p = "/" + p
        current["path"] = p.rstrip("/") or "/mcp"
    if isinstance(data.get("tools"), dict):
        for k, v in data["tools"].items():
            if k in current["tools"]:
                current["tools"][k] = bool(v)
    record = {"id": SETTINGS_ID, **current}
    if admin_settings_table.get(Q.id == SETTINGS_ID):
        admin_settings_table.update(record, Q.id == SETTINGS_ID)
    else:
        admin_settings_table.insert(record)
    return get_mcp_settings()


def tool_enabled(name: str) -> bool:
    s = get_mcp_settings()
    return bool(s.get("enabled")) and bool((s.get("tools") or {}).get(name))
