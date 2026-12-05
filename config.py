import os
from dotenv import load_dotenv

load_dotenv()

RESUME_DIR = os.getenv("RESUME_DIR", "data/resumes")
CHROMA_DIR = os.getenv("CHROMA_DIR", "chroma_db")
COLLECTION = os.getenv("CHROMA_COLLECTION", "resumes")
# Groq is optional. Without a key, metadata extraction and reasoning use rule-based fallbacks.
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
