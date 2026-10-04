# Lesson 11: API errors and rate limits

## The idea

Every program so far assumes the request works. When it doesn't, the response holds an error instead of `choices`, and the program stops with `KeyError: 'choices'`. If the chat program from Lesson 7 hits one bad request, the whole conversation is lost.

Requests fail for two kinds of reason:

- **Something is wrong with the request.** A misspelled model name, a bad key, no credit left. Sending it again gives the same error, so the fix is to change the request.
- **Something went wrong on the way.** The server is busy, a provider failed, the network dropped. The same request may well work a few seconds later, so the fix is to try again.

A program that talks to an LLM needs to tell the two apart: report the first kind, and retry the second.

## Try it

In the `src` folder, start a notebook called `11_api_errors`. In the first cell:

```python
import os
import time

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

hello = [{"role": "user", "content": "Say hi."}]
```

### Breaking the request

Break a request on purpose, one way at a time. First, a model that does not exist:

```python
response = requests.post(
    OPENROUTER_URL,
    headers={"Authorization": f"Bearer {api_key}"},
    json={"model": "deepseek/no-such-model", "messages": hello},
)
print(response.status_code)
print(response.json())
```

You see:

```
400
{'error': {'message': 'deepseek/no-such-model is not a valid model ID', 'code': 400}, 'user_id': '...'}
```

The status code says what kind of failure it is, and `error` has a message saying exactly what was wrong. Now a wrong key, and a temperature out of range:

```python
response = requests.post(
    OPENROUTER_URL,
    headers={"Authorization": "Bearer sk-or-v1-wrong"},
    json={"model": model, "messages": hello},
)
print(response.status_code, response.json()["error"]["message"])

response = requests.post(
    OPENROUTER_URL,
    headers={"Authorization": f"Bearer {api_key}"},
    json={"model": model, "messages": hello, "temperature": 5},
)
print(response.status_code, response.json()["error"]["message"])
```

You see:

```
401 User not found.
400 Expected temperature to be at most 2, received 5
```

These are the status codes you will meet:

| Code | Means | Try again? |
|---|---|---|
| `400` | The request is wrong: a bad model name, a bad parameter, a missing field | No, fix the request |
| `401` | The key is wrong or missing | No, fix the key |
| `402` | No credit left | No, add credit |
| `408` | The request took too long | Yes |
| `429` | Too many requests: you hit a **rate limit**, a cap on how many requests you may send in a given time | Yes, after waiting |
| `500`, `502`, `503`, `504` | The server or the provider behind it failed | Yes |

Rate limits are rare on paid models and common on free ones, which allow only a few requests a minute.

### Waiting forever

A request can also fail without any status code: the network drops, or the server never answers. `requests` waits for an answer as long as it takes, unless you give it a `timeout` in seconds. Give it a timeout too short for any model:

```python
try:
    requests.post(
        OPENROUTER_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model, "messages": hello},
        timeout=0.5,
    )
except requests.exceptions.RequestException as error:
    print(type(error).__name__)
    print(error)
```

You see:

```
ReadTimeout
HTTPSConnectionPool(host='openrouter.ai', port=443): Read timed out. (read timeout=0.5)
```

This time there is no response at all, so `requests` raises an exception. `requests.exceptions.RequestException` covers every way the request itself can fail: timeouts, lost connections, servers that cannot be reached.

### Trying again

The failures worth retrying cannot be caused on purpose; you cannot make OpenRouter's servers fail. To test retrying, use `httpbin.org`, a practice server that answers with whatever status code you ask for in the URL. `https://httpbin.org/status/503` always answers `503`.

Write a `send` function that tries a request up to four times. It retries only the codes from the table worth retrying and the exceptions, and it waits longer before each try: 2 seconds, then 4, then 8. Waiting longer each time gives a busy server room to recover. This is called **backoff**.

```python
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
```

- `2 ** attempt` is 2 to the power of `attempt`: 2, 4, 8.
- `time.sleep(wait)` pauses for that many seconds.
- `continue` skips to the next try; `break` stops trying.
- `raise RuntimeError(problem)` stops with an error that says what went wrong, once there is nothing left to try.

Try it on the practice server:

```python
try:
    send("https://httpbin.org/status/503", {})
except RuntimeError as error:
    print("Gave up:", error)
```

You see, over about 14 seconds:

```
Retrying in 2 seconds after: 503 
Retrying in 4 seconds after: 503 
Retrying in 8 seconds after: 503 
Gave up: 503 
```

Now on a request that is wrong:

```python
try:
    send(OPENROUTER_URL, {"model": "deepseek/no-such-model", "messages": hello})
except RuntimeError as error:
    print("Gave up:", error)
```

You see, straight away:

```
Gave up: 400 {"error":{"message":"deepseek/no-such-model is not a valid model ID","code":400},"user_id":"..."}
```

No retries: a `400` will not fix itself. And a request that works comes back on the first try:

```python
data = send(OPENROUTER_URL, {"model": model, "messages": hello})
print(data["choices"][0]["message"]["content"])
```

You see something like:

```
Hi! 👋
```

## Build it

Make the chat program survive a failed request. In the `src` folder, create `11_safe_chat.py`. It uses `send`, and when a request fails for good, it prints the problem, removes the message that failed from the history, and carries on with the conversation:

```python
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
```

`messages.pop()` removes the last item of the list, the message that failed, so the history only holds turns that got an answer.

Run it from the `src` folder, then turn off your Wi-Fi and send a message:

```bash
uv run 11_safe_chat.py
```

You see something like:

```
you: Hello
Retrying in 2 seconds after: ConnectionError
Retrying in 4 seconds after: ConnectionError
Retrying in 8 seconds after: ConnectionError
The request failed: ConnectionError
you:
```

It retries, gives up, and waits for your next message. Turn the Wi-Fi back on, and the conversation carries on.

Retry only what can succeed a second time: timeouts, lost connections, `429` and the `5xx` codes. Retrying a `400` or `401` only repeats the mistake, and on a busy server, quick retries make things worse, so always wait longer each time and give up after a few tries. Always set a `timeout` too, and make it generous: a model that thinks can take a minute on a hard question, and a timeout that cuts it off turns a slow answer into a failure.

## Exercise

1. Change `RETRY` so that `400` is retried too, and send the request with the wrong model name. What happens, and how long does it take?
2. Send `send` to `https://httpbin.org/status/429`. What do you see?
3. Set `timeout=5` in `send` and ask the chat program a question that needs a long answer. What happens?
4. In `11_safe_chat.py`, remove `messages.pop()`, cause a failure, and then send a message that works. What is in the history now?

## Left out on purpose

We didn't cover reading how long a server asks you to wait. Some servers send a `Retry-After` header with a `429`, saying how many seconds to wait. Backoff works without it.

## Stuck?

**`KeyError: 'choices'`.**
The request failed and the response holds an error. Print the response to read it, or use `send`, which raises an error that says what went wrong.

**The program hangs.**
A request with no `timeout` can wait forever. Pass `timeout` to `requests.post`.

**Every request fails with `ConnectionError`.**
Your computer cannot reach the server. Check your internet connection.

---

Next: [Lesson 12: Tool schemas](12-tool-schemas.md)
