import os
import time

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

RETRY = [408, 429, 500, 502, 503, 504]


def send(url, body):
    problem = ""
    for attempt in range(4):
        if attempt > 0:
            wait = 2 ** attempt
            print("Retrying in", wait, "seconds after:", problem)
            time.sleep(wait)
        try:
            response = requests.post(
                url,
                headers={"Authorization": f"Bearer {api_key}"},
                json=body,
                timeout=120,
            )
        except requests.exceptions.RequestException as error:
            problem = type(error).__name__
            continue
        if response.status_code == 200:
            return response.json()
        problem = str(response.status_code) + " " + response.text
        if response.status_code not in RETRY:
            break
    raise RuntimeError(problem)


messages = [
    {"role": "system", "content": "You are a helpful assistant. Keep answers to one or two sentences."},
]

while True:
    text = input("you: ")
    if text == "quit":
        break
    messages.append({"role": "user", "content": text})
    try:
        data = send(OPENROUTER_URL, {"model": model, "messages": messages})
    except RuntimeError as error:
        print("The request failed:", error)
        messages.pop()
        continue
    reply = data["choices"][0]["message"]["content"]
    messages.append({"role": "assistant", "content": reply})
    print("model:", reply)
