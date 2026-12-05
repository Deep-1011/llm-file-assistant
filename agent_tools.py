"""Tools available to the matching agent.

File access no longer imports the Milestone 1 functions directly. Every read, search, write and directory watch
goes through the filesystem MCP server, and shortlists and decisions go to the candidate-db MCP server.

- MCP filesystem server: read_file, list_files, search_in_file, write_file, watch_directory, batch_process
- MCP candidate-db server: save_shortlist, record_decision, get_candidate_history
- Milestone 2 RAG search: rag_search
- Agent tools: extract_requirements, compare_candidates, generate_interview_questions, deep_analysis, hire_decision
"""
import re

import job_matcher
import llm
from mcp_client import MCPHub, MCPToolError
from resume_rag import find_skills, get_collection

_collection = None
_hub = None


def hub() -> MCPHub:
    global _hub
    if _hub is None:
        _hub = MCPHub.from_config()
    return _hub


def set_hub(h):
    global _hub
    _hub = h


def collection():
    global _collection
    if _collection is None:
        _collection = get_collection()
    return _collection


def set_collection(c):
    global _collection
    _collection = c


# ------------------------------------------------------------------ RAG search (Milestone 2)
def rag_search(query: str, k: int = 10, requirements: dict = None, enforce_must_haves: bool = True) -> list:
    return job_matcher.match(query, k=k, enforce_must_haves=enforce_must_haves, collection=collection(),
                             requirements=requirements)["top_matches"]


# ------------------------------------------------------------------ extract_requirements
def extract_requirements(jd: str) -> dict:
    """Split a JD (or a natural-language request) into must-have vs nice-to-have requirements."""
    parsed = job_matcher.parse_job_description(jd)
    out = {
        "must_have_skills": parsed["required_skills"],
        "nice_to_have_skills": parsed["nice_to_have"],
        "min_years": parsed["min_years"],
        "must_haves": parsed["must_haves"],
        "role": _guess_role(jd),
    }
    refined = llm.chat(
        "From this job description, return JSON with keys must_have_skills (list), nice_to_have_skills (list), "
        "min_years (int), role (string). Use canonical skill names.\n\n" + jd, json_mode=True)
    if isinstance(refined, dict):
        known = set(find_skills(" ".join(map(str, refined.get("must_have_skills", []) + refined.get("nice_to_have_skills", [])))))
        out["must_have_skills"] = sorted(set(out["must_have_skills"]) | (known & set(find_skills(" ".join(map(str, refined.get("must_have_skills", [])))))))
        if isinstance(refined.get("min_years"), int) and refined["min_years"] > out["min_years"]:
            out["min_years"] = refined["min_years"]
        out["role"] = refined.get("role") or out["role"]
    return out


def _guess_role(text: str) -> str:
    first = text.strip().splitlines()[0] if text.strip() else ""
    return first[:80] if len(text.splitlines()) > 1 else "Custom search"


def to_matcher_requirements(req: dict) -> dict:
    """Convert agent requirements into the job_matcher format."""
    must_haves = [dict(m) for m in req.get("must_haves", [])]
    for skill in req.get("hard_skills", []):
        must_haves.append({"min_years": 0, "skill": skill, "text": f"{skill} (required by you)"})
    if req.get("min_years") and not any(m["min_years"] >= req["min_years"] for m in must_haves):
        must_haves.append({"min_years": req["min_years"], "skill": None, "text": f"{req['min_years']}+ years"})
    return {
        "required_skills": req.get("must_have_skills", []),
        "nice_to_have": req.get("nice_to_have_skills", []),
        "must_haves": must_haves,
        "min_years": req.get("min_years", 0),
    }


# ------------------------------------------------------------------ compare_candidates
def _resume_text(path: str) -> str:
    try:
        return hub().call("filesystem", "read_file", {"path": path})["content"]
    except MCPToolError as e:
        print(f"[mcp] {e}")
        return ""


