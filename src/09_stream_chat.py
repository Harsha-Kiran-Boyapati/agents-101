import json
import os

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def stream(messages):
    response = requests.post(
        OPENROUTER_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model, "messages": messages, "stream": True},
        stream=True,
    )
    answer = ""
    for line in response.iter_lines():
        line = line.decode()
        if not line.startswith("data: "):
            continue
        payload = line[len("data: "):]
        if payload == "[DONE]":
            break
        chunk = json.loads(payload)
        if not chunk["choices"]:
            continue
        delta = chunk["choices"][0]["delta"]
        if delta.get("reasoning"):
            print(".", end="", flush=True)
        if delta.get("content"):
            if answer == "":
                print()
            print(delta["content"], end="", flush=True)
            answer = answer + delta["content"]
    print()
    return answer


messages = [
    {"role": "system", "content": "You are a helpful assistant."},
]

while True:
    text = input("you: ")
    if text == "quit":
        break
    messages.append({"role": "user", "content": text})
    print("model: ", end="")
    reply = stream(messages)
    messages.append({"role": "assistant", "content": reply})
