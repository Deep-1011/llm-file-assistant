"""Agentic profile matching with LangGraph.

Graph:
    START -> parse_jd -> extract_requirements -> search_resumes -> rank_candidates -> generate_report
          -> human_feedback --(refine)--> extract_requirements
                            --(new search)--> parse_jd
                            --(compare / explain / questions / screen / details)--> tool node -> human_feedback
                            --(exit)--> END

human_feedback pauses the graph with interrupt(); the chat UI resumes it with the user's next message.
"""
import operator
import re
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

import agent_tools as tools
import llm
from resume_rag import find_skills


class AgentState(TypedDict, total=False):
    messages: Annotated[list, operator.add]   # conversation history [{"role", "content"}]
    query: str                                # the JD or natural-language request being worked on
    requirements: dict                        # must-have / nice-to-have understanding of the job
    candidates: list                          # current ranked shortlist with scores and reasoning
    previous_ranking: list                    # names in the previous ranking, to explain changes
    ranking_changes: list
    report: str
    response: str                             # what the agent says back this turn
    intent: dict                              # parsed user feedback
    screening: dict                           # multi-round screening results
    watch_cursor: str                         # filesystem MCP watch_directory cursor


SHORTLIST_SIZE = 10
MIN_SCORE = 40  # weaker matches are left off the shortlist


# ------------------------------------------------------------------ nodes: main pipeline
def parse_jd(state: AgentState) -> dict:
    query = state["query"].strip()
    update = {"messages": [{"role": "user", "content": query}], "previous_ranking": [], "screening": {}}
    if not state.get("watch_cursor"):
        # Remember the folder state now, so "any new resumes?" later finds only files added after this point.
        update["watch_cursor"] = tools.check_new_resumes(timeout_seconds=0)["cursor"]
    return update


def extract_requirements(state: AgentState) -> dict:
    intent = state.get("intent") or {}
    if intent.get("type") == "refine" and state.get("requirements"):
        req = _apply_refinement(dict(state["requirements"]), intent["text"])
        prev = [{"name": c["candidate_name"], "skills": c["matched_skills"] + c.get("missing_skills", []),
                 "matched": c["matched_skills"], "years": c["experience_years"]} for c in state.get("candidates", [])]
        return {"requirements": req, "previous_ranking": prev, "intent": {}}
    return {"requirements": tools.extract_requirements(state["query"]), "intent": {}}


def search_resumes(state: AgentState) -> dict:
    req = tools.to_matcher_requirements(state["requirements"])
    results = tools.rag_search(state["query"], k=SHORTLIST_SIZE, requirements=req)
    return {"candidates": [r for r in results if r["match_score"] >= MIN_SCORE]}


def rank_candidates(state: AgentState) -> dict:
    ranked = sorted(state["candidates"], key=lambda c: (c["match_score"], c["experience_years"]), reverse=True)
    for i, c in enumerate(ranked, 1):
        c["rank"] = i
    changes = _ranking_changes(state.get("previous_ranking", []), ranked, state["requirements"])
    return {"candidates": ranked, "ranking_changes": changes}


def generate_report(state: AgentState) -> dict:
    req, cands = state["requirements"], state["candidates"]
    lines = [f"## Shortlist for: {req.get('role', 'this role')}",
             f"Must-have: {', '.join(req['must_have_skills']) or 'none'} | Nice-to-have: "
             f"{', '.join(req['nice_to_have_skills']) or 'none'} | Min years: {req.get('min_years', 0)}", ""]
    if not cands:
        lines.append("No candidates meet all the must-haves. Try relaxing a requirement, for example fewer years.")
    for c in cands:
        lines.append(f"{c['rank']}. **{c['candidate_name']}** ({c['match_score']}/100, {c['experience_years']:.0f} yrs): "
                     f"{', '.join(c['matched_skills'][:6])}"
                     + (f" | missing {', '.join(c['missing_skills'])}" if c.get("missing_skills") else ""))
    if state.get("ranking_changes"):
        lines += ["", "**What changed:**"] + [f"- {x}" for x in state["ranking_changes"]]
    report = "\n".join(lines)
    tools.save_report(report)
    tools.save_shortlist(state["query"], req, cands)
    return {"report": report, "response": report, "messages": [{"role": "assistant", "content": report}]}


