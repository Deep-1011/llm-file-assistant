"""Run the 5 test conversation flows and write the transcripts to docs/conversation_flows.md."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from matching_agent import MatchingAgent  # noqa: E402

FLOWS = [
    ("Natural-language search and refinement", "Find me candidates with React and 3+ years experience",
     ["also require Next.js", "Compare the top 3 matches side by side"]),
    ("JD matching and ranking explanation", "@jd_senior_python_backend.txt",
     ["Why did #1 rank higher than #5?", "also require Kafka", "make it 7+ years"]),
    ("Interview preparation", "@jd_ml_engineer_nlp.txt",
     ["interview questions for #1", "details on #3"]),
    ("Multi-round screening", "@jd_java_microservices.txt", ["run the multi-round screening"]),
    ("Switching searches mid-conversation", "@jd_data_engineer.txt",
     ["Find me candidates with Kubernetes and Terraform", "drop Terraform", "exit"]),
]


def main():
    out = ["# Conversation flows", "", "Recorded with `python scripts/record_conversations.py` (rule-based mode, no LLM key).", ""]
    for i, (title, first, turns) in enumerate(FLOWS, 1):
        if first.startswith("@"):
            first = open(f"data/job_descriptions/{first[1:]}").read()
        agent = MatchingAgent(f"flow{i}")
        out += [f"## Flow {i}: {title}", "", "**You:**", "```", first.strip(), "```", "", "**Agent:**", "", agent.start(first), ""]
        for t in turns:
            out += [f"**You:** {t}", "", "**Agent:**", "", agent.send(t), ""]
        out.append("---")
    os.makedirs("docs", exist_ok=True)
    with open("docs/conversation_flows.md", "w") as f:
        f.write("\n".join(out) + "\n")
    print("wrote docs/conversation_flows.md")


if __name__ == "__main__":
    main()
