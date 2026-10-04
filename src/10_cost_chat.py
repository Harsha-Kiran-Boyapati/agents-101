import os

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def chat(messages):
    response = requests.post(
        OPENROUTER_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model, "messages": messages},
    )
    return response.json()


messages = [
    {"role": "system", "content": "You are a helpful assistant. Keep answers to one or two sentences."},
]
total = 0

while True:
    text = input("you: ")
    if text == "quit":
        break
    messages.append({"role": "user", "content": text})

    data = chat(messages)
    reply = data["choices"][0]["message"]["content"]
    messages.append({"role": "assistant", "content": reply})

    usage = data["usage"]
    total = total + usage["cost"]
    print("model:", reply)
    print("  ", usage["prompt_tokens"], "in,", usage["completion_tokens"], "out, $", usage["cost"], "this turn, $", round(total, 6), "so far")