# ------------------------------------------------------------------ human feedback loop
def human_feedback(state: AgentState) -> Command:
    user_text = interrupt({"response": state.get("response", "")})
    intent = classify(user_text, state)
    msg = [{"role": "user", "content": user_text}]
    route = {
        "exit": END, "refine": "extract_requirements", "new_search": "parse_jd", "compare": "compare",
        "explain": "explain", "questions": "questions", "screen": "screen", "details": "details", "help": "help",
        "refresh": "refresh",
    }[intent["type"]]
    update = {"intent": intent, "messages": msg}
    if intent["type"] == "new_search":
        update["query"] = intent["text"]
    if intent["type"] == "exit":
        update["response"] = "Session ended. The latest report is saved in reports/latest_report.md."
    return Command(goto=route, update=update)


HELP = ("You can ask me to: find candidates (\"Find me candidates with React and 3+ years experience\"), "
        "refine (\"also require Kafka\", \"make it 6+ years\", \"drop Redis\"), compare (\"compare the top 3\"), "
        "explain (\"why did Aarav rank higher than Priya?\"), get interview questions (\"questions for #1\"), "
        "run multi-round screening (\"screen them\"), show strengths and gaps (\"details on Priya\"), "
        "check for new resumes (\"any new resumes?\"), or say \"exit\".")


def classify(text: str, state: AgentState) -> dict:
    t = text.lower().strip()
    names = _mentioned(text, state.get("candidates", []))
    if t in {"exit", "quit", "bye", "done", "q"}:
        return {"type": "exit", "text": text}
    if "new resume" in t or "refresh" in t or "new applicant" in t:
        return {"type": "refresh", "text": text}
    if "compare" in t or "side by side" in t or " vs " in t:
        n = re.search(r"top\s*(\d+)", t)
        return {"type": "compare", "text": text, "names": names, "top": int(n.group(1)) if n else 3}
    if t.startswith("why") or "rank higher" in t or "ranked higher" in t or "rank above" in t:
        return {"type": "explain", "text": text, "names": names}
    if "question" in t:
        return {"type": "questions", "text": text, "names": names}
    if any(w in t for w in ("screen", "hire", "round", "shortlist final", "recommend")):
        return {"type": "screen", "text": text}
    if any(w in t for w in ("strength", "gap", "detail", "tell me about", "report on", "improve")):
        return {"type": "details", "text": text, "names": names}
    if re.search(r"\b(find|search|show me|look for|get me)\b", t) and "candidate" in t:
        return {"type": "new_search", "text": text}
    if re.search(r"\b(also|add|require|must|remove|drop|without|instead|at least|nice to have|years?|don'?t need)\b", t):
        return {"type": "refine", "text": text}
    guess = llm.chat("Classify the recruiter's message into one of: refine, new_search, compare, explain, questions, "
                     f"screen, details, exit, help. Reply as JSON {{\"type\": ...}}.\nMessage: {text}", json_mode=True)
    if isinstance(guess, dict) and guess.get("type") in {"refine", "new_search", "compare", "explain", "questions",
                                                          "screen", "details", "exit", "help"}:
        return {"type": guess["type"], "text": text, "names": names, "top": 3}
    return {"type": "help", "text": text}


# ------------------------------------------------------------------ tool nodes
def compare(state: AgentState) -> dict:
    intent, cands = state["intent"], state["candidates"]
    chosen = intent.get("names") if len(intent.get("names", [])) >= 2 else cands[: intent.get("top", 3)]
    if len(chosen) < 2:
        return _say("I need at least two candidates in the shortlist to compare.")
    result = tools.compare_candidates(chosen, state["requirements"])
    lines = ["| Candidate | Score | Years | Must-haves | Missing |", "|---|---|---|---|---|"]
    lines += [f"| {r['candidate']} | {r['match_score']} | {r['experience_years']:.0f} | {r['must_have_coverage']} | "
              f"{', '.join(r['missing']) or '-'} |" for r in result["table"]]
    return _say("\n".join(lines) + f"\n\n{result['summary']}\n\nRecommendation: **{result['recommendation']}**")


