# Agent state machine

Generated from the compiled LangGraph with `python matching_agent.py`.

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
## State

| Field | Purpose |
|---|---|
| `messages` | Full conversation history (appended every turn) |
| `query` | The job description or natural-language request being worked on |
| `requirements` | Must-have skills, nice-to-have skills, minimum years, hard filters added by the user |
| `candidates` | Current ranked shortlist with scores, matched and missing skills, excerpts and reasoning |
| `previous_ranking` | The shortlist before a refinement, used to explain what changed |
| `ranking_changes` | Human-readable list of who dropped out, joined, or moved |
| `report` | Latest markdown report (also saved to `reports/latest_report.md`) |
| `screening` | Results of the three screening rounds |
| `intent` | The parsed user message that decides the next node |
| `watch_cursor` | Folder snapshot from `watch_directory`, so "any new resumes?" only finds files added since |
