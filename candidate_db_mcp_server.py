"""Candidate database MCP server (bonus: a second MCP server the agent uses).

A small SQLite store for recruiting decisions, so shortlists and screening outcomes survive between sessions.

Tools:     save_shortlist, record_decision, get_candidate_history, list_searches
Resources: db://schema, db://stats
Run:       python candidate_db_mcp_server.py
"""
import json
import os
import sqlite3
import time

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

HERE = os.path.dirname(os.path.abspath(__file__))


def _db_path() -> str:
    if os.getenv("CANDIDATE_DB"):
        return os.environ["CANDIDATE_DB"]
    cfg_path = os.getenv("MCP_CONFIG", os.path.join(HERE, "mcp_config.json"))
    path = "reports/candidates.db"
    if os.path.exists(cfg_path):
        path = json.load(open(cfg_path)).get("candidate_db", {}).get("path", path)
    return os.path.join(HERE, path) if not os.path.isabs(path) else path


SCHEMA = """
CREATE TABLE IF NOT EXISTS searches (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  query TEXT NOT NULL,
  requirements TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS shortlist_entries (
  search_id INTEGER NOT NULL REFERENCES searches(id),
  rank INTEGER NOT NULL,
  candidate_name TEXT NOT NULL,
  resume_path TEXT NOT NULL,
  match_score INTEGER NOT NULL,
  PRIMARY KEY (search_id, rank)
);
CREATE TABLE IF NOT EXISTS decisions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  candidate_name TEXT NOT NULL,
  resume_path TEXT,
  decision TEXT NOT NULL CHECK (decision IN ('HIRE', 'BORDERLINE', 'NO HIRE')),
  score INTEGER,
  notes TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_decisions_candidate ON decisions(candidate_name);
"""

DB_PATH = _db_path()
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)


def conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def fail(code, status, message):
    raise ToolError(json.dumps({"code": code, "status": status, "message": message}))


mcp = MCPServer("candidate-db", instructions="Store and look up shortlists and hiring decisions.", version="1.0.0", log_level="WARNING")


@mcp.tool()
def save_shortlist(query: str, requirements: dict, candidates: list[dict]) -> dict:
    """Save a ranked shortlist. Each candidate needs candidate_name, resume_path and match_score."""
    if not candidates:
        fail("INVALID_ARGUMENT", 400, "candidates is empty")
    with conn() as c:
        sid = c.execute("INSERT INTO searches (query, requirements, created_at) VALUES (?, ?, ?)",
                        (query, json.dumps(requirements), now())).lastrowid
        for i, cand in enumerate(candidates, 1):
            try:
                c.execute("INSERT INTO shortlist_entries VALUES (?, ?, ?, ?, ?)",
                          (sid, i, cand["candidate_name"], cand["resume_path"], int(cand["match_score"])))
            except KeyError as e:
                fail("INVALID_ARGUMENT", 400, f"candidate {i} is missing {e}")
    return {"search_id": sid, "saved": len(candidates)}


@mcp.tool()
def record_decision(candidate_name: str, decision: str, score: int = 0, resume_path: str = "", notes: str = "") -> dict:
    """Record a HIRE / BORDERLINE / NO HIRE decision for a candidate."""
    decision = decision.upper()
    if decision not in {"HIRE", "BORDERLINE", "NO HIRE"}:
        fail("INVALID_ARGUMENT", 400, "decision must be HIRE, BORDERLINE or NO HIRE")
    with conn() as c:
        did = c.execute("INSERT INTO decisions (candidate_name, resume_path, decision, score, notes, created_at) "
                        "VALUES (?, ?, ?, ?, ?, ?)", (candidate_name, resume_path, decision, score, notes, now())).lastrowid
    return {"decision_id": did}


@mcp.tool()
def get_candidate_history(candidate_name: str) -> dict:
    """Past shortlist appearances and decisions for a candidate."""
    with conn() as c:
        shortlists = [dict(r) for r in c.execute(
            "SELECT s.id AS search_id, s.query, e.rank, e.match_score, s.created_at FROM shortlist_entries e "
            "JOIN searches s ON s.id = e.search_id WHERE e.candidate_name = ? ORDER BY s.id DESC LIMIT 20", (candidate_name,))]
        decisions = [dict(r) for r in c.execute(
            "SELECT decision, score, notes, created_at FROM decisions WHERE candidate_name = ? ORDER BY id DESC LIMIT 20",
            (candidate_name,))]
    return {"candidate_name": candidate_name, "shortlists": shortlists, "decisions": decisions}


@mcp.tool()
def list_searches(limit: int = 10) -> dict:
    """Most recent saved searches."""
    with conn() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT s.id, substr(s.query, 1, 80) AS query, s.created_at, COUNT(e.rank) AS candidates FROM searches s "
            "LEFT JOIN shortlist_entries e ON e.search_id = s.id GROUP BY s.id ORDER BY s.id DESC LIMIT ?", (limit,))]
    return {"searches": rows}


@mcp.resource("db://schema", name="schema", mime_type="text/plain", description="SQLite schema")
def schema() -> str:
    return SCHEMA.strip()


@mcp.resource("db://stats", name="stats", mime_type="application/json", description="Row counts")
def stats() -> str:
    with conn() as c:
        return json.dumps({t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                           for t in ("searches", "shortlist_entries", "decisions")})


if __name__ == "__main__":
    mcp.run("stdio")