def explain(state: AgentState) -> dict:
    names = state["intent"].get("names", [])
    cands = state["candidates"]
    if len(names) < 2:
        if len(cands) < 2:
            return _say("There aren't two candidates in the shortlist to compare.")
        names = cands[:2]
    a, b = sorted(names[:2], key=lambda c: c["rank"])
    ba, bb = a.get("_score_breakdown", {}), b.get("_score_breakdown", {})
    reasons = []
    for key, label in (("required_coverage", "must-have skill coverage"), ("semantic", "semantic similarity to the job"),
                       ("nice_coverage", "nice-to-have coverage")):
        diff = ba.get(key, 0) - bb.get(key, 0)
        if diff >= 0.01:
            reasons.append(f"higher {label} ({ba[key]:.0%} vs {bb[key]:.0%})")
        elif diff > 0:
            reasons.append(f"very slightly higher {label} ({ba[key]:.3f} vs {bb[key]:.3f})")
    extra = sorted(set(a["matched_skills"]) - set(b["matched_skills"]))
    if extra:
        reasons.append(f"skills {b['candidate_name']} lacks: {', '.join(extra)}")
    if a["experience_years"] > b["experience_years"]:
        reasons.append(f"more experience ({a['experience_years']:.0f} vs {b['experience_years']:.0f} years)")
    if not reasons:
        reasons.append("the scores are tied, so the tie is broken by experience and then retrieval order")
    return _say(f"{a['candidate_name']} (#{a['rank']}, {a['match_score']}) ranks above {b['candidate_name']} "
                f"(#{b['rank']}, {b['match_score']}) because of " + "; ".join(reasons) + ".")


def questions(state: AgentState) -> dict:
    target = _target(state)
    if not target:
        return _say("Which candidate? Name them or say \"#1\".")
    qs = tools.generate_interview_questions(target, state["requirements"])
    return _say(f"Screening questions for {target['candidate_name']}:\n" + "\n".join(f"{i}. {q}" for i, q in enumerate(qs, 1)))


def screen(state: AgentState) -> dict:
    """Multi-round screening: top 10 from the full pool, deep analysis, then hire / no-hire."""
    req = tools.to_matcher_requirements(state["requirements"])
    pool = tools.collection().get(include=["metadatas"])["metadatas"]
    pool_size = len({m["resume_path"] for m in pool})
    round1 = tools.rag_search(state["query"], k=10, requirements=req, enforce_must_haves=False)
    round2 = [tools.deep_analysis(c, state["requirements"]) for c in round1]
    round3 = [tools.hire_decision(a) for a in round2]
    lines = [f"**Round 1:** screened {pool_size} resumes and kept the top {len(round1)}.",
             "**Round 2:** deep analysis of each.", "**Round 3:** recommendations:", ""]
    for d, a in zip(round3, round2):
        lines.append(f"- **{d['decision']}**: {d['candidate']} ({d['score']}). "
                     f"Strengths: {'; '.join(a['strengths'][:2]) or 'none noted'}. Gaps: {'; '.join(a['gaps']) or 'none'}."
                     + (f" Suggestions: {' '.join(d['suggestions'])}" if d["suggestions"] else ""))
    text = "\n".join(lines)
    tools.save_report(text, "reports/screening_report.md")
    tools.record_decisions(round3, round1)
    return {**_say(text), "screening": {"pool": pool_size, "round1": round1, "round2": round2, "round3": round3}}


