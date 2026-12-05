"""CLI chat interface for the matching agent.

python chat.py                                  # start with a natural-language request
python chat.py data/job_descriptions/jd_react_frontend.txt
"""
import sys

from fs_tools import read_file
from matching_agent import HELP, MatchingAgent


def main():
    agent = MatchingAgent()
    if len(sys.argv) > 1:
        r = read_file(sys.argv[1])
        if not r["success"]:
            raise SystemExit(r["error"])
        first = r["content"]
    else:
        print("Profile matching agent. " + HELP + "\n")
        first = input("You: ").strip()
    print("\nAgent:\n" + agent.start(first) + "\n")
    while not agent.finished:
        try:
            msg = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if msg:
            print("\nAgent:\n" + agent.send(msg) + "\n")


if __name__ == "__main__":
    main()
