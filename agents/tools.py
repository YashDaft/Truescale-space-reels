"""Connects the research agent to the MCP servers.

Each server runs as its own process and is reached over stdio, the same way
Claude Desktop would. Tool results are JSON; every fact in them is collected
by code, so the model never has to copy a number.
"""

import json
import sys
from contextlib import AsyncExitStack

from mcp.client import Client
from mcp.client.stdio import StdioServerParameters, stdio_client

from agents.config import ROOT

SERVERS = ["mcp_servers.jpl", "mcp_servers.exoplanets", "mcp_servers.reference"]


class ToolError(Exception):
    pass


class McpToolBox:
    """Opens every MCP server, lists their tools and calls them. Use with `async with`."""

    def __init__(self, servers: list[str] = SERVERS):
        self.servers = servers
        self.clients: dict[str, Client] = {}  # tool name -> the client of the server that has it
        self.tools: list[dict] = []
        self._stack = AsyncExitStack()

    async def __aenter__(self):
        for module in self.servers:
            params = StdioServerParameters(command=sys.executable, args=["-m", module], cwd=str(ROOT))
            client = await self._stack.enter_async_context(Client(stdio_client(params)))
            for tool in (await client.list_tools()).tools:
                self.clients[tool.name] = client
                self.tools.append({"name": tool.name, "description": tool.description or "", "input_schema": tool.input_schema})
        return self

    async def __aexit__(self, *exc):
        await self._stack.aclose()

    async def call(self, name: str, arguments: dict) -> dict:
        if name not in self.clients:
            raise ToolError(f'There is no tool called "{name}"')
        result = await self.clients[name].call_tool(name, arguments)
        text = result.content[0].text if result.content else ""
        if result.is_error:
            raise ToolError(text)
        return json.loads(text)
