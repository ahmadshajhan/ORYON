"""Local stdio MCP client for ORYON -> oryon-mail-mcp (strictly zero TCP port)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


ROOT_DIR = Path(__file__).resolve().parent.parent


class OryonMailMCPClient:
    """Invokes mail.mcp_server over isolated stdio JSON-RPC pipes."""

    def __init__(self, mode: str | None = None, mock_fixture: str | Path | None = None) -> None:
        self.mode = mode
        self.mock_fixture = str(mock_fixture) if mock_fixture else None

    def _server_params(self) -> StdioServerParameters:
        env = dict(os.environ)
        if self.mode:
            env["ORYON_MAIL_MODE"] = self.mode
        if self.mock_fixture:
            env["ORYON_MAIL_MOCK_FILE"] = self.mock_fixture
        return StdioServerParameters(
            command=sys.executable,
            args=["-m", "mail.mcp_server"],
            cwd=str(ROOT_DIR),
            env=env,
        )

    async def list_tools(self) -> list[str]:
        async with stdio_client(self._server_params()) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                res = await session.list_tools()
                return [t.name for t in res.tools]

    async def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> Any:
        async with stdio_client(self._server_params()) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                res = await session.call_tool(name, arguments or {})
                texts = [getattr(c, "text", str(c)) for c in (res.content or [])]
                joined = "\n".join(texts).strip()
                if not joined:
                    return {}
                try:
                    return json.loads(joined)
                except json.JSONDecodeError:
                    return {"raw": joined}
