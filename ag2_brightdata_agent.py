#!/usr/bin/env python3
"""AG2 agent wired to the local Bright Data MCP server."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent
GLOBAL_MCP_WRAPPER = Path.home() / ".local" / "bin" / "brightdata-mcp"
PROJECT_MCP_WRAPPER = PROJECT_ROOT / "scripts" / "brightdata-mcp"
DEFAULT_MCP_WRAPPER = Path(
    os.getenv(
        "BRIGHTDATA_MCP_WRAPPER",
        str(GLOBAL_MCP_WRAPPER if GLOBAL_MCP_WRAPPER.exists() else PROJECT_MCP_WRAPPER),
    )
)
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
DEFAULT_PROMPT = (
    "Use Bright Data to find three current public sources about recent battery "
    "technology breakthroughs. Return a concise summary with source URLs."
)


def load_env(path: Path = PROJECT_ROOT / ".env") -> None:
    """Load simple KEY=VALUE pairs from .env without adding another dependency."""
    if not path.exists():
        return

    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'\"")
        if key and key not in os.environ:
            os.environ[key] = value


def ensure_brightdata_token() -> None:
    if os.getenv("API_TOKEN"):
        return

    brightdata_token = os.getenv("BRIGHTDATA_API_TOKEN")
    if brightdata_token:
        os.environ["API_TOKEN"] = brightdata_token
        return

    raise RuntimeError(
        "Missing Bright Data token. Set API_TOKEN or BRIGHTDATA_API_TOKEN in .env."
    )


def ensure_mcp_wrapper(path: Path) -> None:
    if not path.exists():
        raise FileNotFoundError(f"Bright Data MCP wrapper not found: {path}")
    if not os.access(path, os.X_OK):
        raise PermissionError(f"Bright Data MCP wrapper is not executable: {path}")


def build_agent(model: str, mcp_wrapper: Path):
    try:
        from autogen.beta import Agent
        from autogen.beta.config import OpenAIConfig
        from autogen.beta.tools import MCPServer, MCPStdioServerConfig
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "AG2 is not installed. Run: .venv/bin/pip install -r requirements.txt"
        ) from exc

    api_key = os.getenv("OPENAI_API_KEY")
    base_url = os.getenv("OPENAI_BASE_URL")
    if not api_key and not base_url:
        raise RuntimeError(
            "Missing OPENAI_API_KEY. Add it to .env or export it before running the agent."
        )

    config_kwargs: dict[str, Any] = {"model": model}
    if api_key:
        config_kwargs["api_key"] = api_key
    if base_url:
        config_kwargs["base_url"] = base_url

    llm_config = OpenAIConfig(**config_kwargs)
    brightdata_mcp = MCPServer(
        MCPStdioServerConfig(
            command=str(mcp_wrapper),
            cwd=str(PROJECT_ROOT),
            server_label="bright-data",
            description="Bright Data MCP tools for public web search and scraping.",
        )
    )

    return Agent(
        name="brightdata_researcher",
        prompt=(
            "You are a focused research agent. Use Bright Data MCP tools for "
            "current public web data. Prefer discover or search_engine for broad "
            "research and scrape_as_markdown only when a source page needs details. "
            "Cite source URLs in the final answer."
        ),
        config=llm_config,
        tools=[brightdata_mcp],
    )


async def run_agent(prompt: str, model: str, mcp_wrapper: Path) -> None:
    agent = build_agent(model=model, mcp_wrapper=mcp_wrapper)
    response = await agent.ask(prompt)
    print(response.content or response.body)


def list_mcp_tools(mcp_wrapper: Path) -> None:
    """Smoke-test the Bright Data MCP server without needing an LLM key."""
    payload = "\n".join(
        [
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {
                            "name": "ag2-brightdata-agent-smoke-test",
                            "version": "0.1.0",
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "notifications/initialized",
                    "params": {},
                }
            ),
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/list",
                    "params": {},
                }
            ),
            "",
        ]
    )

    completed = subprocess.run(
        [str(mcp_wrapper)],
        cwd=PROJECT_ROOT,
        input=payload,
        text=True,
        capture_output=True,
        timeout=60,
        check=False,
    )

    if completed.returncode != 0:
        sys.stderr.write(completed.stderr)
        sys.stderr.write(completed.stdout)
        raise RuntimeError(f"Bright Data MCP exited with code {completed.returncode}")

    tools_response = None
    for line in completed.stdout.splitlines():
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue

        if message.get("id") == 2:
            tools_response = message
            break

    if tools_response is None:
        sys.stderr.write(completed.stderr)
        sys.stderr.write(completed.stdout)
        raise RuntimeError("Bright Data MCP did not return a tools/list response.")

    tools = tools_response["result"]["tools"]
    print("Bright Data MCP tools:")
    for tool in tools:
        print(f"- {tool['name']}: {tool.get('description', '').splitlines()[0]}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "prompt",
        nargs="*",
        help="Prompt for the AG2 agent. Defaults to a battery-tech research task.",
    )
    parser.add_argument(
        "--list-tools",
        action="store_true",
        help="List Bright Data MCP tools without calling an LLM.",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"OpenAI-compatible model name. Default: {DEFAULT_MODEL}",
    )
    parser.add_argument(
        "--mcp-wrapper",
        type=Path,
        default=DEFAULT_MCP_WRAPPER,
        help=f"Path to the Bright Data MCP wrapper. Default: {DEFAULT_MCP_WRAPPER}",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    load_env()

    try:
        ensure_brightdata_token()
        ensure_mcp_wrapper(args.mcp_wrapper)

        if args.list_tools:
            list_mcp_tools(args.mcp_wrapper)
            return 0

        prompt = " ".join(args.prompt).strip() or DEFAULT_PROMPT
        asyncio.run(run_agent(prompt=prompt, model=args.model, mcp_wrapper=args.mcp_wrapper))
        return 0
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
