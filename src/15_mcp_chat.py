import json
import os
import subprocess
import sys

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

counter = {"requests": 0}


def rpc(server, method, params):
    counter["requests"] = counter["requests"] + 1
    message = {"jsonrpc": "2.0", "id": counter["requests"], "method": method, "params": params}
    server.stdin.write(json.dumps(message) + "\n")
    server.stdin.flush()
    return json.loads(server.stdout.readline())["result"]


def connect(script):
    server = subprocess.Popen(
        [sys.executable, script],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    rpc(server, "initialize", {
        "protocolVersion": "2025-11-25",
        "capabilities": {},
        "clientInfo": {"name": "agents-101", "version": "1.0"},
    })
    server.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
    server.stdin.flush()
    return server


tools = []
server_for = {}
for script in ["14_files_server.py", "14_time_server.py"]:
    server = connect(script)
    for tool in rpc(server, "tools/list", {})["tools"]:
        tools.append({
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["inputSchema"],
            },
        })
        server_for[tool["name"]] = server


def chat(messages):
    response = requests.post(
        OPENROUTER_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model, "messages": messages, "tools": tools},
    )
    return response.json()


def run_tool(call):
    name = call["function"]["name"]
    arguments = json.loads(call["function"]["arguments"])
    result = rpc(server_for[name], "tools/call", {"name": name, "arguments": arguments})
    text = ""
    for piece in result["content"]:
        if piece["type"] == "text":
            text = text + piece["text"]
    return text


print("Tools:", ", ".join(server_for))

messages = [
    {"role": "system", "content": "You are a helpful assistant. Keep answers to one or two sentences."},
]

while True:
    text = input("you: ")
    if text == "quit":
        break
    messages.append({"role": "user", "content": text})

    message = chat(messages)["choices"][0]["message"]
    messages.append(message)

    if message.get("tool_calls"):
        for call in message["tool_calls"]:
            result = run_tool(call)
            print("  [", call["function"]["name"], call["function"]["arguments"], "->", result[:40].replace("\n", " "), "]")
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
        message = chat(messages)["choices"][0]["message"]
        messages.append(message)

    if message.get("tool_calls"):
        print("model: (asked for more tools; this program only runs one round)")
        messages.pop()
    else:
        print("model:", message["content"])
