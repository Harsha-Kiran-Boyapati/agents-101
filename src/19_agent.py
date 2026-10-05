import json
import os
import sys
import time

import requests
from dotenv import load_dotenv

from file_tools import run_tool, tools

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

os.makedirs("sessions", exist_ok=True)


def chat(messages):
    response = requests.post(
        OPENROUTER_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model, "messages": messages, "tools": tools},
    )
    return response.json()


def session_path(session_id):
    return os.path.join("sessions", session_id + ".jsonl")


def add_event(session_id, event):
    event["time"] = time.time()
    with open(session_path(session_id), "a") as file:
        file.write(json.dumps(event) + "\n")


def load_events(session_id):
    if not os.path.exists(session_path(session_id)):
        return []
    events = []
    with open(session_path(session_id)) as file:
        for line in file:
            events.append(json.loads(line))
    return events


def to_messages(events):
    messages = [{"role": "system", "content": "You are a helpful assistant. You work in a workspace folder. Keep your final answers short."}]
    for event in events:
        if event["type"] == "user_message":
            messages.append({"role": "user", "content": event["text"]})
        if event["type"] == "llm_call":
            messages.append(event["message"])
        if event["type"] == "tool_result":
            messages.append({"role": "tool", "tool_call_id": event["tool_call_id"], "content": event["result"]})
    return messages


def run_turn(session_id, text):
    add_event(session_id, {"type": "user_message", "text": text})
    while True:
        data = chat(to_messages(load_events(session_id)))
        message = data["choices"][0]["message"]
        add_event(session_id, {"type": "llm_call", "model": data["model"], "message": message, "usage": data["usage"]})

        if not message.get("tool_calls"):
            return message["content"]

        for call in message["tool_calls"]:
            result = run_tool(call)
            print("  [", call["function"]["name"], call["function"]["arguments"], "->", result[:40].replace("\n", " "), "]")
            add_event(session_id, {"type": "tool_result", "tool_call_id": call["id"], "name": call["function"]["name"], "result": result})


if len(sys.argv) < 2:
    print("Usage: uv run 19_agent.py <session name>")
    sys.exit()

session_id = sys.argv[1]
count = len(load_events(session_id))
if count == 0:
    print("Starting session", session_id)
else:
    print("Resuming session", session_id, "with", count, "events")

while True:
    text = input("you: ")
    if text == "quit":
        break
    print("model:", run_turn(session_id, text))