def compare_candidates(candidates: list, requirements: dict) -> dict:
    """Head-to-head comparison of 2+ shortlisted candidates (dicts from rag_search)."""
    must = set(requirements.get("must_have_skills", []))
    rows = []
    for c in candidates:
        skills = set(c["matched_skills"])
        rows.append({
            "candidate": c["candidate_name"],
            "match_score": c["match_score"],
            "experience_years": c["experience_years"],
            "must_have_coverage": f"{len(skills & must)}/{len(must)}" if must else "n/a",
            "missing": sorted(must - skills),
            "extra_relevant": sorted(skills - must),
        })
    best = max(rows, key=lambda r: (r["match_score"], r["experience_years"]))
    summary = llm.chat("Compare these candidates for the role in 3 sentences and pick one:\n" + str(rows))
    if not summary:
        others = [r for r in rows if r is not best]
        summary = (f"{best['candidate']} leads with a score of {best['match_score']} and {best['experience_years']:.0f} years. "
                   + " ".join(f"{r['candidate']} scores {r['match_score']}"
                              + (f" and is missing {', '.join(r['missing'])}" if r["missing"] else "") + "." for r in others))
    return {"table": rows, "recommendation": best["candidate"], "summary": summary}


# ------------------------------------------------------------------ generate_interview_questions
QUESTION_BANK = {
    "Python": "Walk me through how you would profile and speed up a slow Python API endpoint.",
    "Django": "How do you avoid N+1 queries in the Django ORM?",
    "FastAPI": "How does FastAPI use type hints for validation, and how do you handle async database access?",
    "PostgreSQL": "How would you find and fix a slow PostgreSQL query in production?",
    "Redis": "When would you use Redis as a cache versus a queue, and how do you handle cache invalidation?",
    "React": "Explain how React decides when to re-render, and how you would prevent unnecessary renders.",
    "TypeScript": "How do generics and discriminated unions help you model API responses in TypeScript?",
    "Redux": "When is Redux the wrong choice for state management?",
    "Machine Learning": "How do you detect and handle data leakage when training a model?",
    "PyTorch": "Describe how you would debug a PyTorch model whose loss does not decrease.",
    "NLP": "How would you build a classifier for short, noisy text with little labelled data?",
    "Apache Spark": "What causes data skew in Spark joins and how do you fix it?",
    "Airflow": "How do you make Airflow tasks idempotent and safe to retry?",
    "SQL": "Write a query to find each customer's most recent order. How would you index for it?",
    "Kubernetes": "A pod is in CrashLoopBackOff. How do you debug it?",
    "Terraform": "How do you manage Terraform state safely across a team?",
    "AWS": "Design a highly available setup on AWS for a stateless web service.",
    "Java": "Explain how the JVM garbage collector affects latency in a high-throughput service.",
    "Spring Boot": "How do you handle distributed transactions across Spring Boot microservices?",
    "Microservices": "How do you keep data consistent between microservices without a shared database?",
    "Docker": "How do you keep Docker images small and secure?",
}


def generate_interview_questions(candidate: dict, requirements: dict) -> list:
    """Screening questions focused on the candidate's matched skills and their gaps."""
    text = _resume_text(candidate["resume_path"])
    generated = llm.chat(
        f"Write 5 screening interview questions as a JSON object {{\"questions\": [...]}} for this candidate. "
        f"Probe their claimed skills and the gaps {candidate.get('missing_skills', [])}.\n\nResume:\n{text[:4000]}",
        json_mode=True)
    if isinstance(generated, dict) and generated.get("questions"):
        return generated["questions"][:5]
    questions = [QUESTION_BANK[s] for s in candidate["matched_skills"] if s in QUESTION_BANK][:3]
    bullet = re.search(r"^- (.+)$", text, re.MULTILINE)
    if bullet:
        questions.append(f"Your resume says: \"{bullet.group(1)}\". What was your exact role, and what would you do differently?")
    for gap in candidate.get("missing_skills", [])[:1]:
        questions.append(f"This role needs {gap}. What exposure have you had to it, and how would you ramp up?")
    questions.append(f"Tell me about the hardest production issue you handled in your {candidate['experience_years']:.0f} years.")
    return questions[:5]


