# # llm_file_assistant.py
import os

from groq import Groq
from dotenv import load_dotenv

from fs_tools import (
    read_file,
    list_files,
    write_file,
    search_in_file
)

load_dotenv()

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

print("LLM File Assistant Started!")
print("Type 'exit' to quit.\n")


while True:

    user_input = input("You: ")

    if user_input.lower() == "exit":
        break

    # -----------------------------
    # LIST FILES
    # -----------------------------
    elif "list" in user_input.lower():

        result = list_files("resumes")

        print("\nAssistant:")

        for file in result:
            print("-", file["name"])

        print()

    # -----------------------------
    # READ FILE
    # -----------------------------
    elif "read" in user_input.lower():

        words = user_input.split()

        filename = words[-1]

        filepath = os.path.join(
            "resumes",
            filename
        )

        result = read_file(filepath)

        print("\nAssistant:")

        if result["success"]:
            print(result["content"])

        else:
            print(result["error"])

        print()

    # -----------------------------
    # SEARCH KEYWORD
    # -----------------------------
    elif "find resumes mentioning" in user_input.lower():

        keyword = (
            user_input.lower()
            .replace(
                "find resumes mentioning",
                ""
            )
            .strip()
        )

        files = list_files("resumes")

        matching_files = []

        for file in files:

            filepath = os.path.join(
                "resumes",
                file["name"]
            )

            search_result = search_in_file(
                filepath,
                keyword
            )

            if (
                search_result["success"]
                and search_result["matches_found"] > 0
            ):
                matching_files.append(
                    file["name"]
                )

        print("\nAssistant:")

        if matching_files:

            print(
                f"Resumes mentioning '{keyword}':"
            )

            for file in matching_files:
                print("-", file)

        else:
            print("No matching resumes found.")

        print()

    # -----------------------------
    # CREATE SUMMARY
    # -----------------------------
    elif "create summary" in user_input.lower():

        words = user_input.split()

        filename = words[-1]

        filepath = os.path.join(
            "resumes",
            filename
        )

        result = read_file(filepath)

        if not result["success"]:

            print("\nAssistant:")
            print(result["error"])
            continue

        resume_content = result["content"]

        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a helpful assistant "
                        "that summarizes resumes."
                    )
                },
                {
                    "role": "user",
                    "content": (
                        f"Summarize this resume:\n\n"
                        f"{resume_content}"
                    )
                }
            ]
        )

        summary = (
            response
            .choices[0]
            .message.content
        )

        summary_filename = (
            filename.replace(
                ".txt",
                "_summary.txt"
            )
        )

        summary_path = os.path.join(
            "summaries",
            summary_filename
        )

        write_file(
            summary_path,
            summary
        )

        print("\nAssistant:")
        print(
            f"Summary created: {summary_path}"
        )
        print()

    # -----------------------------
    # DEFAULT CHAT
    # -----------------------------
    else:

        response = client.chat.completions.create(
            # model="llama3-70b-8192",
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "user",
                    "content": user_input
                }
            ]
        )

        print("\nAssistant:")
        print(
            response
            .choices[0]
            .message.content
        )
        print()