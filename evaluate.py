"""Retrieval metrics against data/ground_truth.json.

python evaluate.py           # hybrid vs semantic-only, precision/recall/MRR and latency
"""
import json
import os
import statistics

import job_matcher
from resume_rag import get_collection

JD_DIR = "data/job_descriptions"


def _metrics(ranked_paths, relevant, k):
    rel = set(relevant)
    top = ranked_paths[:k]
    hits = [p for p in top if p in rel]
    precision = len(hits) / k if k else 0
    recall = len(hits) / len(rel) if rel else 0
    rr = next((1 / (i + 1) for i, p in enumerate(ranked_paths) if p in rel), 0)
    return precision, recall, rr


def evaluate(mode="hybrid", k=5, enforce=False):
    truth = json.load(open("data/ground_truth.json"))
    collection = get_collection()
    saved = dict(job_matcher.WEIGHTS)
    if mode == "semantic":
        job_matcher.WEIGHTS.update({"semantic": 1.0, "required": 0.0, "nice": 0.0})
    rows = []
    try:
        for jd_file, gt in truth.items():
            jd = open(os.path.join(JD_DIR, jd_file)).read()
            res = job_matcher.match(jd, k=36, enforce_must_haves=enforce, collection=collection)
            paths = [os.path.basename(m["resume_path"]) for m in res["top_matches"]]
            target = gt["qualified"] if enforce else gt["relevant"]
            p, r, rr = _metrics(paths, target, k)
            rows.append({"jd": jd_file, f"precision@{k}": round(p, 3), f"recall@{k}": round(r, 3), "mrr": round(rr, 3),
                         "latency_ms": res["latency_ms"]})
    finally:
        job_matcher.WEIGHTS.clear()
        job_matcher.WEIGHTS.update(saved)
    summary = {key: round(statistics.mean(r[key] for r in rows), 3) for key in rows[0] if key != "jd"}
    return rows, summary


if __name__ == "__main__":
    for mode in ("semantic", "hybrid"):
        rows, summary = evaluate(mode)
        print(f"\n== {mode} (k=5, role relevance)")
        for r in rows:
            print(r)
        print("mean:", summary)
    rows, summary = evaluate("hybrid", k=3, enforce=True)
    print("\n== hybrid with must-have filter (k=3, qualified candidates)")
    print("mean:", summary)
