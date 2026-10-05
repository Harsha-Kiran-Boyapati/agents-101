import json
import os

WORKSPACE = os.path.abspath("workspace")
os.makedirs(WORKSPACE, exist_ok=True)

tools = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List the files in the workspace folder.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a text file from the workspace folder and return its contents. Use this whenever the user asks about a file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "The file's name, such as notes.txt, inside the workspace folder.",
                    },
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write text to a file in the workspace folder. If the file already exists, it is replaced.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "The file's name, such as notes.txt, inside the workspace folder.",
                    },
                    "content": {"type": "string", "description": "The full text to write to the file."},
                },
                "required": ["path", "content"],
            },
        },
    },
]


def safe_path(name):
    path = os.path.abspath(os.path.join(WORKSPACE, name))
    if path != WORKSPACE and not path.startswith(WORKSPACE + os.sep):
        raise ValueError("that path is outside the workspace")
    return path


def list_files():
    names = sorted(os.listdir(WORKSPACE))
    if not names:
        return "The workspace is empty."
    return "\n".join(names)


def read_file(path):
    with open(safe_path(path)) as file:
        return file.read()


def write_file(path, content):
    with open(safe_path(path), "w") as file:
        file.write(content)
    return "Wrote " + str(len(content)) + " characters to " + path


def run_tool(call):
    name = call["function"]["name"]
    arguments = json.loads(call["function"]["arguments"])
    try:
        if name == "list_files":
            return list_files()
        if name == "read_file":
            return read_file(arguments["path"])
        if name == "write_file":
            return write_file(arguments["path"], arguments["content"])
        return "Error: there is no tool called " + name
    except Exception as error:
        return "Error: " + str(error)
