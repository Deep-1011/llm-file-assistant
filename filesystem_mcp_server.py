"""Filesystem MCP server.

Exposes the Milestone 1 file system tools over the Model Context Protocol (JSON-RPC 2.0 over stdio),
plus two MCP-specific capabilities:
  - watch_directory(): wait for new resumes to appear in a folder
  - batch_process():   read / search / inspect many files concurrently

Resources (discoverable with resources/list and resources/templates/list):
  - config://filesystem            active server configuration
  - resumes://index                list of resumes with size and modified time
  - resume://{filename}            text of one resume
  - server://capabilities          tools, resources and error codes this server supports

Run:   python filesystem_mcp_server.py            (stdio transport)
Config: mcp_config.json, overridable with MCP_FS_ROOTS (comma-separated) and MCP_CONFIG env vars.
"""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

import fs_tools

HERE = os.path.dirname(os.path.abspath(__file__))


# ------------------------------------------------------------------ configuration
DEFAULTS = {
    "roots": ["data", "reports"],
    "allowed_extensions": [".txt", ".pdf", ".docx", ".md", ".json"],
    "max_file_size_mb": 10,
    "batch_max_workers": 8,
    "batch_max_files": 500,
    "watch_poll_interval_seconds": 1.0,
    "watch_max_timeout_seconds": 300,
}


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    path = os.getenv("MCP_CONFIG", os.path.join(HERE, "mcp_config.json"))
    if os.path.exists(path):
        with open(path) as f:
            cfg.update(json.load(f).get("filesystem", {}))
    if os.getenv("MCP_FS_ROOTS"):
        cfg["roots"] = [r.strip() for r in os.environ["MCP_FS_ROOTS"].split(",") if r.strip()]
    base = os.getenv("MCP_FS_BASE", HERE)
    cfg["roots"] = [os.path.realpath(os.path.join(base, r)) for r in cfg["roots"]]
    for r in cfg["roots"]:
        os.makedirs(r, exist_ok=True)
    return cfg


CONFIG = load_config()


# ------------------------------------------------------------------ errors
# Error codes follow HTTP semantics so clients can branch on them.
ERRORS = {
    "INVALID_ARGUMENT": 400,
    "ACCESS_DENIED": 403,
    "NOT_FOUND": 404,
    "UNSUPPORTED_TYPE": 415,
    "TOO_LARGE": 413,
    "IO_ERROR": 500,
}


def fail(code: str, message: str):
    """Raise a tool error. The client receives isError=true and this JSON body."""
    raise ToolError(json.dumps({"code": code, "status": ERRORS[code], "message": message}))


def resolve(path: str, must_exist: bool = True) -> str:
    """Resolve a path inside one of the configured roots, refusing anything outside them."""
    if not path or "\x00" in path:
        fail("INVALID_ARGUMENT", "path is required")
    candidates = [path] if os.path.isabs(path) else [os.path.join(HERE, path)] + [os.path.join(r, path) for r in CONFIG["roots"]]
    for c in candidates:
        real = os.path.realpath(c)
        if not any(real == r or real.startswith(r + os.sep) for r in CONFIG["roots"]):
            continue
        if not must_exist or os.path.exists(real):
            return real
    if any(os.path.exists(os.path.realpath(c)) for c in candidates):
        fail("ACCESS_DENIED", f"{path} is outside the allowed roots")
    if os.path.isabs(path) or ".." in path.split(os.sep):
        fail("ACCESS_DENIED", f"{path} is outside the allowed roots")
    fail("NOT_FOUND", f"{path} does not exist")


def check_file(real: str):
    if not os.path.isfile(real):
        fail("NOT_FOUND", f"{os.path.basename(real)} is not a file")
    ext = os.path.splitext(real)[1].lower()
    if ext not in CONFIG["allowed_extensions"]:
        fail("UNSUPPORTED_TYPE", f"{ext or 'no extension'} files are not allowed")
    if os.path.getsize(real) > CONFIG["max_file_size_mb"] * 1024 * 1024:
        fail("TOO_LARGE", f"file is larger than {CONFIG['max_file_size_mb']} MB")


