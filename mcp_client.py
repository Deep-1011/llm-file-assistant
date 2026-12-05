"""Synchronous MCP client used by the agent.

LangGraph nodes are synchronous, while the MCP SDK is async. Each MCPClient runs one long-lived asyncio task on a
background thread that owns the stdio connection; tool calls are submitted to that loop and awaited from the caller.

    hub = MCPHub.from_config()            # starts every server in mcp_servers.json
    hub.call("filesystem", "read_file", {"path": "data/resumes/x.txt"})
    hub.read_resource("filesystem", "resumes://index")
    hub.close()
"""
import asyncio
import atexit
import json
import os
import sys
import threading

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = os.path.dirname(os.path.abspath(__file__))


class MCPToolError(Exception):
    """A tool returned isError. code/status come from the server's JSON error body when present."""

    def __init__(self, server, tool, message):
        self.server, self.tool = server, tool
        try:
            body = json.loads(message.split(": ", 1)[1] if message.startswith("Error executing tool") else message)
        except (ValueError, IndexError):
            body = {"code": "TOOL_ERROR", "status": 500, "message": message}
        self.code, self.status, self.message = body.get("code"), body.get("status"), body.get("message", message)
        super().__init__(f"[{server}.{tool}] {self.code} ({self.status}): {self.message}")


class MCPClient:
    def __init__(self, name: str, command: str, args: list, env: dict = None, cwd: str = HERE):
        self.name = name
        self.params = StdioServerParameters(command=command, args=args, env={**os.environ, **(env or {})}, cwd=cwd)
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True, name=f"mcp-{name}")
        self.thread.start()
        self._ready = threading.Event()
        self._error = None
        self._stop = None
        self.session = None
        self.tools = {}
        asyncio.run_coroutine_threadsafe(self._run(), self.loop)
        if not self._ready.wait(60):
            raise TimeoutError(f"MCP server {name} did not start")
        if self._error:
            raise self._error

    async def _run(self):
        self._stop = asyncio.Event()
        try:
            async with stdio_client(self.params) as (read, write):
                async with ClientSession(read, write) as session:
                    init = await session.initialize()
                    self.server_info = init.server_info
                    self.session = session
                    self.tools = {t.name: t for t in (await session.list_tools()).tools}
                    self._ready.set()
                    await self._stop.wait()
        except Exception as e:  # noqa: BLE001
            self._error = e
            self._ready.set()

    def _submit(self, coro, timeout=600):
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout)

    def call(self, tool: str, arguments: dict = None, timeout: float = 600):
        result = self._submit(self.session.call_tool(tool, arguments or {}), timeout)
        text = "".join(getattr(c, "text", "") for c in result.content)
        if result.is_error:
            raise MCPToolError(self.name, tool, text)
        if result.structured_content is not None:
            sc = result.structured_content
            return sc.get("result", sc) if isinstance(sc, dict) and set(sc) == {"result"} else sc
        try:
            return json.loads(text)
        except ValueError:
            return text

    def list_resources(self):
        res = self._submit(self.session.list_resources()).resources
        templates = self._submit(self.session.list_resource_templates()).resource_templates
        return {"resources": [str(r.uri) for r in res], "templates": [t.uri_template for t in templates]}

    def read_resource(self, uri: str) -> str:
        return "".join(getattr(c, "text", "") for c in self._submit(self.session.read_resource(uri)).contents)

    def close(self):
        if self._stop and not self._stop.is_set():
            self.loop.call_soon_threadsafe(self._stop.set)
            try:
                asyncio.run_coroutine_threadsafe(asyncio.sleep(0.2), self.loop).result(5)
            except Exception:  # noqa: BLE001
                pass
        self.loop.call_soon_threadsafe(self.loop.stop)


class MCPHub:
    """Several MCP servers behind one object. Tools are addressed as (server, tool)."""

    def __init__(self, clients: dict):
        self.clients = clients
        atexit.register(self.close)

    @classmethod
    def from_config(cls, path: str = None, only: list = None, env: dict = None):
        path = path or os.getenv("MCP_SERVERS", os.path.join(HERE, "mcp_servers.json"))
        servers = json.load(open(path))["servers"]
        clients = {}
        for name, spec in servers.items():
            if only and name not in only:
                continue
            command = sys.executable if spec["command"] == "python" else spec["command"]
            clients[name] = MCPClient(name, command, spec.get("args", []), {**spec.get("env", {}), **(env or {})})
        return cls(clients)

    def call(self, server: str, tool: str, arguments: dict = None, **kw):
        return self.clients[server].call(tool, arguments, **kw)

    def read_resource(self, server: str, uri: str) -> str:
        return self.clients[server].read_resource(uri)

    def has(self, server: str) -> bool:
        return server in self.clients

    def describe(self) -> dict:
        return {name: {"tools": sorted(c.tools), **c.list_resources()} for name, c in self.clients.items()}

    def close(self):
        for c in self.clients.values():
            c.close()
        self.clients = {}
