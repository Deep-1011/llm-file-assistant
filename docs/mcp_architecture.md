# Agent ↔ MCP architecture

## Components

```mermaid
flowchart LR
  user([Recruiter]) <--> chat[chat.py CLI]
  chat <--> agent[LangGraph agent\nmatching_agent.py]
  agent --> tools[agent_tools.py]
  tools --> rag[RAG search\njob_matcher + ChromaDB]
  tools --> hub[MCPHub\nmcp_client.py]
  hub <-- "JSON-RPC 2.0 / stdio" --> fs[filesystem_mcp_server.py]
  hub <-- "JSON-RPC 2.0 / stdio" --> db[candidate_db_mcp_server.py]
  fs --> files[(data/resumes\nreports)]
  db --> sqlite[(SQLite\ncandidates.db)]
  indexer[resume_rag.py] --> hub
  indexer --> rag
```

The agent never opens files itself. `agent_tools.py` has no `fs_tools` import (a test checks this). Every read, write,
search, directory watch and batch job is a `tools/call` to the filesystem server, and shortlists and decisions go to the candidate-db server.

## Agent workflow with MCP calls

```mermaid
sequenceDiagram
  autonumber
  participant U as Recruiter
  participant A as LangGraph agent
  participant FS as Filesystem MCP
  participant DB as Candidate-DB MCP
  participant V as ChromaDB
  Note over A,FS: startup: initialize → tools/list → resources/list
  U->>A: job description
  A->>FS: watch_directory(timeout 0) → cursor
  A->>A: parse_jd → extract_requirements
  A->>V: search_resumes (hybrid RAG)
  A->>A: rank_candidates
  A->>FS: write_file(reports/latest_report.md)
  A->>DB: save_shortlist
  A-->>U: shortlist (interrupt: human_feedback)
  U->>A: "compare the top 3" / "why did X rank higher?"
  A->>FS: read_file(resume) for evidence
  A-->>U: answer
  U->>A: "any new resumes?"
  A->>FS: watch_directory(since=cursor)
  FS-->>A: new_files
  A->>FS: batch_process(read, new files)
  A->>V: index new resumes, re-run search
  A-->>U: who joined the shortlist
  U->>A: "screen them"
  A->>FS: read_file × 10 (deep analysis)
  A->>FS: write_file(reports/screening_report.md)
  A->>DB: record_decision × 10
  A-->>U: HIRE / BORDERLINE / NO HIRE
```

## Indexing through MCP

`python resume_rag.py --reset` reads all resumes with one `batch_process(directory="data/resumes", operation="read")`
call, which reads files in parallel on the server. `python resume_rag.py --watch` loops on `watch_directory` and indexes new resumes as they arrive.

## LangGraph state machine

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	parse_jd(parse_jd)
	extract_requirements(extract_requirements)
	search_resumes(search_resumes)
	rank_candidates(rank_candidates)
	generate_report(generate_report)
	human_feedback(human_feedback)
	compare(compare)
	explain(explain)
	questions(questions)
	screen(screen)
	details(details)
	help(help)
	refresh(refresh)
	__end__([<p>__end__</p>]):::last
	__start__ --> parse_jd;
	compare --> human_feedback;
	details --> human_feedback;
	explain --> human_feedback;
	extract_requirements --> search_resumes;
	generate_report --> human_feedback;
	help --> human_feedback;
	human_feedback -.-> __end__;
	human_feedback -.-> compare;
	human_feedback -.-> details;
	human_feedback -.-> explain;
	human_feedback -.-> extract_requirements;
	human_feedback -.-> help;
	human_feedback -.-> parse_jd;
	human_feedback -.-> questions;
	human_feedback -.-> refresh;
	human_feedback -.-> screen;
	parse_jd --> extract_requirements;
	questions --> human_feedback;
	rank_candidates --> generate_report;
	refresh --> human_feedback;
	screen --> human_feedback;
	search_resumes --> rank_candidates;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc

```
