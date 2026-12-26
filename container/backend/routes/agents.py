"""Coding agents — native OpenCode web SPA behind Cloudflare Access."""

import os

from fastapi import APIRouter

router = APIRouter(prefix="/api/agents", tags=["agents"])
redirect_router = APIRouter(include_in_schema=False)


@router.get("")
async def list_agents():
    return {
        "workdir": os.environ.get("AGENTS_REPO_DIR", "/home/cass/git"),
        "agents": [
            {
                "id": "opencode",
                "name": "OpenCode Web",
                "description": "Native OpenCode web UI with full sessions, diffs, and sub-agents.",
                "port": int(os.environ.get("AGENT_OPENCODE_PORT", "3002")),
                "url": os.environ.get("AGENT_OPENCODE_URL", ""),
                "auth": "code.hehaw.net via Cloudflare Access",
            },
        ],
    }
