from fs_tools import *

print(read_file("resumes/resume_john.txt"))

print(list_files("resumes"))

print(search_in_file(
    "resumes/resume_john.txt",
    "python"
))