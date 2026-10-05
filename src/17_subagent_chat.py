import json
import os

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

WORKSPACE = os.path.abspath("workspace")

read_file_tool = {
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
}

delegate_tool = {
    "type": "function",
    "function": {
        "name": "delegate",
        "description": "Hand a task about the files in the workspace to a helper who can read them. The helper sees only the task you write, so include everything it needs, such as the file name. Returns the helper's answer.",
        "parameters": {
            "type": "object",
            "properties": {
                "task": {"type": "string", "description": "The task, written so it can be done without any other context."},
            },
            "required": ["task"],
        },
    },
}


def chat(messages, tools):
    response = requests.post(
        OPENROUTER_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model, "messages": messages, "tools": tools},
    )
    return response.json()


def safe_path(name):
    path = os.path.abspath(os.path.join(WORKSPACE, name))
    if path != WORKSPACE and not path.startswith(WORKSPACE + os.sep):
        raise ValueError("that path is outside the workspace")
    return path


def run_round(messages, tools):
    data = chat(messages, tools)
    message = data["choices"][0]["message"]
    messages.append(message)
    if message.get("tool_calls"):
        for call in message["tool_calls"]:
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": run_tool(call)})
        data = chat(messages, tools)
        message = data["choices"][0]["message"]
        messages.append(message)
    return message, data["usage"]


def subagent(task):
    messages = [
        {"role": "system", "content": "You answer questions about files in the workspace. Use the read_file tool to read them. Reply with the answer only."},
        {"role": "user", "content": task},
    ]
    message, usage = run_round(messages, [read_file_tool])
    print("  [ subagent read", usage["prompt_tokens"], "input tokens ]")
    return message["content"]


def run_tool(call):
    name = call["function"]["name"]
    arguments = json.loads(call["function"]["arguments"])
    try:
        if name == "read_file":
            with open(safe_path(arguments["path"])) as file:
                return file.read()
        if name == "delegate":
            print("  [ delegating:", arguments["task"], "]")
            return subagent(arguments["task"])
        return "Error: there is no tool called " + name
    except Exception as error:
        return "Error: " + str(error)


messages = [
    {"role": "system", "content": "You are a helpful assistant. Keep answers short. To answer a question about a file, delegate once, asking for everything you need in that one task, then answer from the result."},
]

while True:
    text = input("you: ")
    if text == "quit":
        break
    messages.append({"role": "user", "content": text})
    message, usage = run_round(messages, [delegate_tool])
    if message.get("tool_calls"):
        print("model: (asked for more tools; this program only runs one round)")
        messages.pop()
    else:
        print("model:", message["content"])
        print("  [ main conversation read", usage["prompt_tokens"], "input tokens ]")
