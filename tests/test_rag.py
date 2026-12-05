import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import config  # noqa: E402

from job_matcher import match, parse_job_description  # noqa: E402
from resume_rag import build_index, chunk_resume, extract_metadata, get_collection  # noqa: E402

SAMPLE = """Jane Doe
Data Engineer
Email: jane@example.com

SUMMARY
Data Engineer with 4 years of experience.

SKILLS
Python, SQL, Apache Spark, Airflow

EXPERIENCE
Data Engineer | Acme | 2022 - Present
- Built Spark pipelines

EDUCATION
B.Tech in Computer Science | Some College | 2021
"""


@pytest.fixture(scope="module")
def collection(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("chroma"))
    config.GROQ_API_KEY = ""
    build_index("data/resumes", reset=True, path=path)
    return get_collection(path=path)


def test_chunking_keeps_sections():
    sections = [c["section"] for c in chunk_resume(SAMPLE)]
    assert sections == ["HEADER", "SUMMARY", "SKILLS", "EXPERIENCE", "EDUCATION"]


def test_metadata_extraction():
    meta = extract_metadata(SAMPLE, "jane.txt")
    assert meta["name"] == "Jane Doe"
    assert meta["experience_years"] == 4
    assert {"Python", "SQL", "Apache Spark", "Airflow"} <= set(meta["skills"])
    assert meta["education"].startswith("B.Tech")


def test_parse_job_description():
    info = parse_job_description("Requirements:\n- 5+ years Python experience\n- Django\nNice to have: Kafka")
    assert info["min_years"] == 5
    assert info["must_haves"][0]["skill"] == "Python"
    assert "Django" in info["required_skills"] and "Kafka" in info["nice_to_have"]


def test_index_has_all_resumes(collection):
    paths = {m["resume_path"] for m in collection.get(include=["metadatas"])["metadatas"]}
    assert len(paths) == 102


def test_match_output_format_and_filter(collection):
    jd = open("data/job_descriptions/jd_senior_python_backend.txt").read()
    res = match(jd, k=10, collection=collection)
    assert 0 < len(res["top_matches"]) <= 10
    top = res["top_matches"][0]
    for key in ("candidate_name", "resume_path", "match_score", "matched_skills", "relevant_excerpts", "reasoning"):
        assert key in top
    assert 0 <= top["match_score"] <= 100
    assert all(m["experience_years"] >= 5 for m in res["top_matches"]), "must-have filter"
    scores = [m["match_score"] for m in res["top_matches"]]
    assert scores == sorted(scores, reverse=True)


def test_hybrid_ranks_right_role_first(collection):
    jd = open("data/job_descriptions/jd_java_microservices.txt").read()
    top3 = match(jd, k=3, collection=collection)["top_matches"]
    assert all("Java" in m["matched_skills"] for m in top3)
