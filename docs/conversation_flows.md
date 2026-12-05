# Conversation flows

Recorded with `python scripts/record_conversations.py` (rule-based mode, no LLM key).

## Flow 1: Natural-language search and refinement

**You:**
```
Find me candidates with React and 3+ years experience
```

**Agent:**

## Shortlist for: Custom search
Must-have: React | Nice-to-have: none | Min years: 3

1. **Kunal Bose** (82/100, 3 yrs): React
2. **Shreya Nair** (81/100, 6 yrs): React
3. **Lavanya Verma** (81/100, 5 yrs): React
4. **Tanvi Kapoor** (81/100, 3 yrs): React
5. **Yash Malhotra** (80/100, 10 yrs): React
6. **Sakshi Chopra** (80/100, 9 yrs): React
7. **Varun Patel** (80/100, 8 yrs): React
8. **Mohit Joshi** (80/100, 6 yrs): React
9. **Neha Das** (80/100, 4 yrs): React
10. **Harsh Iyer** (80/100, 4 yrs): React

**You:** also require Next.js

**Agent:**

## Shortlist for: Custom search
Must-have: Next.js, React | Nice-to-have: none | Min years: 3

1. **Shreya Nair** (81/100, 6 yrs): Next.js, React
2. **Lavanya Verma** (81/100, 5 yrs): Next.js, React
3. **Tanvi Kapoor** (81/100, 3 yrs): Next.js, React
4. **Yash Malhotra** (80/100, 10 yrs): Next.js, React
5. **Sakshi Chopra** (80/100, 9 yrs): Next.js, React
6. **Varun Patel** (80/100, 8 yrs): Next.js, React
7. **Mohit Joshi** (80/100, 6 yrs): Next.js, React
8. **Neha Das** (80/100, 4 yrs): Next.js, React
9. **Simran Rao** (79/100, 7 yrs): Next.js, React
10. **Nikhil Kulkarni** (79/100, 5 yrs): Next.js, React

**What changed:**
- Kunal Bose dropped out (missing Next.js)
- Harsh Iyer dropped out (missing Next.js)
- Simran Rao joined at #9 (79)
- Nikhil Kulkarni joined at #10 (79)

**You:** Compare the top 3 matches side by side

**Agent:**

| Candidate | Score | Years | Must-haves | Missing |
|---|---|---|---|---|
| Shreya Nair | 81 | 6 | 2/2 | - |
| Lavanya Verma | 81 | 5 | 2/2 | - |
| Tanvi Kapoor | 81 | 3 | 2/2 | - |

Shreya Nair leads with a score of 81 and 6 years. Lavanya Verma scores 81. Tanvi Kapoor scores 81.

Recommendation: **Shreya Nair**

---
## Flow 2: JD matching and ranking explanation

**You:**
```
Senior Backend Engineer (Python)
We are hiring a senior backend engineer to build high-throughput APIs.
Requirements:
- 5+ years Python experience
- Strong with FastAPI or Django and PostgreSQL
- Experience with Redis, Docker and REST API design
Nice to have: Celery, Kafka, AWS
```

**Agent:**

## Shortlist for: Senior Backend Engineer (Python)
Must-have: Python, Django, FastAPI, PostgreSQL, Redis, Docker | Nice-to-have: Kafka, Celery, AWS | Min years: 5

1. **Kavya Gupta** (95/100, 10 yrs): Django, Docker, FastAPI, PostgreSQL, Python, Redis
2. **Siddharth Reddy** (95/100, 9 yrs): Django, Docker, FastAPI, PostgreSQL, Python, Redis
3. **Ananya Pillai** (95/100, 8 yrs): Django, Docker, FastAPI, PostgreSQL, Python, Redis
4. **Dev Malhotra** (95/100, 7 yrs): Django, Docker, FastAPI, PostgreSQL, Python, Redis
5. **Pooja Chopra** (95/100, 6 yrs): Django, Docker, FastAPI, PostgreSQL, Python, Redis
6. **Vikram Patel** (95/100, 6 yrs): Django, Docker, FastAPI, PostgreSQL, Python, Redis
7. **Aditya Joshi** (95/100, 5 yrs): Django, Docker, FastAPI, PostgreSQL, Python, Redis
8. **Sneha Nair** (95/100, 5 yrs): Django, Docker, FastAPI, PostgreSQL, Python, Redis
9. **Tanvi Joshi** (56/100, 6 yrs): Python, AWS, Kafka | missing Django, Docker, FastAPI, PostgreSQL, Redis
10. **Kunal Das** (56/100, 6 yrs): Python, AWS, Kafka | missing Django, Docker, FastAPI, PostgreSQL, Redis

**You:** Why did #1 rank higher than #5?

**Agent:**

Kavya Gupta (#1, 95) ranks above Pooja Chopra (#5, 95) because of more experience (10 vs 6 years).

**You:** also require Kafka

**Agent:**

## Shortlist for: Senior Backend Engineer (Python)
Must-have: Django, Docker, FastAPI, Kafka, PostgreSQL, Python, Redis | Nice-to-have: AWS, Celery | Min years: 5

1. **Ananya Pillai** (92/100, 8 yrs): Django, Docker, FastAPI, Kafka, PostgreSQL, Python
2. **Vikram Patel** (92/100, 6 yrs): Django, Docker, FastAPI, Kafka, PostgreSQL, Python
3. **Sneha Nair** (92/100, 5 yrs): Django, Docker, FastAPI, Kafka, PostgreSQL, Python
4. **Lavanya Iyer** (58/100, 9 yrs): Kafka, Python, AWS | missing Django, Docker, FastAPI, PostgreSQL, Redis
5. **Tanvi Joshi** (58/100, 6 yrs): Kafka, Python, AWS | missing Django, Docker, FastAPI, PostgreSQL, Redis
6. **Aditi Mehta** (58/100, 5 yrs): Kafka, Python, AWS | missing Django, Docker, FastAPI, PostgreSQL, Redis
7. **Kunal Das** (57/100, 6 yrs): Kafka, Python, AWS | missing Django, Docker, FastAPI, PostgreSQL, Redis
8. **Harsh Nair** (50/100, 10 yrs): Kafka, Python | missing Django, Docker, FastAPI, PostgreSQL, Redis
9. **Manish Verma** (50/100, 5 yrs): Kafka, Python | missing Django, Docker, FastAPI, PostgreSQL, Redis
10. **Neha Kulkarni** (49/100, 7 yrs): Kafka, Python | missing Django, Docker, FastAPI, PostgreSQL, Redis

**What changed:**
- Kavya Gupta dropped out (missing Kafka)
- Siddharth Reddy dropped out (missing Kafka)
- Dev Malhotra dropped out (missing Kafka)
- Pooja Chopra dropped out (missing Kafka)
- Aditya Joshi dropped out (missing Kafka)
- Lavanya Iyer joined at #4 (58)
- Aditi Mehta joined at #6 (58)
- Harsh Nair joined at #8 (50)
- Manish Verma joined at #9 (50)
- Neha Kulkarni joined at #10 (49)
- Ananya Pillai moved up 2 places to #1
- Vikram Patel moved up 4 places to #2
- Sneha Nair moved up 5 places to #3
- Tanvi Joshi moved up 4 places to #5
- Kunal Das moved up 3 places to #7

**You:** make it 7+ years

**Agent:**

## Shortlist for: Senior Backend Engineer (Python)
Must-have: Django, Docker, FastAPI, Kafka, PostgreSQL, Python, Redis | Nice-to-have: AWS, Celery | Min years: 7

1. **Ananya Pillai** (92/100, 8 yrs): Django, Docker, FastAPI, Kafka, PostgreSQL, Python
2. **Lavanya Iyer** (58/100, 9 yrs): Kafka, Python, AWS | missing Django, Docker, FastAPI, PostgreSQL, Redis
3. **Harsh Nair** (50/100, 10 yrs): Kafka, Python | missing Django, Docker, FastAPI, PostgreSQL, Redis
4. **Nikhil Chopra** (49/100, 8 yrs): Kafka, Python | missing Django, Docker, FastAPI, PostgreSQL, Redis
5. **Neha Kulkarni** (49/100, 7 yrs): Kafka, Python | missing Django, Docker, FastAPI, PostgreSQL, Redis

**What changed:**
- Vikram Patel dropped out (only 6 years against 7+)
- Sneha Nair dropped out (only 5 years against 7+)
- Tanvi Joshi dropped out (missing Django, Docker, FastAPI, PostgreSQL, Redis; only 6 years against 7+)
- Aditi Mehta dropped out (missing Django, Docker, FastAPI, PostgreSQL, Redis; only 5 years against 7+)
- Kunal Das dropped out (missing Django, Docker, FastAPI, PostgreSQL, Redis; only 6 years against 7+)
- Manish Verma dropped out (missing Django, Docker, FastAPI, PostgreSQL, Redis; only 5 years against 7+)
- Nikhil Chopra joined at #4 (49)
- Lavanya Iyer moved up 2 places to #2
- Harsh Nair moved up 5 places to #3
- Neha Kulkarni moved up 5 places to #5

---
## Flow 3: Interview preparation

**You:**
```
Machine Learning Engineer, NLP
Work on NLP and LLM-powered products.
Requirements:
- 3+ years Machine Learning experience
- Python, PyTorch, NLP, Hugging Face
Nice to have: LangChain, MLflow, vector databases
```

**Agent:**

## Shortlist for: Machine Learning Engineer, NLP
Must-have: Python, Machine Learning, PyTorch, NLP, Hugging Face | Nice-to-have: LangChain, MLflow | Min years: 3

1. **Priya Joshi** (98/100, 5 yrs): Hugging Face, Machine Learning, NLP, PyTorch, Python, LangChain
2. **Karan Kapoor** (97/100, 4 yrs): Hugging Face, Machine Learning, NLP, PyTorch, Python, LangChain
3. **Rahul Das** (96/100, 5 yrs): Hugging Face, Machine Learning, NLP, PyTorch, Python, LangChain
4. **Aditya Rao** (94/100, 9 yrs): Hugging Face, Machine Learning, NLP, PyTorch, Python, LangChain
5. **Sneha Reddy** (93/100, 8 yrs): Hugging Face, Machine Learning, NLP, PyTorch, Python, LangChain
6. **Meera Kulkarni** (93/100, 4 yrs): Hugging Face, Machine Learning, NLP, PyTorch, Python, LangChain
7. **Ishita Patel** (92/100, 10 yrs): Hugging Face, Machine Learning, NLP, PyTorch, Python, LangChain
8. **Rohan Chopra** (92/100, 6 yrs): Hugging Face, Machine Learning, NLP, PyTorch, Python, LangChain
9. **Aarav Verma** (92/100, 3 yrs): Hugging Face, Machine Learning, NLP, PyTorch, Python, LangChain
10. **Nisha Iyer** (91/100, 6 yrs): Hugging Face, Machine Learning, NLP, PyTorch, Python, LangChain

**You:** interview questions for #1

**Agent:**

Screening questions for Priya Joshi:
1. How do you detect and handle data leakage when training a model?
2. How would you build a classifier for short, noisy text with little labelled data?
3. Describe how you would debug a PyTorch model whose loss does not decrease.
4. Your resume says: "Trained and deployed NLP models with PyTorch and Hugging Face for 2M documents". What was your exact role, and what would you do differently?
5. Tell me about the hardest production issue you handled in your 5 years.

**You:** details on #3

**Agent:**

**Rahul Das** (96/100): HIRE
Strengths:
- Has must-have skills: Hugging Face, Machine Learning, NLP, PyTorch, Python
- Bonus skills: LangChain, MLflow
- Quantified impact: Trained and deployed NLP models with PyTorch and Hugging Face for 7M documents; Trained and deployed NLP models with PyTorch and Hugging Face for 2M documents
- Has held a senior title
Gaps:
- none

---
## Flow 4: Multi-round screening

**You:**
```
Java Backend Developer
Build payment microservices.
Requirements:
- 3+ years Java experience
- Spring Boot, Microservices, MySQL, REST APIs
Nice to have: Kafka, Docker, Kubernetes
```

**Agent:**

## Shortlist for: Java Backend Developer
Must-have: Java, Spring Boot, Microservices, MySQL, REST APIs | Nice-to-have: Kafka, Docker, Kubernetes | Min years: 3

1. **Shreya Gupta** (98/100, 4 yrs): Java, Microservices, MySQL, REST APIs, Spring Boot, Docker
2. **Amit Joshi** (96/100, 10 yrs): Java, Microservices, MySQL, REST APIs, Spring Boot, Docker
3. **Aditi Kapoor** (93/100, 9 yrs): Java, Microservices, MySQL, REST APIs, Spring Boot, Docker
4. **Manish Iyer** (93/100, 8 yrs): Java, Microservices, MySQL, REST APIs, Spring Boot, Docker
5. **Harsh Reddy** (93/100, 3 yrs): Java, Microservices, MySQL, REST APIs, Spring Boot, Docker
6. **Riya Das** (92/100, 6 yrs): Java, Microservices, MySQL, REST APIs, Spring Boot, Docker
7. **Divya Verma** (91/100, 7 yrs): Java, Microservices, MySQL, REST APIs, Spring Boot, Kafka
8. **Simran Menon** (91/100, 5 yrs): Java, Microservices, MySQL, REST APIs, Spring Boot, Kafka
9. **Yash Sharma** (86/100, 6 yrs): Java, Microservices, MySQL, REST APIs, Spring Boot, Kafka
10. **Siddharth Mehta** (86/100, 5 yrs): Java, Microservices, MySQL, REST APIs, Spring Boot, Kafka

**You:** run the multi-round screening

**Agent:**

**Round 1:** screened 102 resumes and kept the top 10.
**Round 2:** deep analysis of each.
**Round 3:** recommendations:

- **HIRE**: Shreya Gupta (98). Strengths: Has must-have skills: Java, Microservices, MySQL, REST APIs, Spring Boot; Bonus skills: Docker, Kafka, Kubernetes. Gaps: none.
- **HIRE**: Amit Joshi (96). Strengths: Has must-have skills: Java, Microservices, MySQL, REST APIs, Spring Boot; Bonus skills: Docker, Kafka, Kubernetes. Gaps: none.
- **HIRE**: Aditi Kapoor (93). Strengths: Has must-have skills: Java, Microservices, MySQL, REST APIs, Spring Boot; Bonus skills: Docker, Kafka. Gaps: none.
- **HIRE**: Manish Iyer (93). Strengths: Has must-have skills: Java, Microservices, MySQL, REST APIs, Spring Boot; Bonus skills: Docker, Kafka. Gaps: none.
- **HIRE**: Harsh Reddy (93). Strengths: Has must-have skills: Java, Microservices, MySQL, REST APIs, Spring Boot; Bonus skills: Docker, Kafka. Gaps: none.
- **HIRE**: Riya Das (92). Strengths: Has must-have skills: Java, Microservices, MySQL, REST APIs, Spring Boot; Bonus skills: Docker, Kafka. Gaps: none.
- **HIRE**: Divya Verma (91). Strengths: Has must-have skills: Java, Microservices, MySQL, REST APIs, Spring Boot; Bonus skills: Kafka, Kubernetes. Gaps: none.
- **HIRE**: Simran Menon (91). Strengths: Has must-have skills: Java, Microservices, MySQL, REST APIs, Spring Boot; Bonus skills: Kafka, Kubernetes. Gaps: none.
- **HIRE**: Yash Sharma (86). Strengths: Has must-have skills: Java, Microservices, MySQL, REST APIs, Spring Boot; Bonus skills: Kafka. Gaps: none.
- **HIRE**: Siddharth Mehta (86). Strengths: Has must-have skills: Java, Microservices, MySQL, REST APIs, Spring Boot; Bonus skills: Kafka. Gaps: none.

---
## Flow 5: Switching searches mid-conversation

**You:**
```
Data Engineer
Own our batch and streaming data platform.
Requirements:
- 2+ years data engineering experience
- Apache Spark, Airflow, SQL, ETL
Nice to have: Kafka, Snowflake, dbt
```

**Agent:**

## Shortlist for: Data Engineer
Must-have: SQL, Apache Spark, Airflow, ETL | Nice-to-have: Kafka, Snowflake, dbt | Min years: 2

1. **Nikhil Chopra** (100/100, 8 yrs): Airflow, Apache Spark, ETL, SQL, Kafka, Snowflake
2. **Neha Kulkarni** (100/100, 7 yrs): Airflow, Apache Spark, ETL, SQL, Kafka, Snowflake
3. **Tanvi Joshi** (100/100, 6 yrs): Airflow, Apache Spark, ETL, SQL, Kafka, Snowflake
4. **Kunal Das** (100/100, 6 yrs): Airflow, Apache Spark, ETL, SQL, Kafka, Snowflake
5. **Aditi Mehta** (100/100, 5 yrs): Airflow, Apache Spark, ETL, SQL, Kafka, Snowflake
6. **Manish Verma** (100/100, 5 yrs): Airflow, Apache Spark, ETL, SQL, Kafka, Snowflake
7. **Divya Sharma** (100/100, 4 yrs): Airflow, Apache Spark, ETL, SQL, Kafka, Snowflake
8. **Amit Kapoor** (100/100, 4 yrs): Airflow, Apache Spark, ETL, SQL, Kafka, Snowflake
9. **Riya Bose** (100/100, 3 yrs): Airflow, Apache Spark, ETL, SQL, Kafka, Snowflake
10. **Simran Patel** (100/100, 2 yrs): Airflow, Apache Spark, ETL, SQL, Kafka, Snowflake

**You:** Find me candidates with Kubernetes and Terraform

**Agent:**

## Shortlist for: Custom search
Must-have: Kubernetes, Terraform | Nice-to-have: none | Min years: 0

1. **Priya Rao** (92/100, 8 yrs): Kubernetes, Terraform
2. **Karan Joshi** (92/100, 7 yrs): Kubernetes, Terraform
3. **Kavya Kapoor** (92/100, 6 yrs): Kubernetes, Terraform
4. **Aarav Iyer** (92/100, 6 yrs): Kubernetes, Terraform
5. **Arjun Reddy** (92/100, 2 yrs): Kubernetes, Terraform
6. **Pallavi Bose** (91/100, 5 yrs): Kubernetes, Terraform
7. **Mohit Rao** (87/100, 1 yrs): Kubernetes, Terraform
8. **Sakshi Malhotra** (86/100, 2 yrs): Kubernetes, Terraform
9. **Sneha Gupta** (86/100, 2 yrs): Kubernetes, Terraform
10. **Rohan Malhotra** (86/100, 1 yrs): Kubernetes, Terraform

**You:** drop Terraform

**Agent:**

## Shortlist for: Custom search
Must-have: Kubernetes | Nice-to-have: none | Min years: 0

1. **Priya Rao** (92/100, 8 yrs): Kubernetes
2. **Karan Joshi** (92/100, 7 yrs): Kubernetes
3. **Kavya Kapoor** (92/100, 6 yrs): Kubernetes
4. **Aarav Iyer** (92/100, 6 yrs): Kubernetes
5. **Arjun Reddy** (92/100, 2 yrs): Kubernetes
6. **Pallavi Bose** (91/100, 5 yrs): Kubernetes
7. **Mohit Rao** (87/100, 1 yrs): Kubernetes
8. **Sakshi Malhotra** (86/100, 2 yrs): Kubernetes
9. **Sneha Gupta** (86/100, 2 yrs): Kubernetes
10. **Rohan Malhotra** (86/100, 1 yrs): Kubernetes

**What changed:**
- Same candidates, with only small shifts in order.

**You:** exit

**Agent:**

Session ended. The latest report is saved in reports/latest_report.md.

---
