"""Part B: job matching engine.

Takes a job description, retrieves the most similar resume chunks from ChromaDB, combines that semantic
score with keyword matching on critical skills (hybrid search), filters on must-have requirements,
and returns the top K candidates with a 0-100 score and an explanation.

Usage:
    python job_matcher.py data/job_descriptions/jd_senior_python_backend.txt
    python job_matcher.py --text "3+ years React, TypeScript" --k 5 --no-filter
"""
import argparse
import json
import re
import time
from collections import defaultdict

import config
from fs_tools import read_file
from resume_rag import find_skills, get_collection

WEIGHTS = {"semantic": 0.5, "required": 0.35, "nice": 0.15}


# ---------------------------------------------------------------- JD parsing
def parse_job_description(jd: str) -> dict:
    """Pull out required skills, nice-to-have skills and 'N+ years X' must-haves."""
    nice_split = re.split(r"nice to have|preferred|bonus", jd, maxsplit=1, flags=re.IGNORECASE)
    required_part = nice_split[0]
    nice_part = nice_split[1] if len(nice_split) > 1 else ""
    required = find_skills(required_part)
    nice = [s for s in find_skills(nice_part) if s not in required]
    must_haves = []
    for years, what in re.findall(r"(\d+)\+?\s*(?:years?|yrs?)(?:\s+of)?((?:\s+[A-Za-z.+#/]+)*?)\s*(?:of\s+)?(?:experience|exp\b|$)",
                                  jd, re.IGNORECASE | re.MULTILINE):
        skill = find_skills(what)
        label = f"{years}+ years {what.strip()}".strip()
        must_haves.append({"min_years": int(years), "skill": skill[0] if skill else None, "text": label})
    min_years = max([m["min_years"] for m in must_haves], default=0)
    return {"required_skills": required, "nice_to_have": nice, "must_haves": must_haves, "min_years": min_years}


# ---------------------------------------------------------------- retrieval
def _candidates_from_store(collection) -> dict:
    """resume_path -> metadata (one entry per resume)."""
    data = collection.get(include=["metadatas"])
    out = {}
    for meta in data["metadatas"]:
        out.setdefault(meta["resume_path"], meta)
    return out


def semantic_search(collection, jd: str, n_chunks: int = 80) -> dict:
    """resume_path -> {'score': 0..1, 'chunks': [(similarity, section, text)]}"""
    n = min(n_chunks, collection.count())
    res = collection.query(query_texts=[jd], n_results=n, include=["documents", "metadatas", "distances"])
    per = defaultdict(list)
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        per[meta["resume_path"]].append((1 - dist, meta["section"], doc))
    out = {}
    for path, hits in per.items():
        hits.sort(reverse=True)
        top = [h[0] for h in hits[:2]]
        out[path] = {"score": 0.7 * top[0] + 0.3 * (sum(top) / len(top)), "chunks": hits}
    return out


def _skill_set(meta) -> set:
    return {s for s in meta["skills"].strip("|").split("|") if s}


def _meets(meta, jd_info) -> list:
    """Return the list of unmet must-haves (empty list means qualified)."""
    unmet = []
    skills = _skill_set(meta)
    for m in jd_info["must_haves"]:
        if meta["experience_years"] < m["min_years"]:
            unmet.append(f"needs {m['text']}, has {meta['experience_years']:.0f} years")
        elif m["skill"] and m["skill"] not in skills:
            unmet.append(f"needs {m['skill']}")
    return unmet


def _reasoning(name, matched, missing, sections, years, jd_info, unmet) -> str:
    parts = []
    if matched:
        parts.append(f"Has {len(matched)} of {len(jd_info['required_skills']) or len(matched)} required skills ({', '.join(matched)})")
    if missing:
        parts.append(f"missing {', '.join(missing)}")
    parts.append(f"{years:.0f} years of experience" + (f" against {jd_info['min_years']}+ required" if jd_info["min_years"] else ""))
    if sections:
        parts.append(f"strongest matches in {', '.join(sections)}")
    if unmet:
        parts.append("does not meet: " + "; ".join(unmet))
    return f"{name}: " + ", ".join(parts) + "."


