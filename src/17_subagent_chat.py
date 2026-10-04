import json
import os

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

todos_tool = {
    "type": "function",
    "function": {
        "name": "get_todos",
        "description": "Get the whole to-do list, as JSON. Each to-do has a userId, an id, a title and whether it is completed.",
        "parameters": {"type": "object", "properties": {}},
    },
}

delegate_tool = {
    "type": "function",
    "function": {
        "name": "delegate",
        "description": "Hand a task about the to-do list to a helper who can read the list. The helper sees only the task you write, so include everything it needs. Returns the helper's answer.",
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
        {"role": "system", "content": "You answer questions about a to-do list. Use the get_todos tool to read it. Reply with the answer only."},
        {"role": "user", "content": task},
    ]
    message, usage = run_round(messages, [todos_tool])
    print("  [ subagent read", usage["prompt_tokens"], "input tokens ]")
    return message["content"]


def run_tool(call):
    name = call["function"]["name"]
    arguments = json.loads(call["function"]["arguments"])
    if name == "get_todos":
        return requests.get("https://jsonplaceholder.typicode.com/todos").text
    if name == "delegate":
        print("  [ delegating:", arguments["task"], "]")
        return subagent(arguments["task"])
    return "Error: there is no tool called " + name


messages = [
    {"role": "system", "content": "You are a helpful assistant. Keep answers short."},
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