def rel(real: str) -> str:
    return os.path.relpath(real, HERE)


def _read(real: str) -> dict:
    check_file(real)
    if real.endswith((".md", ".json")):
        with open(real, encoding="utf-8") as f:
            content = f.read()
        return {"success": True, "content": content,
                "metadata": {"filename": os.path.basename(real), "size_bytes": os.path.getsize(real)}}
    result = fs_tools.read_file(real)
    if not result.get("success"):
        fail("IO_ERROR", result.get("error", "could not read file"))
    return result


# ------------------------------------------------------------------ server
mcp = MCPServer(
    "filesystem",
    instructions="Read, search, watch and batch-process resume files inside the configured roots.",
    version="1.0.0",
    log_level="WARNING",
)


@mcp.tool()
def read_file(path: str) -> dict:
    """Read a resume or document (.txt, .pdf, .docx, .md, .json) and return its text and metadata."""
    real = resolve(path)
    r = _read(real)
    return {"path": rel(real), "content": r["content"], "metadata": r["metadata"]}


@mcp.tool()
def list_files(directory: str, extension: str = "") -> dict:
    """List files in a directory, optionally filtered by extension such as '.pdf'."""
    real = resolve(directory)
    if not os.path.isdir(real):
        fail("INVALID_ARGUMENT", f"{directory} is not a directory")
    files = fs_tools.list_files(real, extension or None)
    if files and "error" in files[0]:
        fail("IO_ERROR", files[0]["error"])
    return {"directory": rel(real), "count": len(files), "files": sorted(files, key=lambda f: f["name"])}


@mcp.tool()
def search_in_file(path: str, keyword: str) -> dict:
    """Find a keyword (case-insensitive) in a file and return the matches with surrounding context."""
    if not keyword:
        fail("INVALID_ARGUMENT", "keyword is required")
    real = resolve(path)
    content = _read(real)["content"]
    low, k = content.lower(), keyword.lower()
    matches, i = [], low.find(k)
    while i != -1:
        matches.append(content[max(0, i - 40): i + len(keyword) + 40])
        i = low.find(k, i + len(k))
    return {"path": rel(real), "keyword": keyword, "matches_found": len(matches), "matches": matches}


@mcp.tool()
def write_file(path: str, content: str) -> dict:
    """Write text to a file inside an allowed root, creating folders as needed."""
    real = resolve(path, must_exist=False)
    ext = os.path.splitext(real)[1].lower()
    if ext not in CONFIG["allowed_extensions"]:
        fail("UNSUPPORTED_TYPE", f"{ext or 'no extension'} files are not allowed")
    r = fs_tools.write_file(real, content)
    if not r.get("success"):
        fail("IO_ERROR", r.get("error", "write failed"))
    return {"path": rel(real), "bytes_written": len(content.encode("utf-8"))}


def _snapshot(real_dir: str) -> dict:
    out = {}
    for name in os.listdir(real_dir):
        p = os.path.join(real_dir, name)
        if os.path.isfile(p) and os.path.splitext(name)[1].lower() in CONFIG["allowed_extensions"]:
            out[name] = os.path.getmtime(p)
    return out


@mcp.tool()
def watch_directory(directory: str, timeout_seconds: float = 10, since: str = "") -> dict:
    """Monitor a folder for new or updated resumes.

    Waits up to timeout_seconds and returns as soon as something changes. Pass the returned `cursor`
    back as `since` on the next call to keep watching without missing files added in between.
    """
    real = resolve(directory)
    if not os.path.isdir(real):
        fail("INVALID_ARGUMENT", f"{directory} is not a directory")
    timeout = max(0.0, min(float(timeout_seconds), CONFIG["watch_max_timeout_seconds"]))
    try:
        baseline = json.loads(since) if since else _snapshot(real)
    except ValueError:
        fail("INVALID_ARGUMENT", "since must be a cursor returned by an earlier watch_directory call")
    deadline = time.monotonic() + timeout
    while True:
        now = _snapshot(real)
        new = sorted(n for n in now if n not in baseline)
        modified = sorted(n for n in now if n in baseline and now[n] > baseline[n])
        removed = sorted(n for n in baseline if n not in now)
        if new or modified or removed or time.monotonic() >= deadline:
            return {
                "directory": rel(real), "new_files": new, "modified_files": modified, "removed_files": removed,
                "changed": bool(new or modified or removed), "cursor": json.dumps(now),
            }
        time.sleep(CONFIG["watch_poll_interval_seconds"])


