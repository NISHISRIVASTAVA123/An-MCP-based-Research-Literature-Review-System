"""Genuine Python MCP Protocol Client (mcp 2.3.0 ClientSession over stdio or memory streams)."""

import asyncio
from contextlib import asynccontextmanager
import os
import sys
from typing import Any, AsyncIterator, Dict, Optional
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.shared.memory import create_client_server_memory_streams
from sqlalchemy.engine import Engine

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.services.mcp.server import mcp_server
from backend.app.services.mcp.tool_contracts import (
    extract_tool_result_payload,
    validate_tool_call_contract,
)
from backend.app.services.persistence.database import active_workflow_db_engine


def _unwrap_single_exception(exc: BaseException) -> BaseException:
    """Unwraps nested AnyIO single-exception TaskGroup ExceptionGroups to surface the true cause."""
    while isinstance(exc, BaseExceptionGroup) and len(exc.exceptions) == 1:
        exc = exc.exceptions[0]
    return exc


class McpInvocationTimeoutError(TimeoutError):
    """Raised when an MCP ClientSession call_tool times out before receiving a response."""

    def __init__(self, tool_name: str, timeout_seconds: float, correlation_id: str):
        super().__init__(f"MCP call '{tool_name}' timed out after {timeout_seconds}s (corr={correlation_id}).")
        self.tool_name = tool_name
        self.timeout_seconds = timeout_seconds
        self.correlation_id = correlation_id


class McpProtocolClient:
    """Executes real MCP protocol operations (`initialize`, `list_tools`, `call_tool`) via ClientSession."""

    def __init__(
        self,
        transport: str = "stdio",
        database_url: Optional[str] = None,
        bind_engine: Optional[Engine] = None,
        call_timeout_seconds: float = 60.0,
    ):
        if transport not in ("stdio", "memory"):
            raise ValueError(f"Unsupported MCP transport '{transport}'. Use 'stdio' or 'memory'.")
        self.transport = transport
        self.bind_engine = bind_engine
        if database_url:
            self.database_url = database_url
        elif bind_engine is not None:
            self.database_url = bind_engine.url.render_as_string(hide_password=False)
        else:
            self.database_url = settings.DATABASE_URL
        self.call_timeout_seconds = float(call_timeout_seconds)

    def _build_stdio_params(self) -> StdioServerParameters:
        env = dict(os.environ)
        env["DATABASE_URL"] = self.database_url
        env["MCP_STDIO_MODE"] = "1"
        env["PYTHONUNBUFFERED"] = "1"
        project_root = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")
        )
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{project_root}{os.pathsep}{existing_pp}" if existing_pp else project_root
        return StdioServerParameters(
            command=sys.executable,
            args=["-m", "backend.app.services.mcp.server"],
            env=env,
            cwd=project_root,
        )

    @asynccontextmanager
    async def open_session(self) -> AsyncIterator[ClientSession]:
        if self.transport == "stdio":
            params = self._build_stdio_params()
            async with stdio_client(params) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    yield session
            return

        # In-process JSON-RPC memory stream connected directly to mcp_server._lowlevel_server
        async with create_client_server_memory_streams() as (client_streams, server_streams):
            client_read, client_write = client_streams
            server_read, server_write = server_streams
            lowlevel = mcp_server._lowlevel_server
            server_task = asyncio.create_task(
                lowlevel.run(
                    server_read,
                    server_write,
                    lowlevel.create_initialization_options(),
                )
            )
            try:
                async with ClientSession(client_read, client_write) as session:
                    await session.initialize()
                    yield session
            finally:
                server_task.cancel()
                try:
                    await server_task
                except (asyncio.CancelledError, Exception):
                    pass

    async def discover_tools(self) -> Dict[str, Dict[str, Any]]:
        """Opens an initialized MCP ClientSession and discovers live server tools + schemas."""
        try:
            async with self.open_session() as session:
                result = await asyncio.wait_for(session.list_tools(), timeout=self.call_timeout_seconds)
                discovered: Dict[str, Dict[str, Any]] = {}
                for tool in getattr(result, "tools", []) or []:
                    schema = getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None) or {}
                    discovered[tool.name] = {
                        "name": tool.name,
                        "description": getattr(tool, "description", "") or "",
                        "inputSchema": schema,
                    }
                return discovered
        except BaseExceptionGroup as eg:
            raise _unwrap_single_exception(eg) from None

    async def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        correlation_id: str,
        timeout_seconds: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Discovers contract, validates arguments, and invokes `session.call_tool` via MCP protocol."""
        timeout = float(timeout_seconds or self.call_timeout_seconds)
        token = active_workflow_db_engine.set(self.bind_engine)
        try:
            async with self.open_session() as session:
                tools_res = await asyncio.wait_for(session.list_tools(), timeout=timeout)
                discovered = {
                    t.name: {
                        "name": t.name,
                        "description": getattr(t, "description", "") or "",
                        "inputSchema": getattr(t, "input_schema", None) or getattr(t, "inputSchema", None) or {},
                    }
                    for t in (getattr(tools_res, "tools", []) or [])
                }
                validate_tool_call_contract(tool_name, arguments, discovered)
                try:
                    raw_res = await asyncio.wait_for(
                        session.call_tool(tool_name, arguments=arguments),
                        timeout=timeout,
                    )
                except asyncio.TimeoutError as exc:
                    logger.warning(f"MCP tool '{tool_name}' timed out after {timeout}s (corr={correlation_id}).")
                    raise McpInvocationTimeoutError(tool_name, timeout, correlation_id) from exc

                return extract_tool_result_payload(raw_res)
        except BaseExceptionGroup as eg:
            raise _unwrap_single_exception(eg) from None
        finally:
            active_workflow_db_engine.reset(token)