def details(state: AgentState) -> dict:
    target = _target(state)
    if not target:
        return _say("Which candidate? Name them or say \"#1\".")
    a = tools.deep_analysis(target, state["requirements"])
    d = tools.hire_decision(a)
    text = (f"**{a['candidate']}** ({a['match_score']}/100): {d['decision']}\n"
            f"Strengths:\n" + "\n".join(f"- {s}" for s in a["strengths"] or ["none noted"]) +
            "\nGaps:\n" + "\n".join(f"- {g}" for g in a["gaps"] or ["none"]) +
            ("\nTo improve:\n" + "\n".join(f"- {s}" for s in d["suggestions"]) if d["suggestions"] else "") +
            (f"\n\n{a['assessment']}" if a.get("assessment") else ""))
    past = tools.candidate_history(target["candidate_name"]).get("decisions", [])
    if past:
        text += f"\n\nEarlier decisions: " + ", ".join(f"{p['decision']} ({p['created_at'][:10]})" for p in past[:3])
    return _say(text)


def refresh(state: AgentState) -> dict:
    """Pick up resumes added since the session started (filesystem MCP watch_directory + batch_process)."""
    r = tools.check_new_resumes(cursor=state.get("watch_cursor", ""))
    if not r["indexed"]:
        return {**_say("No new resumes since I last checked."), "watch_cursor": r["cursor"]}
    req = tools.to_matcher_requirements(state["requirements"])
    results = [c for c in tools.rag_search(state["query"], k=SHORTLIST_SIZE, requirements=req) if c["match_score"] >= MIN_SCORE]
    names = {c["candidate_name"] for c in state["candidates"]}
    joined = [c["candidate_name"] for c in results if c["candidate_name"] not in names]
    for i, c in enumerate(results, 1):
        c["rank"] = i
    msg = f"Indexed {len(r['indexed'])} new resume(s): {', '.join(r['indexed'])}. " + (
        f"New in the shortlist: {', '.join(joined)}." if joined else "None of them made the shortlist.")
    return {**_say(msg), "candidates": results, "watch_cursor": r["cursor"]}


def help_node(state: AgentState) -> dict:
    return _say(HELP)


# ------------------------------------------------------------------ helpers
def _say(text: str) -> dict:
    return {"response": text, "messages": [{"role": "assistant", "content": text}]}


def _mentioned(text: str, cands: list) -> list:
    t = text.lower()
    found = []
    for c in cands:
        first, *rest = c["candidate_name"].lower().split()
        if c["candidate_name"].lower() in t or re.search(rf"\b{re.escape(first)}\b", t):
            found.append(c)
    for n in re.findall(r"#(\d+)", t):
        if 0 < int(n) <= len(cands) and cands[int(n) - 1] not in found:
            found.append(cands[int(n) - 1])
    # keep the order in which they were mentioned
    return sorted(found, key=lambda c: min([t.find(c["candidate_name"].lower().split()[0])] + [999]) if c["candidate_name"].lower().split()[0] in t else 500 + c["rank"])


def _target(state):
    names = state["intent"].get("names") or []
    if names:
        return names[0]
    t = state["intent"]["text"].lower()
    words = {"top": 1, "first": 1, "best": 1, "second": 2, "third": 3}
    for w, i in words.items():
        if w in t and len(state["candidates"]) >= i:
            return state["candidates"][i - 1]
    return None


def _apply_refinement(req: dict, text: str) -> dict:
    t = text.lower()
    req["must_have_skills"] = list(req.get("must_have_skills", []))
    req["nice_to_have_skills"] = list(req.get("nice_to_have_skills", []))
    removed = set()
    for m in re.finditer(r"(?:remove|drop|without|don'?t need|no longer need)\s+([^.;]+)", text, re.IGNORECASE):
        removed |= set(find_skills(m.group(1)))
    nice = set()
    for m in re.finditer(r"nice to have\s+([^.;]+)", text, re.IGNORECASE):
        nice |= set(find_skills(m.group(1)))
    added = set(find_skills(text)) - removed - nice
    req["must_have_skills"] = sorted((set(req["must_have_skills"]) | added) - removed - nice)
    req["nice_to_have_skills"] = sorted((set(req["nice_to_have_skills"]) | nice) - removed - added)
    # Skills the recruiter explicitly asks for become hard filters, not just score boosts.
    req["hard_skills"] = sorted((set(req.get("hard_skills", [])) | added) - removed - nice)
    must_haves = [m for m in req.get("must_haves", []) if m.get("skill") not in removed]
    years = re.search(r"(\d+)\s*\+?\s*(?:years?|yrs?)", t)
    if years:
        req["min_years"] = int(years.group(1))
    elif "junior" in t or "fewer years" in t or "less experience" in t:
        req["min_years"] = 0
    if years or req["min_years"] == 0:
        for m in must_haves:
            m["min_years"] = req["min_years"]
            m["text"] = f"{req['min_years']}+ years" + (f" {m['skill']}" if m.get("skill") else "")
        if not must_haves and req["min_years"]:
            must_haves.append({"min_years": req["min_years"], "skill": None, "text": f"{req['min_years']}+ years"})
    req["must_haves"] = [m for m in must_haves if m["min_years"] or m.get("skill")]
    return req


