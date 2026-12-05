"""Generate a synthetic, reproducible resume dataset (102 resumes, 6 job descriptions).

All people, companies and contact details are fictional.
Run: python scripts/generate_dataset.py
"""
import json
import os
import random

random.seed(42)
ROOT = os.path.join(os.path.dirname(__file__), "..", "data")

FIRST = ["Aarav", "Priya", "Rohan", "Sneha", "Vikram", "Ananya", "Karan", "Meera", "Arjun", "Ishita", "Dev", "Kavya",
         "Rahul", "Nisha", "Aditya", "Pooja", "Siddharth", "Riya", "Manish", "Tanvi", "Nikhil", "Shreya", "Varun", "Divya",
         "Amit", "Neha", "Harsh", "Simran", "Yash", "Aditi", "Kunal", "Lavanya", "Mohit", "Sakshi", "Gaurav", "Pallavi"]
LAST = ["Sharma", "Verma", "Iyer", "Nair", "Reddy", "Gupta", "Mehta", "Kapoor", "Joshi", "Rao", "Patel", "Menon",
        "Bose", "Das", "Kulkarni", "Chopra", "Malhotra", "Pillai"]
COMPANIES = ["Nimbus Labs", "Quantix Systems", "BluePeak Tech", "Orbitware", "Cedar Analytics", "Helix Softworks",
             "Lumen Data", "Vertex Cloud", "Sparrow Fintech", "Kite Commerce"]
COLLEGES = ["National Institute of Technology, Trichy", "Pune Institute of Computer Technology", "VIT Vellore",
            "Delhi Technological University", "Manipal Institute of Technology", "IIIT Hyderabad", "BITS Pilani"]
DEGREES = ["B.Tech in Computer Science", "B.E. in Information Technology", "M.Tech in Computer Science",
           "B.Sc in Statistics", "MCA"]

ROLES = {
    "backend_python": {
        "title": "Backend Engineer",
        "core": ["Python", "Django", "FastAPI", "PostgreSQL", "REST APIs", "Redis", "Docker"],
        "extra": ["Celery", "AWS", "Kafka", "GraphQL", "pytest", "Kubernetes"],
        "work": ["Designed REST APIs serving {n}M requests/day with FastAPI and PostgreSQL",
                 "Cut p95 latency by {p}% by adding Redis caching and query optimisation",
                 "Built asynchronous job pipelines with Celery and RabbitMQ",
                 "Owned CI/CD with GitHub Actions and Docker for {k} microservices"],
    },
    "frontend_react": {
        "title": "Frontend Engineer",
        "core": ["JavaScript", "TypeScript", "React", "Redux", "HTML", "CSS"],
        "extra": ["Next.js", "Jest", "Tailwind CSS", "GraphQL", "Webpack", "Storybook"],
        "work": ["Built a React and TypeScript design system used by {k} product teams",
                 "Improved Lighthouse performance score by {p}% through code splitting",
                 "Migrated a legacy jQuery app to React with Redux Toolkit",
                 "Shipped server-side rendering with Next.js for {n}M monthly users"],
    },
    "ml_engineer": {
        "title": "Machine Learning Engineer",
        "core": ["Python", "Machine Learning", "PyTorch", "scikit-learn", "Pandas", "NLP"],
        "extra": ["TensorFlow", "LangChain", "MLflow", "Hugging Face", "Docker", "AWS SageMaker", "LLMs"],
        "work": ["Trained and deployed NLP models with PyTorch and Hugging Face for {n}M documents",
                 "Built an LLM-based retrieval pipeline with LangChain and a vector database",
                 "Improved fraud model recall by {p}% using gradient boosting and feature engineering",
                 "Set up MLflow experiment tracking and model registry for {k} data scientists"],
    },
    "data_engineer": {
        "title": "Data Engineer",
        "core": ["Python", "SQL", "Apache Spark", "Airflow", "ETL", "Data Warehousing"],
        "extra": ["Kafka", "Snowflake", "dbt", "AWS", "BigQuery", "Hadoop"],
        "work": ["Built Spark ETL pipelines processing {n} TB of data daily",
                 "Orchestrated {k} Airflow DAGs feeding a Snowflake warehouse",
                 "Reduced pipeline cost by {p}% by moving batch jobs to incremental dbt models",
                 "Streamed clickstream events through Kafka into BigQuery"],
    },
    "devops": {
        "title": "DevOps Engineer",
        "core": ["AWS", "Kubernetes", "Docker", "Terraform", "CI/CD", "Linux"],
        "extra": ["Prometheus", "Grafana", "Ansible", "Jenkins", "Helm", "Python"],
        "work": ["Migrated {k} services to Kubernetes on AWS EKS using Helm and Terraform",
                 "Cut deployment time by {p}% with Jenkins and GitHub Actions pipelines",
                 "Built Prometheus and Grafana monitoring with on-call alerting",
                 "Automated server provisioning with Ansible across {n}00 Linux hosts"],
    },
    "java_backend": {
        "title": "Java Developer",
        "core": ["Java", "Spring Boot", "Microservices", "MySQL", "REST APIs", "Hibernate"],
        "extra": ["Kafka", "Docker", "AWS", "JUnit", "Redis", "Kubernetes"],
        "work": ["Developed Spring Boot microservices handling {n}M transactions per day",
                 "Introduced Kafka event streaming between {k} payment services",
                 "Improved MySQL query performance by {p}% with indexing and Hibernate tuning",
                 "Wrote JUnit and integration tests raising coverage to {p}%"],
    },
}

