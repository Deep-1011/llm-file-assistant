"""Tests for the filesystem and candidate-db MCP servers, through a real stdio MCP client."""
import json
import os
import subprocess
import sys
import threading
import time

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from mcp_client import MCPHub, MCPToolError  # noqa: E402


@pytest.fixture(scope="module")
def hub(tmp_path_factory):
    db = tmp_path_factory.mktemp("db") / "test.db"
    h = MCPHub.from_config(env={"CANDIDATE_DB": str(db)})
    yield h
    h.close()


def test_discovery(hub):
    d = hub.describe()
    assert set(d["filesystem"]["tools"]) == {"read_file", "list_files", "search_in_file", "write_file",
                                             "watch_directory", "batch_process"}
    assert "resume://{filename}" in d["filesystem"]["templates"]
    assert {"config://filesystem", "resumes://index", "server://capabilities"} <= set(d["filesystem"]["resources"])
    caps = json.loads(hub.read_resource("filesystem", "server://capabilities"))
    assert caps["error_codes"]["NOT_FOUND"] == 404


def test_milestone1_tools_over_mcp(hub):
    listing = hub.call("filesystem", "list_files", {"directory": "data/resumes", "extension": ".txt"})
    assert listing["count"] >= 100
    name = listing["files"][0]["name"]
    doc = hub.call("filesystem", "read_file", {"path": f"data/resumes/{name}"})
    assert "EXPERIENCE" in doc["content"] and doc["metadata"]["filename"] == name
    found = hub.call("filesystem", "search_in_file", {"path": f"data/resumes/{name}", "keyword": "education"})
    assert found["matches_found"] >= 1
    assert hub.read_resource("filesystem", f"resume://{name}") == doc["content"]


def test_write_file_roundtrip(hub):
    hub.call("filesystem", "write_file", {"path": "reports/test_note.md", "content": "hello"})
    assert hub.call("filesystem", "read_file", {"path": "reports/test_note.md"})["content"] == "hello"
    os.remove(os.path.join(ROOT, "reports/test_note.md"))


@pytest.mark.parametrize("args,code,status", [
    ({"path": "/etc/passwd"}, "ACCESS_DENIED", 403),
    ({"path": "../../etc/passwd"}, "ACCESS_DENIED", 403),
    ({"path": "data/resumes/nobody.txt"}, "NOT_FOUND", 404),
    ({"path": "data/ground_truth.json/x"}, "NOT_FOUND", 404),
])
def test_error_codes(hub, args, code, status):
    with pytest.raises(MCPToolError) as e:
        hub.call("filesystem", "read_file", args)
    assert (e.value.code, e.value.status) == (code, status)


def test_unsupported_type(hub):
    with pytest.raises(MCPToolError) as e:
        hub.call("filesystem", "write_file", {"path": "reports/evil.sh", "content": "x"})
    assert e.value.status == 415


def test_batch_process(hub):
    r = hub.call("filesystem", "batch_process", {"directory": "data/resumes", "operation": "search", "keyword": "Kubernetes"})
    assert r["total"] >= 100 and r["failed"] == 0
    assert any(x["matches_found"] for x in r["results"])
    mixed = hub.call("filesystem", "batch_process", {"paths": ["data/ground_truth.json", "data/missing.txt"], "operation": "metadata"})
    assert mixed["succeeded"] == 1 and mixed["failed"] == 1
    assert mixed["results"][1]["error"]["code"] == "NOT_FOUND"


def test_watch_directory_detects_new_resume(hub, tmp_path):
    first = hub.call("filesystem", "watch_directory", {"directory": "data/resumes", "timeout_seconds": 0})
    assert first["changed"] is False
    target = os.path.join(ROOT, "data/resumes/zz_watch_test.txt")

    def add_later():
        time.sleep(1.5)
        with open(target, "w") as f:
            f.write("Test Person\nEngineer\n\nSKILLS\nPython\n")
    threading.Thread(target=add_later).start()
    try:
        t0 = time.time()
        r = hub.call("filesystem", "watch_directory", {"directory": "data/resumes", "timeout_seconds": 10, "since": first["cursor"]})
        assert r["new_files"] == ["zz_watch_test.txt"] and time.time() - t0 < 8
    finally:
        os.remove(target)
    gone = hub.call("filesystem", "watch_directory", {"directory": "data/resumes", "timeout_seconds": 0, "since": r["cursor"]})
    assert gone["removed_files"] == ["zz_watch_test.txt"]


def test_candidate_db(hub):
    s = hub.call("candidate_db", "save_shortlist", {"query": "Java dev", "requirements": {"min_years": 3},
                 "candidates": [{"candidate_name": "Ada", "resume_path": "data/resumes/ada.txt", "match_score": 91}]})
    hub.call("candidate_db", "record_decision", {"candidate_name": "Ada", "decision": "hire", "score": 91})
    h = hub.call("candidate_db", "get_candidate_history", {"candidate_name": "Ada"})
    assert h["shortlists"][0]["search_id"] == s["search_id"] and h["decisions"][0]["decision"] == "HIRE"
    with pytest.raises(MCPToolError) as e:
        hub.call("candidate_db", "record_decision", {"candidate_name": "Ada", "decision": "maybe"})
    assert e.value.status == 400


def test_raw_json_rpc_2_0():
    """Speak JSON-RPC 2.0 directly over stdio, without the SDK client."""
    p = subprocess.Popen([sys.executable, "filesystem_mcp_server.py"], cwd=ROOT, stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)

    def send(msg):
        p.stdin.write(json.dumps(msg) + "\n")
        p.stdin.flush()

    def recv():
        return json.loads(p.stdout.readline())

    try:
        send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "raw-test", "version": "1"}}})
        init = recv()
        assert init["jsonrpc"] == "2.0" and init["id"] == 1 and init["result"]["serverInfo"]["name"] == "filesystem"
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tools = recv()
        assert tools["id"] == 2 and "batch_process" in {t["name"] for t in tools["result"]["tools"]}
        send({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
              "params": {"name": "list_files", "arguments": {"directory": "data/job_descriptions"}}})
        call = recv()
        assert call["id"] == 3 and call["result"]["isError"] is False
        send({"jsonrpc": "2.0", "id": 4, "method": "no/such/method"})
        err = recv()
        assert err["id"] == 4 and err["error"]["code"] == -32601   # JSON-RPC "method not found"
    finally:
        p.kill()
