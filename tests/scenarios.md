# MCP test scenarios

| # | Scenario | Test |
|---|---|---|
| 1 | Discover tools, resources and resource templates on both servers | `test_mcp_server.py::test_discovery` |
| 2 | Milestone 1 tools (list, read, search) work over MCP and match the `resume://` resource | `test_milestone1_tools_over_mcp` |
| 3 | Write then read back through MCP | `test_write_file_roundtrip` |
| 4 | Error codes: 403 outside roots (absolute and `..`), 404 missing file, 415 blocked type | `test_error_codes`, `test_unsupported_type` |
| 5 | `batch_process` over 100+ resumes, and partial failure in a mixed batch | `test_batch_process` |
| 6 | `watch_directory` returns as soon as a resume is added, then reports its removal | `test_watch_directory_detects_new_resume` |
| 7 | Candidate DB: save shortlist, record decision, history, invalid decision → 400 | `test_candidate_db` |
| 8 | Raw JSON-RPC 2.0 over stdio: initialize, tools/list, tools/call, unknown method → -32601 | `test_raw_json_rpc_2_0` |
| 9 | Agent has no direct file access | `test_agent.py::test_agent_has_no_direct_file_access` |
| 10 | Agent conversation flows (search, compare, explain, refine, questions, screening, new search) through MCP | `test_agent.py::test_flow1..7` |
| 11 | A new resume arrives mid-conversation and joins the shortlist | `test_flow8_new_resume_arrives_mid_conversation` |
| 12 | Screening decisions are stored in the candidate-db server | `test_flow6_multi_round_screening` |
