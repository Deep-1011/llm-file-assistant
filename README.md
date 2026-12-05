# Agentic Profile Matching

Milestone 3 of the Backend AI track. A LangGraph agent that understands a job description, searches resumes with the
Milestone 2 RAG pipeline, ranks candidates, writes a report, and then keeps talking with the recruiter. The recruiter
can refine requirements, compare candidates, ask why someone ranked higher, get interview questions, and run a
three-round screening.

This branch builds on `rag-profile-matching`: `fs_tools.py` (Milestone 1), `resume_rag.py` and `job_matcher.py` (Milestone 2) are reused as tools.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # optional GROQ_API_KEY for LLM-written answers
python scripts/generate_dataset.py   # 102 resumes, 6 job descriptions (already committed)
python resume_rag.py --reset         # build the vector index
python chat.py                       # chat, or: python chat.py data/job_descriptions/jd_react_frontend.txt
pytest -q                            # 14 tests, including 7 conversation flows
```

Everything works without an API key: intent detection, comparisons, questions and decisions fall back to rules.
With `GROQ_API_KEY`, the agent uses the LLM to refine requirement extraction, write comparisons and assessments, generate interview questions, and classify messages the rules don't recognise.

## Part A: Agent architecture (`matching_agent.py`)

```
START → parse_jd → extract_requirements → search_resumes → rank_candidates → generate_report → human_feedback ⟲ → END
```

`human_feedback` pauses the graph with LangGraph's `interrupt()`. Each user message resumes it, and the message is classified
into a route: refine (back to `extract_requirements`), new search (back to `parse_jd`), `compare`, `explain`, `questions`,
`screen`, `details`, `help`, or exit. Conversation state is kept per thread by an `InMemorySaver` checkpointer.
See [docs/state_machine.md](docs/state_machine.md) for the full diagram and the state fields.

**State:** conversation history, the current query, requirements (must-have vs nice-to-have, minimum years, hard filters),
the ranked shortlist with reasoning, the previous ranking, ranking changes, the latest report, and screening results.

**Tools** (`agent_tools.py`):

| Tool | Source |
|---|---|
| `read_file`, `list_files`, `search_in_file`, `write_file` | Milestone 1 |
| `rag_search` | Milestone 2 hybrid search |
| `extract_requirements(jd)` | Must-have vs nice-to-have skills and minimum years |
| `compare_candidates(candidates)` | Head-to-head table and recommendation |
| `generate_interview_questions(candidate)` | Questions on their skills, a claim from their resume, and their gaps |
| `deep_analysis`, `hire_decision` | Screening rounds 2 and 3 |

## Part B: Interactive features

- **Natural language:** "Find me candidates with React and 3+ years experience", "Compare the top 3 matches side by side", "Why did Aarav rank higher than Priya?"
- **Iterative refinement:** "also require Kafka", "make it 7+ years", "drop Redis", "nice to have AWS". Skills you add become hard filters. The agent re-ranks and lists what changed, for example "Kavya Gupta dropped out (missing Kafka)" or "Vikram Patel dropped out (only 6 years against 7+)".

## Part C: Advanced capabilities

- **Multi-round screening** ("screen them"): round 1 takes the top 10 of all 102 resumes, round 2 analyses each in depth (strengths, gaps, quantified achievements), and round 3 gives HIRE / BORDERLINE / NO HIRE.
- **Explainability:** "details on #2" shows strengths, gaps and a decision. Borderline candidates get improvement suggestions, such as verifying a missing skill in a technical round. Reports are saved to `reports/`.

## Test scenarios

`tests/test_agent.py` runs 7 conversation flows: natural-language search, comparing the top 3, explaining a ranking,
refining and re-ranking, interview questions with details, multi-round screening, and switching searches then exiting.
[docs/conversation_flows.md](docs/conversation_flows.md) has 5 full recorded transcripts.

## Demo video

Record a 5 to 6 minute walkthrough. Suggested flow: start `chat.py` with the Python JD, compare the top 3, ask why #1 beat #5,
add Kafka, raise the years, run the screening, and open `docs/state_machine.md` to show the graph.
