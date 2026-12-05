# MCP Integration

Milestone 4 of the Backend AI track. The file system tools from Milestone 1 now run as a **Model Context Protocol server**,
and the LangGraph matching agent from Milestone 3 talks to it through an MCP client instead of calling the file tools directly.
A second MCP server (SQLite candidate database) covers the multi-MCP bonus.

This branch builds on `agentic-profile-matching`.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # optional GROQ_API_KEY
python resume_rag.py --reset      # index resumes, reading them through the MCP server (batch_process)
python chat.py                    # the agent starts both MCP servers itself
pytest -q                         # 28 tests
```

Run a server on its own: `python filesystem_mcp_server.py` (stdio). To use it from any MCP client such as Claude Desktop:

```json
{ "mcpServers": { "resume-files": { "command": "python", "args": ["/path/to/filesystem_mcp_server.py"] } } }
```

## Part A: `filesystem_mcp_server.py`

Built on the official MCP Python SDK. It speaks JSON-RPC 2.0 over stdio, and `tests/test_mcp_server.py::test_raw_json_rpc_2_0` checks the protocol with raw JSON messages.

**Tools**

| Tool | What it does |
|---|---|
| `read_file(path)` | Text and metadata for .txt, .pdf, .docx, .md, .json (Milestone 1) |
| `list_files(directory, extension)` | Files with size and modified date (Milestone 1) |
| `search_in_file(path, keyword)` | Case-insensitive matches with context (Milestone 1) |
| `write_file(path, content)` | Write inside an allowed root (Milestone 1) |
| `watch_directory(directory, timeout_seconds, since)` | **New.** Waits for new, changed or removed resumes and returns as soon as something changes. Pass the returned `cursor` as `since` to keep watching without gaps |
| `batch_process(paths \| directory, operation, keyword)` | **New.** Read, search or inspect many files in parallel. One bad file doesn't stop the batch, and each result has its own status |

**Resources** (discovered with `resources/list` and `resources/templates/list`): `config://filesystem`, `resumes://index`,
`resume://{filename}`, `server://capabilities`.

**Error handling.** Failed tools return `isError: true` with a JSON body `{code, status, message}`:

| Code | Status | When |
|---|---|---|
| `INVALID_ARGUMENT` | 400 | Bad or missing arguments |
| `ACCESS_DENIED` | 403 | Path outside the configured roots (absolute paths, `..`, symlinks) |
| `NOT_FOUND` | 404 | Missing file or folder |
| `TOO_LARGE` | 413 | Over `max_file_size_mb` |
| `UNSUPPORTED_TYPE` | 415 | Extension not allowed |
| `IO_ERROR` | 500 | Read or write failed |

Protocol-level errors such as unknown methods and invalid params use the standard JSON-RPC codes (-32601, -32602).

**Configuration.** `mcp_config.json` sets the allowed roots, extensions, size limit, batch workers and limits, and watch polling.
The `MCP_CONFIG` and `MCP_FS_ROOTS` environment variables override it.

## Part B: Agent refactoring

- `agent_tools.py` no longer imports `fs_tools`. Resume reads, report writes, directory watching and batch reads all go through `MCPHub` (`mcp_client.py`), which starts the servers listed in `mcp_servers.json` and keeps one stdio session per server.
- `matching_agent.py` keeps the same graph and conversation features as Milestone 3. All 7 earlier conversation flows still pass through MCP.
- New with MCP: "any new resumes?" calls `watch_directory` and `batch_process`, indexes what arrived, and tells you who joined the shortlist.

## Bonus: multi-MCP

`candidate_db_mcp_server.py` is a SQLite MCP server with `save_shortlist`, `record_decision`, `get_candidate_history`,
`list_searches`, and resources `db://schema` and `db://stats`. The agent saves every shortlist and screening decision there, and
"details on X" shows that candidate's earlier decisions.

## Diagrams and tests

- [docs/mcp_architecture.md](docs/mcp_architecture.md): component diagram, agent ↔ MCP sequence diagram, and the LangGraph state machine
- [tests/scenarios.md](tests/scenarios.md): the 12 test scenarios
- [docs/conversation_flows.md](docs/conversation_flows.md): recorded conversations from Milestone 3

## Demo video

Record a 5 to 6 minute walkthrough. Suggested flow: run `python filesystem_mcp_server.py` with an MCP inspector, or run
`pytest tests/test_mcp_server.py -v`, to show the tools and errors. Then run `chat.py` with a JD, drop a new resume into
`data/resumes`, ask "any new resumes?", run "screen them", and show the decisions with `get_candidate_history`.
