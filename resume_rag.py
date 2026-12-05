"""Part A: RAG system setup.

Loads resumes with the Milestone 1 file system tools, splits them into section-aware chunks,
embeds them with a Hugging Face sentence-transformer (all-MiniLM-L6-v2, run locally through ChromaDB's ONNX runtime),
and stores chunks plus extracted metadata in a persistent ChromaDB collection.

Files are read through the filesystem MCP server (batch_process) unless --direct is given.

Usage:
    python resume_rag.py --reset          # (re)index data/resumes
    python resume_rag.py --watch          # index new resumes as they arrive (watch_directory)
    python resume_rag.py --stats
"""
import argparse
import json
import os
import re
import time

import chromadb
from chromadb.utils import embedding_functions

import config
from fs_tools import list_files, read_file

SUPPORTED = (".txt", ".pdf", ".docx")
SECTION_NAMES = ["SUMMARY", "OBJECTIVE", "SKILLS", "TECHNICAL SKILLS", "EXPERIENCE", "WORK EXPERIENCE",
                 "PROFESSIONAL EXPERIENCE", "EDUCATION", "PROJECTS", "CERTIFICATIONS", "ACHIEVEMENTS"]
SECTION_RE = re.compile(r"^\s*(" + "|".join(SECTION_NAMES) + r")\s*:?\s*$", re.IGNORECASE | re.MULTILINE)
CANONICAL = {"OBJECTIVE": "SUMMARY", "TECHNICAL SKILLS": "SKILLS", "WORK EXPERIENCE": "EXPERIENCE",
             "PROFESSIONAL EXPERIENCE": "EXPERIENCE"}
MAX_CHUNK_CHARS = 800


# ---------------------------------------------------------------- chunking
def split_sections(text: str) -> dict:
    """Split resume text into {section: body}. Text before the first heading becomes HEADER."""
    sections = {}
    matches = list(SECTION_RE.finditer(text))
    header_end = matches[0].start() if matches else len(text)
    sections["HEADER"] = text[:header_end].strip()
    for i, m in enumerate(matches):
        name = CANONICAL.get(m.group(1).upper(), m.group(1).upper())
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.end():end].strip()
        sections[name] = (sections.get(name, "") + "\n" + body).strip()
    return {k: v for k, v in sections.items() if v}


def chunk_section(section: str, body: str) -> list:
    """Keep a section whole when it is short; otherwise split on job/blank-line boundaries."""
    if len(body) <= MAX_CHUNK_CHARS:
        return [body]
    # Experience entries start with a non-bullet line; split there so each job stays together.
    blocks = re.split(r"\n(?=[^\-•\s])", body) if section == "EXPERIENCE" else body.split("\n\n")
    chunks, current = [], ""
    for block in blocks:
        if current and len(current) + len(block) > MAX_CHUNK_CHARS:
            chunks.append(current.strip())
            current = ""
        current += block + "\n"
    if current.strip():
        chunks.append(current.strip())
    return chunks


def chunk_resume(text: str) -> list:
    """Return [{section, text}] with the section name prefixed so each chunk is self-describing."""
    out = []
    for section, body in split_sections(text).items():
        for piece in chunk_section(section, body):
            out.append({"section": section, "text": f"{section}: {piece}"})
    return out


# ---------------------------------------------------------------- metadata
KNOWN_SKILLS = ["Python", "Java", "JavaScript", "TypeScript", "Go", "SQL", "React", "Redux", "Next.js", "Node.js",
                "Django", "FastAPI", "Flask", "Spring Boot", "Hibernate", "Microservices", "PostgreSQL", "MySQL",
                "MongoDB", "Redis", "Kafka", "Celery", "Docker", "Kubernetes", "Terraform", "AWS", "GCP", "Azure",
                "CI/CD", "Linux", "Jenkins", "Helm", "Ansible", "Prometheus", "Grafana", "Apache Spark", "Airflow",
                "ETL", "Snowflake", "dbt", "BigQuery", "Hadoop", "Data Warehousing", "Machine Learning", "PyTorch",
                "TensorFlow", "scikit-learn", "Pandas", "NLP", "LLMs", "LangChain", "Hugging Face", "MLflow",
                "GraphQL", "REST APIs", "HTML", "CSS", "Tailwind CSS", "Jest", "JUnit", "pytest", "Webpack"]


def find_skills(text: str) -> list:
    found = []
    for skill in KNOWN_SKILLS:
        if re.search(r"(?<![A-Za-z])" + re.escape(skill) + r"(?![A-Za-z])", text, re.IGNORECASE):
            found.append(skill)
    return found


def estimate_years(text: str) -> float:
    """Prefer an explicit 'N years of experience'; otherwise sum job date ranges."""
    m = re.search(r"(\d+(?:\.\d+)?)\+?\s*years? of experience", text, re.IGNORECASE)
    if m:
        return float(m.group(1))
    total = 0
    for start, end in re.findall(r"(\d{4})\s*[-–]\s*(\d{4}|Present|Current)", text, re.IGNORECASE):
        end_year = time.localtime().tm_year if not end.isdigit() else int(end)
        total += max(0, end_year - int(start))
    return float(total)


def extract_metadata(text: str, filename: str) -> dict:
    sections = split_sections(text)
    header_lines = [l.strip() for l in sections.get("HEADER", "").splitlines() if l.strip()]
    name = header_lines[0] if header_lines else os.path.splitext(filename)[0].replace("_", " ").title()
    education = sections.get("EDUCATION", "").splitlines()[0] if sections.get("EDUCATION") else ""
    skills = find_skills(sections.get("SKILLS", "") + "\n" + text)
    meta = {
        "name": name,
        "title": header_lines[1] if len(header_lines) > 1 else "",
        "skills": skills,
        "experience_years": estimate_years(text),
        "education": education,
    }
    if config.GROQ_API_KEY:
        meta = _llm_refine_metadata(text, meta)
    return meta