def match(jd: str, k: int = 10, enforce_must_haves: bool = True, collection=None, use_llm: bool = False,
          requirements: dict = None) -> dict:
    started = time.perf_counter()
    collection = collection or get_collection()
    jd_info = requirements or parse_job_description(jd)
    semantic = semantic_search(collection, jd)
    all_meta = _candidates_from_store(collection)

    required = set(jd_info["required_skills"])
    nice = set(jd_info["nice_to_have"])
    ranked = []
    for path, meta in all_meta.items():
        skills = _skill_set(meta)
        sem = semantic.get(path, {"score": 0.0, "chunks": []})
        req_cov = len(skills & required) / len(required) if required else 0.0
        nice_cov = len(skills & nice) / len(nice) if nice else 0.0
        # Rescale cosine similarity (typically 0.2-0.7 for this model) into 0..1.
        sem_norm = max(0.0, min(1.0, (sem["score"] - 0.2) / 0.5))
        w = dict(WEIGHTS)
        if not nice:  # no nice-to-haves in the JD: give their weight to the required skills
            w["required"] += w["nice"]
            w["nice"] = 0.0
        score = 100 * (w["semantic"] * sem_norm + w["required"] * req_cov + w["nice"] * nice_cov)
        unmet = _meets(meta, jd_info)
        if unmet:
            score *= 0.6
        if enforce_must_haves and unmet:
            continue
        matched = sorted(skills & (required | nice), key=lambda s: (s not in required, s))
        missing = sorted(required - skills)
        top_chunks = sem["chunks"][:3]
        sections = list(dict.fromkeys(c[1].title() for c in top_chunks))
        ranked.append({
            "candidate_name": meta["candidate_name"],
            "resume_path": path,
            "match_score": round(score),
            "matched_skills": matched,
            "missing_skills": missing,
            "experience_years": meta["experience_years"],
            "relevant_excerpts": [c[2][:240] for c in top_chunks],
            "reasoning": _reasoning(meta["candidate_name"], [s for s in matched if s in required], missing,
                                    sections, meta["experience_years"], jd_info, unmet),
            "_score_breakdown": {"semantic": round(sem_norm, 3), "required_coverage": round(req_cov, 3),
                                 "nice_coverage": round(nice_cov, 3), "must_haves_met": not unmet},
        })
    ranked.sort(key=lambda r: r["match_score"], reverse=True)
    top = ranked[:k]
    if use_llm and config.GROQ_API_KEY:
        _llm_reasoning(jd, top)
    return {
        "job_description": jd.strip(),
        "parsed_requirements": jd_info,
        "top_matches": top,
        "latency_ms": round((time.perf_counter() - started) * 1000, 1),
    }


def _llm_reasoning(jd: str, matches: list):
    """Optional: replace template reasoning with a one-sentence LLM explanation."""
    try:
        from groq import Groq
        client = Groq(api_key=config.GROQ_API_KEY)
        for m in matches:
            prompt = (f"Job description:\n{jd}\n\nCandidate excerpts:\n" + "\n".join(m["relevant_excerpts"]) +
                      f"\n\nMatched skills: {m['matched_skills']}. Missing: {m['missing_skills']}. "
                      "In one or two sentences, explain why this candidate fits or does not fit.")
            r = client.chat.completions.create(model=config.GROQ_MODEL, temperature=0.2,
                                               messages=[{"role": "user", "content": prompt}])
            m["reasoning"] = r.choices[0].message.content.strip()
    except Exception as e:  # noqa: BLE001
        print(f"LLM reasoning skipped: {e}")


def main():
    ap = argparse.ArgumentParser(description="Match resumes to a job description")
    ap.add_argument("jd_file", nargs="?")
    ap.add_argument("--text", help="job description text instead of a file")
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--no-filter", action="store_true", help="keep candidates who miss must-haves (score is penalised)")
    ap.add_argument("--llm", action="store_true", help="use Groq to write match reasoning")
    ap.add_argument("--debug", action="store_true", help="include score breakdown")
    args = ap.parse_args()
    if args.text:
        jd = args.text
    elif args.jd_file:
        r = read_file(args.jd_file)
        if not r["success"]:
            raise SystemExit(r["error"])
        jd = r["content"]
    else:
        raise SystemExit("Give a JD file or --text")
    result = match(jd, k=args.k, enforce_must_haves=not args.no_filter, use_llm=args.llm)
    if not args.debug:
        for m in result["top_matches"]:
            m.pop("_score_breakdown", None)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
