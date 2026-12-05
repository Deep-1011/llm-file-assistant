"""CLI chat interface for the matching agent.

python chat.py                                  # start with a natural-language request
python chat.py data/job_descriptions/jd_react_frontend.txt
"""
import sys

import agent_tools
from matching_agent import HELP, MatchingAgent


def main():
    agent = MatchingAgent()
    if len(sys.argv) > 1:
        first = agent_tools.hub().call("filesystem", "read_file", {"path": sys.argv[1]})["content"]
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
    agent_tools.hub().close()


if __name__ == "__main__":
    main()
