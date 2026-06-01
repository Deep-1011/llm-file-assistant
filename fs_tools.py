# fs_tools.py

import os
from datetime import datetime
from PyPDF2 import PdfReader
from docx import Document


def read_file(filepath: str) -> dict:
    if not os.path.exists(filepath):
        filepath = os.path.join("resumes", filepath)
    
    try:
        ext = os.path.splitext(filepath)[1].lower()

        content = ""

        if ext == ".txt":
            with open(filepath, "r", encoding="utf-8") as file:
                content = file.read()

        elif ext == ".pdf":
            reader = PdfReader(filepath)

            for page in reader.pages:
                content += page.extract_text() + "\n"

        elif ext == ".docx":
            doc = Document(filepath)

            for para in doc.paragraphs:
                content += para.text + "\n"

        else:
            return {
                "success": False,
                "error": "Unsupported file type"
            }

        metadata = {
            "filename": os.path.basename(filepath),
            "size_bytes": os.path.getsize(filepath),
            "modified_time": str(
                datetime.fromtimestamp(
                    os.path.getmtime(filepath)
                )
            )
        }

        return {
            "success": True,
            "content": content,
            "metadata": metadata
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def list_files(directory: str, extension: str = None) -> list:
    try:
        files_data = []

        for filename in os.listdir(directory):

            filepath = os.path.join(directory, filename)

            if os.path.isfile(filepath):

                if extension and not filename.endswith(extension):
                    continue

                files_data.append({
                    "name": filename,
                    "size_bytes": os.path.getsize(filepath),
                    "modified_date": str(
                        datetime.fromtimestamp(
                            os.path.getmtime(filepath)
                        )
                    )
                })

        return files_data

    except Exception as e:
        return [{"error": str(e)}]


def write_file(filepath: str, content: str) -> dict:
    try:
        os.makedirs(os.path.dirname(filepath), exist_ok=True)

        with open(filepath, "w", encoding="utf-8") as file:
            file.write(content)

        return {
            "success": True,
            "message": f"File written to {filepath}"
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def search_in_file(filepath: str, keyword: str) -> dict:
    if not os.path.exists(filepath):
        filepath = os.path.join("resumes", filepath)

    try:
        result = read_file(filepath)

        if not result["success"]:
            return result

        content = result["content"]

        keyword_lower = keyword.lower()
        content_lower = content.lower()

        matches = []

        start = 0

        while True:

            index = content_lower.find(keyword_lower, start)

            if index == -1:
                break

            context_start = max(0, index - 40)
            context_end = min(len(content), index + 40)

            matches.append(
                content[context_start:context_end]
            )

            start = index + len(keyword)

        return {
            "success": True,
            "keyword": keyword,
            "matches_found": len(matches),
            "matches": matches
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }