"""Conversation-flow tests for the LangGraph matching agent (run without an LLM key)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import config  # noqa: E402

config.GROQ_API_KEY = ""

import agent_tools  # noqa: E402
from matching_agent import MatchingAgent, build_graph  # noqa: E402
from mcp_client import MCPHub  # noqa: E402
from resume_rag import build_index, get_collection  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def collection(tmp_path_factory):
    db = tmp_path_factory.mktemp("db") / "agent.db"
    hub = MCPHub.from_config(env={"CANDIDATE_DB": str(db)})
    agent_tools.set_hub(hub)
    path = str(tmp_path_factory.mktemp("chroma"))
    build_index("data/resumes", reset=True, path=path, via_mcp=True, hub=hub)
    c = get_collection(path=path)
    agent_tools.set_collection(c)
    yield c
    hub.close()


def test_agent_has_no_direct_file_access():
    src = open(os.path.join(os.path.dirname(__file__), "..", "agent_tools.py")).read()
    assert "fs_tools" not in src and "open(" not in src


def jd(name):
    return open(f"data/job_descriptions/{name}").read()


def test_graph_structure():
    nodes = set(build_graph().get_graph().nodes)
    for n in ["parse_jd", "extract_requirements", "search_resumes", "rank_candidates", "generate_report", "human_feedback"]:
        assert n in nodes


def test_flow1_natural_language_search():
    a = MatchingAgent("flow1")
    out = a.start("Find me candidates with React and 3+ years experience")
    assert "Shortlist" in out
    cands = a.state["candidates"]
    assert cands and all("React" in c["matched_skills"] and c["experience_years"] >= 3 for c in cands)


def test_flow2_compare_top_three():
    a = MatchingAgent("flow2")
    a.start(jd("jd_ml_engineer_nlp.txt"))
    out = a.send("Compare the top 3 matches side by side")
    top3 = [c["candidate_name"] for c in a.state["candidates"][:3]]
    assert "| Candidate |" in out and all(n in out for n in top3)
    assert "Recommendation" in out


def test_flow3_explain_ranking():
    a = MatchingAgent("flow3")
    a.start(jd("jd_senior_python_backend.txt"))
    c = a.state["candidates"]
    first, last = c[0]["candidate_name"].split()[0], c[-1]["candidate_name"].split()[0]
    out = a.send(f"Why did {first} rank higher than {last}?")
    assert out.startswith(c[0]["candidate_name"]) and "ranks above" in out


def test_flow4_refine_requirements_and_rerank():
    a = MatchingAgent("flow4")
    a.start(jd("jd_senior_python_backend.txt"))
    before = {c["candidate_name"] for c in a.state["candidates"]}
    out = a.send("also require Kafka")
    after = a.state["candidates"]
    assert "Kafka" in a.state["requirements"]["must_have_skills"]
    assert all("Kafka" in c["matched_skills"] for c in after), "Kafka is now a hard filter"
    assert "What changed" in out and "dropped out (missing Kafka)" in out
    assert before != {c["candidate_name"] for c in after}
    out = a.send("make it 7+ years")
    assert all(c["experience_years"] >= 7 for c in a.state["candidates"])
    assert "against 7+" in out


def test_flow5_interview_questions_and_details():
    a = MatchingAgent("flow5")
    a.start(jd("jd_devops_kubernetes.txt"))
    out = a.send("interview questions for #1")
    assert out.startswith("Screening questions for") and "1." in out
    out = a.send("show strengths and gaps for the second candidate")
    assert "Strengths:" in out and "Gaps:" in out


def test_flow6_multi_round_screening():
    a = MatchingAgent("flow6")
    a.start(jd("jd_java_microservices.txt"))
    out = a.send("run the multi-round screening")
    s = a.state["screening"]
    assert s["pool"] == 102 and len(s["round1"]) == 10 and len(s["round3"]) == 10
    assert {d["decision"] for d in s["round3"]} <= {"HIRE", "BORDERLINE", "NO HIRE"}
    assert "Round 3" in out
    assert os.path.exists("reports/screening_report.md")
    hist = agent_tools.candidate_history(s["round3"][0]["candidate"])
    assert hist["decisions"], "decisions recorded in the candidate-db MCP server"


def test_flow7_new_search_help_and_exit():
    a = MatchingAgent("flow7")
    a.start(jd("jd_data_engineer.txt"))
    assert "can ask me" in a.send("hmm")
    a.send("Find me candidates with Kubernetes and Terraform")
    assert "Kubernetes" in a.state["requirements"]["must_have_skills"]
    a.send("exit")
    assert a.finished


def test_flow8_new_resume_arrives_mid_conversation():
    a = MatchingAgent("flow8")
    a.start("Find me candidates with Kubernetes, Terraform and Helm and 4+ years experience")
    target = "data/resumes/zz_new_applicant.txt"
    with open(target, "w") as f:
        f.write("""Zoya Newcomer\nDevOps Engineer\n\nSUMMARY\nDevOps Engineer with 9 years of experience. Kubernetes, Terraform, Helm.\n\n"""
                """SKILLS\nKubernetes, Terraform, Helm, AWS, Docker, CI/CD, Linux, Prometheus\n\nEXPERIENCE\n"""
                """Senior DevOps Engineer | Example Corp | 2017 - Present\n- Ran Kubernetes and Terraform for 40 services\n""")
    try:
        out = a.send("any new resumes?")
        assert "zz_new_applicant.txt" in out and "Zoya Newcomer" in out
        assert "Zoya Newcomer" in [c["candidate_name"] for c in a.state["candidates"]]
    finally:
        os.remove(target)
        agent_tools.collection().delete(where={"resume_path": target})