# ------------------------------------------------------------------ deep analysis and decisions
def deep_analysis(candidate: dict, requirements: dict) -> dict:
    """Round 2: strengths, gaps and evidence from the full resume."""
    text = _resume_text(candidate["resume_path"])
    achievements = re.findall(r"^- (.*\d+.*)$", text, re.MULTILINE)[:3]
    must = set(requirements.get("must_have_skills", []))
    nice = set(requirements.get("nice_to_have_skills", []))
    skills = set(candidate["matched_skills"])
    strengths = [f"Has must-have skills: {', '.join(sorted(skills & must))}"] if skills & must else []
    if skills & nice:
        strengths.append(f"Bonus skills: {', '.join(sorted(skills & nice))}")
    if achievements:
        strengths.append("Quantified impact: " + "; ".join(achievements[:2]))
    if re.search(r"Senior", text):
        strengths.append("Has held a senior title")
    gaps = [f"Missing {s}" for s in sorted(must - skills)]
    need = requirements.get("min_years", 0)
    if need and candidate["experience_years"] < need:
        gaps.append(f"{candidate['experience_years']:.0f} years of experience against {need}+ required")
    analysis = {"candidate": candidate["candidate_name"], "strengths": strengths, "gaps": gaps,
                "evidence": achievements, "match_score": candidate["match_score"]}
    llm_note = llm.chat(f"In two sentences, assess this candidate for the role. Requirements: {requirements}. "
                        f"Resume:\n{text[:3500]}")
    if llm_note:
        analysis["assessment"] = llm_note
    return analysis


def hire_decision(analysis: dict) -> dict:
    """Round 3: hire / borderline / no-hire with suggestions for borderline candidates."""
    score, gaps = analysis["match_score"], analysis["gaps"]
    if score >= 80 and not gaps:
        decision = "HIRE"
    elif score >= 65 and len(gaps) <= 1:
        decision = "BORDERLINE"
    else:
        decision = "NO HIRE"
    suggestions = []
    if decision == "BORDERLINE":
        for g in gaps:
            if g.startswith("Missing "):
                suggestions.append(f"Verify {g[8:]} in a technical round, or plan a 4 to 6 week ramp-up on it.")
            else:
                suggestions.append("Consider for a mid-level opening, or pair with a senior mentor for the first quarter.")
        if not suggestions:
            suggestions.append("Run a take-home exercise to confirm depth before deciding.")
    return {"candidate": analysis["candidate"], "decision": decision, "score": score, "suggestions": suggestions}


def save_report(markdown: str, path: str = "reports/latest_report.md") -> dict:
    return hub().call("filesystem", "write_file", {"path": path, "content": markdown})


# ------------------------------------------------------------------ candidate-db MCP server (bonus)
def save_shortlist(query: str, requirements: dict, candidates: list):
    if not candidates or not hub().has("candidate_db"):
        return None
    slim = [{k: c[k] for k in ("candidate_name", "resume_path", "match_score")} for c in candidates]
    return hub().call("candidate_db", "save_shortlist", {"query": query[:500], "requirements": requirements, "candidates": slim})


def record_decisions(decisions: list, candidates: list):
    if not hub().has("candidate_db"):
        return
    paths = {c["candidate_name"]: c["resume_path"] for c in candidates}
    for d in decisions:
        hub().call("candidate_db", "record_decision", {
            "candidate_name": d["candidate"], "decision": d["decision"], "score": d["score"],
            "resume_path": paths.get(d["candidate"], ""), "notes": " ".join(d["suggestions"])})


def candidate_history(name: str) -> dict:
    if not hub().has("candidate_db"):
        return {}
    return hub().call("candidate_db", "get_candidate_history", {"candidate_name": name})


# ------------------------------------------------------------------ new resumes (watch_directory + batch_process)
def check_new_resumes(directory: str = "data/resumes", timeout_seconds: float = 2, cursor: str = "") -> dict:
    """Ask the filesystem server for resumes added since `cursor`, and index them into the vector store."""
    from resume_rag import index_resume
    change = hub().call("filesystem", "watch_directory",
                        {"directory": directory, "timeout_seconds": timeout_seconds, "since": cursor})
    files = change["new_files"] + change["modified_files"]
    indexed = []
    if files:
        batch = hub().call("filesystem", "batch_process",
                           {"paths": [f"{directory}/{f}" for f in files], "operation": "read"})
        for r in batch["results"]:
            if r["ok"]:
                index_resume(collection(), {"path": r["path"], "filename": r["metadata"]["filename"], "content": r["content"]})
                indexed.append(r["metadata"]["filename"])
    return {"indexed": indexed, "removed": change["removed_files"], "cursor": change["cursor"]}