def _ranking_changes(prev: list, now: list, req: dict) -> list:
    """Explain how the shortlist changed after a refinement."""
    if not prev:
        return []
    prev_names = [p["name"] for p in prev]
    now_names = [c["candidate_name"] for c in now]
    must, need = set(req.get("must_have_skills", [])), req.get("min_years", 0)
    changes = []
    for p in prev:
        if p["name"] in now_names:
            continue
        why = []
        missing = sorted(must - set(p["matched"]))
        if missing:
            why.append(f"missing {', '.join(missing)}")
        if need and p["years"] < need:
            why.append(f"only {p['years']:.0f} years against {need}+")
        changes.append(f"{p['name']} dropped out ({'; '.join(why) or 'outscored by stronger matches'})")
    for i, c in enumerate(now):
        if c["candidate_name"] not in prev_names:
            changes.append(f"{c['candidate_name']} joined at #{i + 1} ({c['match_score']})")
    moves = []
    for i, name in enumerate(now_names):
        if name in prev_names and abs(prev_names.index(name) - i) >= 2:
            d = prev_names.index(name) - i
            moves.append(f"{name} moved {'up' if d > 0 else 'down'} {abs(d)} places to #{i + 1}")
    changes += moves
    if not changes:
        changes.append("Same candidates, with only small shifts in order.")
    return changes


# ------------------------------------------------------------------ graph
def build_graph(checkpointer=None):
    g = StateGraph(AgentState)
    g.add_node("parse_jd", parse_jd)
    g.add_node("extract_requirements", extract_requirements)
    g.add_node("search_resumes", search_resumes)
    g.add_node("rank_candidates", rank_candidates)
    g.add_node("generate_report", generate_report)
    g.add_node("human_feedback", human_feedback, destinations=(
        "extract_requirements", "parse_jd", "compare", "explain", "questions", "screen", "details", "help", "refresh", END))
    for name, fn in (("compare", compare), ("explain", explain), ("questions", questions), ("screen", screen),
                     ("details", details), ("help", help_node), ("refresh", refresh)):
        g.add_node(name, fn)
        g.add_edge(name, "human_feedback")
    g.add_edge(START, "parse_jd")
    g.add_edge("parse_jd", "extract_requirements")
    g.add_edge("extract_requirements", "search_resumes")
    g.add_edge("search_resumes", "rank_candidates")
    g.add_edge("rank_candidates", "generate_report")
    g.add_edge("generate_report", "human_feedback")
    return g.compile(checkpointer=checkpointer or InMemorySaver())


class MatchingAgent:
    """Convenience wrapper: start() with a JD or request, then send() each follow-up message."""

    def __init__(self, thread_id: str = "default"):
        self.graph = build_graph()
        self.config = {"configurable": {"thread_id": thread_id}}

    def _run(self, payload) -> str:
        out = self.graph.invoke(payload, self.config)
        if "__interrupt__" in out:
            return out["__interrupt__"][0].value["response"]
        return out.get("response", "")

    def start(self, query: str) -> str:
        return self._run({"query": query})

    def send(self, message: str) -> str:
        return self._run(Command(resume=message))

    @property
    def state(self) -> dict:
        return self.graph.get_state(self.config).values

    @property
    def finished(self) -> bool:
        return not self.graph.get_state(self.config).next


if __name__ == "__main__":
    print(build_graph().get_graph().draw_mermaid())
