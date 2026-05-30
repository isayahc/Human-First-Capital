from __future__ import annotations

import json
import subprocess
from typing import Any


class BrightDataMCPClient:
    def __init__(self, *, timeout_seconds: int = 75) -> None:
        self.timeout_seconds = timeout_seconds

    def available(self) -> bool:
        try:
            from ag2_brightdata_agent import (
                DEFAULT_MCP_WRAPPER,
                ensure_brightdata_token,
                ensure_mcp_wrapper,
                load_env,
            )

            load_env()
            ensure_brightdata_token()
            ensure_mcp_wrapper(DEFAULT_MCP_WRAPPER)
            return True
        except Exception:
            return False

    def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        from ag2_brightdata_agent import DEFAULT_MCP_WRAPPER, PROJECT_ROOT

        messages = [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {
                        "name": "supply-demand-agentic-loop",
                        "version": "0.1.0",
                    },
                },
            },
            {
                "jsonrpc": "2.0",
                "method": "notifications/initialized",
                "params": {},
            },
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            },
        ]
        payload = "\n".join(json.dumps(message) for message in messages) + "\n"
        completed = subprocess.run(
            [str(DEFAULT_MCP_WRAPPER)],
            cwd=str(PROJECT_ROOT),
            input=payload,
            text=True,
            capture_output=True,
            timeout=self.timeout_seconds,
            check=False,
        )
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr.strip() or completed.stdout.strip())

        tool_message = None
        for line in completed.stdout.splitlines():
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                continue
            if message.get("id") == 2:
                tool_message = message
                break
        if tool_message is None:
            raise RuntimeError("BrightData MCP did not return a tool response.")
        if "error" in tool_message:
            raise RuntimeError(json.dumps(tool_message["error"]))

        content = tool_message.get("result", {}).get("content", [])
        if not content:
            return None
        text = str(content[0].get("text") or "")
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text

    def search_engine_batch(self, queries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        result = self.call_tool("search_engine_batch", {"queries": queries})
        return result if isinstance(result, list) else []

    def search_engine(self, query: str, *, engine: str = "google", geo_location: str | None = None) -> dict[str, Any]:
        arguments: dict[str, Any] = {"query": query, "engine": engine}
        if geo_location:
            arguments["geo_location"] = geo_location
        result = self.call_tool("search_engine", arguments)
        return result if isinstance(result, dict) else {}

    def scrape_as_markdown(self, url: str) -> str:
        result = self.call_tool("scrape_as_markdown", {"url": url})
        return result if isinstance(result, str) else ""