def _llm_refine_metadata(text: str, meta: dict) -> dict:
    """Optional: ask the LLM to correct the rule-based fields. Falls back silently on any error."""
    try:
        from groq import Groq
        client = Groq(api_key=config.GROQ_API_KEY)
        prompt = ("Extract JSON with keys name, skills (list), experience_years (number), education (string) "
                  "from this resume. Reply with JSON only.\n\n" + text[:6000])
        r = client.chat.completions.create(model=config.GROQ_MODEL, messages=[{"role": "user", "content": prompt}],
                                           temperature=0, response_format={"type": "json_object"})
        llm = json.loads(r.choices[0].message.content)
        meta.update({k: llm[k] for k in ("name", "education") if llm.get(k)})
        if isinstance(llm.get("experience_years"), (int, float)):
            meta["experience_years"] = float(llm["experience_years"])
        if isinstance(llm.get("skills"), list):
            meta["skills"] = sorted(set(meta["skills"]) | {s for s in llm["skills"] if isinstance(s, str)})
    except Exception as e:  # noqa: BLE001
        print(f"LLM metadata extraction skipped: {e}")
    return meta


# ---------------------------------------------------------------- vector store
def get_collection(reset: bool = False, path: str = None):
    client = chromadb.PersistentClient(path=path or config.CHROMA_DIR)
    if reset:
        try:
            client.delete_collection(config.COLLECTION)
        except Exception:  # noqa: BLE001
            pass
    return client.get_or_create_collection(
        name=config.COLLECTION,
        embedding_function=embedding_functions.DefaultEmbeddingFunction(),  # HF all-MiniLM-L6-v2
        metadata={"hnsw:space": "cosine"},
    )


def load_resumes(directory: str) -> list:
    """Read every supported resume in a folder using the Milestone 1 tools."""
    docs = []
    for f in list_files(directory):
        if "error" in f or not f["name"].lower().endswith(SUPPORTED):
            continue
        path = os.path.join(directory, f["name"])
        result = read_file(path)
        if result.get("success") and result["content"].strip():
            docs.append({"path": path, "filename": f["name"], "content": result["content"]})
        else:
            print(f"Skipping {f['name']}: {result.get('error', 'empty file')}")
    return docs


def index_resume(collection, doc: dict) -> int:
    meta = extract_metadata(doc["content"], doc["filename"])
    chunks = chunk_resume(doc["content"])
    base = {
        "resume_path": doc["path"],
        "candidate_name": meta["name"],
        "title": meta["title"],
        "experience_years": float(meta["experience_years"]),
        "education": meta["education"],
        # Chroma metadata values must be scalars, so skills are stored as a delimited string.
        "skills": "|" + "|".join(meta["skills"]) + "|",
    }
    collection.delete(where={"resume_path": doc["path"]})
    collection.add(
        ids=[f"{doc['filename']}::{i}" for i in range(len(chunks))],
        documents=[c["text"] for c in chunks],
        metadatas=[{**base, "section": c["section"], "chunk_index": i} for i, c in enumerate(chunks)],
    )
    return len(chunks)


def load_resumes_via_mcp(directory: str, hub=None) -> list:
    """Read every resume through the filesystem MCP server's batch_process tool."""
    from mcp_client import MCPHub
    own = hub is None
    hub = hub or MCPHub.from_config(only=["filesystem"])
    try:
        batch = hub.call("filesystem", "batch_process", {"directory": directory, "operation": "read"})
    finally:
        if own:
            hub.close()
    docs = []
    for r in batch["results"]:
        if r["ok"] and r["path"].lower().endswith(SUPPORTED) and r["content"].strip():
            docs.append({"path": r["path"], "filename": r["metadata"]["filename"], "content": r["content"]})
        elif not r["ok"]:
            print(f"Skipping {r['path']}: {r['error']['message']}")
    return docs


def build_index(directory: str = None, reset: bool = False, path: str = None, via_mcp: bool = False, hub=None) -> dict:
    directory = directory or config.RESUME_DIR
    started = time.perf_counter()
    collection = get_collection(reset=reset, path=path)
    docs = load_resumes_via_mcp(directory, hub) if via_mcp else load_resumes(directory)
    total_chunks = sum(index_resume(collection, d) for d in docs)
    return {"resumes": len(docs), "chunks": total_chunks, "seconds": round(time.perf_counter() - started, 2)}


def main():
    ap = argparse.ArgumentParser(description="Index resumes into ChromaDB")
    ap.add_argument("--dir", default=config.RESUME_DIR)
    ap.add_argument("--reset", action="store_true", help="drop and rebuild the collection")
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--direct", action="store_true", help="read files directly instead of through the MCP server")
    ap.add_argument("--watch", action="store_true", help="keep watching the folder (via MCP) and index new resumes")
    args = ap.parse_args()
    if args.watch:
        import agent_tools
        cursor = ""
        print(f"Watching {args.dir} for new resumes (Ctrl+C to stop)")
        while True:
            r = agent_tools.check_new_resumes(args.dir, timeout_seconds=30, cursor=cursor)
            cursor = r["cursor"]
            if r["indexed"]:
                print("Indexed:", ", ".join(r["indexed"]))
    if args.stats:
        c = get_collection()
        print(json.dumps({"chunks": c.count()}, indent=2))
        return
    print(json.dumps(build_index(args.dir, reset=args.reset, via_mcp=not args.direct), indent=2))


if __name__ == "__main__":
    main()