@mcp.tool()
def batch_process(paths: list[str] | None = None, directory: str = "", operation: str = "read",
                  keyword: str = "", max_workers: int = 0) -> dict:
    """Process many files at once.

    operation: "read" (text + metadata), "search" (needs keyword) or "metadata" (size, type, modified time).
    Give either a list of paths or a directory. Files are processed in parallel; one failure does not stop the rest.
    """
    if operation not in {"read", "search", "metadata"}:
        fail("INVALID_ARGUMENT", "operation must be read, search or metadata")
    if operation == "search" and not keyword:
        fail("INVALID_ARGUMENT", "keyword is required for search")
    if not paths and not directory:
        fail("INVALID_ARGUMENT", "give paths or a directory")
    if directory:
        d = resolve(directory)
        paths = [os.path.join(d, n) for n in sorted(os.listdir(d)) if os.path.isfile(os.path.join(d, n))]
    if len(paths) > CONFIG["batch_max_files"]:
        fail("INVALID_ARGUMENT", f"at most {CONFIG['batch_max_files']} files per batch")

    def work(p):
        try:
            if operation == "read":
                return {"path": p, "ok": True, **{k: v for k, v in read_file(p).items() if k != "path"}, "path_rel": rel(resolve(p))}
            if operation == "search":
                return {"path": p, "ok": True, **search_in_file(p, keyword)}
            real = resolve(p)
            check_file(real)
            st = os.stat(real)
            return {"path": rel(real), "ok": True, "size_bytes": st.st_size, "extension": os.path.splitext(real)[1],
                    "modified_time": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(st.st_mtime))}
        except ToolError as e:
            return {"path": p, "ok": False, "error": json.loads(str(e))}

    started = time.perf_counter()
    workers = max_workers or CONFIG["batch_max_workers"]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(work, paths))
    for r in results:
        if "path_rel" in r:
            r["path"] = r.pop("path_rel")
    ok = sum(r["ok"] for r in results)
    return {"operation": operation, "total": len(results), "succeeded": ok, "failed": len(results) - ok,
            "seconds": round(time.perf_counter() - started, 3), "results": results}


# ------------------------------------------------------------------ resources
@mcp.resource("config://filesystem", name="config", mime_type="application/json",
              description="Active filesystem server configuration")
def config_resource() -> str:
    shown = dict(CONFIG, roots=[rel(r) for r in CONFIG["roots"]])
    return json.dumps(shown, indent=2)


@mcp.resource("resumes://index", name="resume_index", mime_type="application/json",
              description="All resumes under data/resumes with size and modified time")
def resume_index() -> str:
    return json.dumps(list_files("data/resumes"), indent=2)


@mcp.resource("resume://{filename}", name="resume", mime_type="text/plain",
              description="Text of one resume in data/resumes")
def resume_resource(filename: str) -> str:
    return read_file(os.path.join("data", "resumes", filename))["content"]


@mcp.resource("server://capabilities", name="capabilities", mime_type="application/json",
              description="What this server offers, including error codes")
def capabilities() -> str:
    return json.dumps({
        "server": "filesystem", "version": "1.0.0", "transport": "stdio (JSON-RPC 2.0)",
        "tools": ["read_file", "list_files", "search_in_file", "write_file", "watch_directory", "batch_process"],
        "resources": ["config://filesystem", "resumes://index", "resume://{filename}", "server://capabilities"],
        "error_codes": ERRORS,
    }, indent=2)


if __name__ == "__main__":
    mcp.run("stdio")
