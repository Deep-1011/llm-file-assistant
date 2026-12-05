# RAG Based Profile Matching

Milestone 2 of the Backend AI track. Resumes are loaded with the Milestone 1 file system tools (`fs_tools.py`),
split into section-aware chunks, embedded, and stored in ChromaDB. A job matcher then finds the best candidates for a job description
with hybrid search (semantic + keyword), must-have filtering, 0 to 100 scoring, and a reason for every match.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                       # GROQ_API_KEY is optional
python scripts/generate_dataset.py         # 36 resumes + 6 job descriptions (already committed)
python resume_rag.py --reset               # build the vector index
python job_matcher.py data/job_descriptions/jd_senior_python_backend.txt
python evaluate.py                         # metrics
pytest -q                                  # tests
```

The first run downloads the all-MiniLM-L6-v2 embedding model (about 80 MB). No API key is needed for embeddings.

## Part A: RAG system (`resume_rag.py`)

| Step | How |
|---|---|
| Load | `list_files` + `read_file` from Milestone 1 (supports .txt, .pdf, .docx) |
| Chunk | Splits on section headings (Summary, Skills, Experience, Education, Projects...). Long sections are split on job boundaries so one job stays in one chunk. Each chunk is prefixed with its section name |
| Embed | Hugging Face `all-MiniLM-L6-v2` (384-d), run locally through ChromaDB's ONNX runtime |
| Store | Persistent ChromaDB collection with cosine distance |
| Metadata | Name, title, skills, experience years, education, section and resume path, stored with every chunk for filtering. Rule-based, and refined by Groq when `GROQ_API_KEY` is set |

## Part B: Job matcher (`job_matcher.py`)

1. **Parse the JD:** required skills, nice-to-have skills, and must-haves like "5+ years Python".
2. **Semantic search:** embed the JD and retrieve the closest chunks. A candidate's semantic score combines their best chunk with their top two chunks.
3. **Keyword search:** coverage of required and nice-to-have skills in each candidate's metadata.
4. **Score:** `100 × (0.5 × semantic + 0.35 × required coverage + 0.15 × nice coverage)`. Candidates who miss a must-have are dropped, or with `--no-filter` kept with a 40% penalty.
5. **Explain:** matched and missing skills, years against the requirement, and which sections matched. `--llm` asks Groq for a written explanation instead.

Output (`top_matches` holds up to K = 10 candidates):

```json
{
  "job_description": "...",
  "top_matches": [
    {
      "candidate_name": "Vikram Patel",
      "resume_path": "data/resumes/vikram_patel.txt",
      "match_score": 95,
      "matched_skills": ["Django", "Docker", "FastAPI", "PostgreSQL", "Python", "Redis", "Celery", "Kafka"],
      "relevant_excerpts": ["SUMMARY: Backend Engineer with 6 years of experience..."],
      "reasoning": "Vikram Patel: Has 6 of 6 required skills (...), 6 years of experience against 5+ required, strongest matches in Summary, Skills, Experience."
    }
  ]
}
```

## Dataset

`scripts/generate_dataset.py` writes 36 fictional resumes across six roles (Python backend, React frontend, ML, data engineering,
DevOps, Java), each at 1 to 8 years of experience, plus 6 job descriptions. `data/ground_truth.json` lists the relevant
(same role) and qualified (same role and enough years) resumes for each job.

## Results

From `python evaluate.py` and [`notebooks/rag_experiments.ipynb`](notebooks/rag_experiments.ipynb), averaged over 6 job descriptions:

| Mode | Precision@5 | Recall@5 | MRR | Latency |
|---|---|---|---|---|
| Semantic only | 0.87 | 0.72 | 1.00 | ~240 ms |
| **Hybrid** | **0.97** | **0.81** | **1.00** | ~250 ms |
| Hybrid + must-have filter (P@3 vs qualified) | 1.00 | 0.81 | 1.00 | ~250 ms |

Recall@5 can reach at most 0.83, because each role has 6 relevant resumes. The notebook explains where hybrid search helps.

## Demo video

Record a 3 to 4 minute walkthrough. Suggested flow: index the resumes, run one JD, show the JSON output, then show the notebook metrics.
