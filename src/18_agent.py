import os

import requests
from dotenv import load_dotenv

from file_tools import run_tool, tools

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def chat(messages):
    response = requests.post(
        OPENROUTER_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model, "messages": messages, "tools": tools},
    )
    return response.json()


messages = [
    {"role": "system", "content": "You are a helpful assistant. You work in a workspace folder. Keep your final answers short."},
]

while True:
    text = input("you: ")
    if text == "quit":
        break
    messages.append({"role": "user", "content": text})

    llm_calls = 0
    while True:
        data = chat(messages)
        message = data["choices"][0]["message"]
        messages.append(message)
        llm_calls = llm_calls + 1

        if not message.get("tool_calls"):
            break

        for call in message["tool_calls"]:
            result = run_tool(call)
            print("  [ LLM call", llm_calls, call["function"]["name"], call["function"]["arguments"], "->", result[:40].replace("\n", " "), "]")
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

    print("model:", message["content"])