# (role, years) distribution: 6 per role
PLAN = []
# 17 resumes per role x 6 roles = 102, so multi-round screening starts from 100+ resumes.
YEARS = [1, 2, 3, 5, 6, 8, 1, 2, 4, 4, 7, 10, 2, 3, 5, 6, 9]
for role in ROLES:
    for years in YEARS:
        PLAN.append((role, years))


def make_resume(i, role_key, years):
    role = ROLES[role_key]
    name = f"{FIRST[i % len(FIRST)]} {LAST[(i // len(FIRST) + i * 7) % len(LAST)]}"
    skills = role["core"] + random.sample(role["extra"], k=3)
    jobs = []
    remaining = years
    end_year = 2026
    while remaining > 0:
        span = min(remaining, random.choice([2, 3]))
        start = end_year - span
        bullets = [b.format(n=random.randint(1, 9), p=random.randint(15, 60), k=random.randint(3, 15))
                   for b in random.sample(role["work"], k=2)]
        level = "Senior " if remaining == years and years >= 5 else ""
        jobs.append(f"{level}{role['title']} | {random.choice(COMPANIES)} | {start} - {'Present' if end_year == 2026 else end_year}\n"
                    + "\n".join(f"- {b}" for b in bullets))
        remaining -= span
        end_year = start
    grad = 2026 - years - random.choice([0, 1])
    text = f"""{name}
{role['title']}
Email: {name.lower().replace(' ', '.')}@example.com | Phone: +91-90000-{10000 + i:05d} | Location: {random.choice(['Bengaluru', 'Pune', 'Hyderabad', 'Chennai', 'Gurugram', 'Mumbai'])}

SUMMARY
{role['title']} with {years} years of experience. Skilled in {', '.join(skills[:4])}.

SKILLS
{', '.join(skills)}

EXPERIENCE
{chr(10).join(jobs)}

EDUCATION
{random.choice(DEGREES)} | {random.choice(COLLEGES)} | {grad}

PROJECTS
- {random.choice(role['work']).format(n=2, p=30, k=4)} (personal project)
"""
    return name, text, skills


JDS = {
    "jd_senior_python_backend.txt": ("backend_python", 5, ["Python", "PostgreSQL"], """Senior Backend Engineer (Python)
We are hiring a senior backend engineer to build high-throughput APIs.
Requirements:
- 5+ years Python experience
- Strong with FastAPI or Django and PostgreSQL
- Experience with Redis, Docker and REST API design
Nice to have: Celery, Kafka, AWS"""),
    "jd_react_frontend.txt": ("frontend_react", 3, ["React", "TypeScript"], """Frontend Engineer (React)
Build delightful web experiences for millions of users.
Requirements:
- 3+ years React experience
- TypeScript, Redux, modern CSS
Nice to have: Next.js, Jest, design systems"""),
    "jd_ml_engineer_nlp.txt": ("ml_engineer", 3, ["Python", "Machine Learning", "PyTorch"], """Machine Learning Engineer, NLP
Work on NLP and LLM-powered products.
Requirements:
- 3+ years Machine Learning experience
- Python, PyTorch, NLP, Hugging Face
Nice to have: LangChain, MLflow, vector databases"""),
    "jd_data_engineer.txt": ("data_engineer", 2, ["Apache Spark", "Airflow", "SQL"], """Data Engineer
Own our batch and streaming data platform.
Requirements:
- 2+ years data engineering experience
- Apache Spark, Airflow, SQL, ETL
Nice to have: Kafka, Snowflake, dbt"""),
    "jd_devops_kubernetes.txt": ("devops", 5, ["Kubernetes", "Terraform", "AWS"], """Senior DevOps Engineer
Run our cloud infrastructure on AWS.
Requirements:
- 5+ years DevOps experience
- Kubernetes, Terraform, AWS, CI/CD
Nice to have: Prometheus, Grafana, Helm"""),
    "jd_java_microservices.txt": ("java_backend", 3, ["Java", "Spring Boot"], """Java Backend Developer
Build payment microservices.
Requirements:
- 3+ years Java experience
- Spring Boot, Microservices, MySQL, REST APIs
Nice to have: Kafka, Docker, Kubernetes"""),
}


def main():
    res_dir = os.path.join(ROOT, "resumes")
    jd_dir = os.path.join(ROOT, "job_descriptions")
    os.makedirs(res_dir, exist_ok=True)
    os.makedirs(jd_dir, exist_ok=True)
    people = []
    for i, (role, years) in enumerate(PLAN):
        name, text, skills = make_resume(i, role, years)
        fname = name.lower().replace(" ", "_") + ".txt"
        with open(os.path.join(res_dir, fname), "w") as f:
            f.write(text)
        people.append({"file": fname, "name": name, "role": role, "years": years, "skills": skills})
    truth = {}
    for jd_file, (role, min_years, must, text) in JDS.items():
        with open(os.path.join(jd_dir, jd_file), "w") as f:
            f.write(text + "\n")
        truth[jd_file] = {
            "relevant": [p["file"] for p in people if p["role"] == role],
            "qualified": [p["file"] for p in people if p["role"] == role and p["years"] >= min_years],
        }
    with open(os.path.join(ROOT, "dataset_index.json"), "w") as f:
        json.dump(people, f, indent=2)
    with open(os.path.join(ROOT, "ground_truth.json"), "w") as f:
        json.dump(truth, f, indent=2)
    print(f"Wrote {len(people)} resumes and {len(JDS)} job descriptions to {ROOT}")


if __name__ == "__main__":
    main()
