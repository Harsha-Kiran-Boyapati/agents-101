# Lesson 9: Streaming

## The idea

Ask for a long answer, and your program sits there with nothing to show until the whole reply has been generated. Yet the model writes one token at a time (Lesson 1), so the first words exist long before the last ones.

**Streaming** sends the reply as it is generated. You add `"stream": True` to the request, and instead of one JSON response at the end, the server sends a series of small pieces, called **chunks**, each holding the next bit of text. This is how chat apps show a reply appearing word by word.

## Try it

In the `src` folder, start a notebook called `09_streaming`. In the first cell:

```python
import json
import os
import time

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
```

### The wait

First, ask for a long answer the usual way, and time how long it takes before you can show anything:

```python
question = [{"role": "user", "content": "Explain how the internet works, in about 300 words."}]

start = time.time()
response = requests.post(
    OPENROUTER_URL,
    headers={"Authorization": f"Bearer {api_key}"},
    json={"model": model, "messages": question},
)
print(round(time.time() - start, 1), "seconds before anything arrived")
print(response.json()["choices"][0]["message"]["content"])
```

You see something like this, followed by the whole answer:

```
16.8 seconds before anything arrived
```

For all of those seconds, a person using your program would be looking at a blank screen.

### What a stream looks like

Ask for a stream. Two things change: `"stream": True` in the body asks the server to stream, and `stream=True` in `requests.post` tells `requests` not to wait for the whole response before returning. `iter_lines()` then gives you the response one line at a time, as the lines arrive. Use a short question with thinking off, so the output is small:

```python
response = requests.post(
    OPENROUTER_URL,
    headers={"Authorization": f"Bearer {api_key}"},
    json={
        "model": model,
        "messages": [{"role": "user", "content": "Say hello in five words."}],
        "reasoning": {"enabled": False},
        "stream": True,
    },
    stream=True,
)
for line in response.iter_lines():
    print(line)
```

You see something like this (shortened):

```
b'data: {"id":"gen-1791103178-Mp4nI7IimhMXYAr2iE6L","object":"chat.completion.chunk","created":1791103178,"model":"deepseek/deepseek-v4.1-flash","provider":"Wafer","choices":[{"index":0,"delta":{"content":"Hello","role":"assistant"},"finish_reason":null,"native_finish_reason":null}]}'
b''
b'data: {"id":"gen-1791103178-Mp4nI7IimhMXYAr2iE6L", ... "choices":[{"index":0,"delta":{"content":",","role":"assistant"}, ... }]}'
b''
b'data: {"id":"gen-1791103178-Mp4nI7IimhMXYAr2iE6L", ... "choices":[{"index":0,"delta":{"content":" how are you today","role":"assistant"}, ... }]}'
b''
b'data: {"id":"gen-1791103178-Mp4nI7IimhMXYAr2iE6L", ... "choices":[{"index":0,"delta":{"content":"?","role":"assistant"}, ... }]}'
b''
...
b'data: {"id":"gen-1791103178-Mp4nI7IimhMXYAr2iE6L", ... "finish_reason":"stop", ... "usage":{"prompt_tokens":10,"completion_tokens":8, ... }}'
b''
b'data: [DONE]'
b''
```

The `b` in front of each line means it is raw bytes, not yet text. Each chunk is a line starting with `data: `, followed by JSON, and blank lines separate them. A chunk looks like a normal response, except that each choice has a `delta` instead of a `message`: the delta is the new piece of text. The last chunk carries the `usage`, and `data: [DONE]` marks the end. This format is called **server-sent events**.

### Reading the stream

Put the pieces together in a function. For each line, it skips anything that is not a chunk, stops at `[DONE]`, and turns the JSON into a dictionary. A delta can hold two kinds of text: `content`, the answer, and `reasoning`, the model's thinking, which streams too. The function prints both as they arrive, and notes the time when each one starts:

```python
def stream(messages):
    start = time.time()
    response = requests.post(
        OPENROUTER_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model, "messages": messages, "stream": True},
        stream=True,
    )
    thinking = ""
    answer = ""
    usage = None
    for line in response.iter_lines():
        line = line.decode()
        if not line.startswith("data: "):
            continue
        payload = line[len("data: "):]
        if payload == "[DONE]":
            break
        chunk = json.loads(payload)
        if "usage" in chunk:
            usage = chunk["usage"]
        if not chunk["choices"]:
            continue
        delta = chunk["choices"][0]["delta"]
        if delta.get("reasoning"):
            if thinking == "":
                print("[thinking after", round(time.time() - start, 1), "seconds]")
            print(delta["reasoning"], end="", flush=True)
            thinking = thinking + delta["reasoning"]
        if delta.get("content"):
            if answer == "":
                print()
                print("[answer after", round(time.time() - start, 1), "seconds]")
            print(delta["content"], end="", flush=True)
            answer = answer + delta["content"]
    print()
    print("[done after", round(time.time() - start, 1), "seconds]")
    return answer, usage
```

- `.decode()` turns the bytes into text.
- `line[len("data: "):]` cuts off the `data: ` at the start.
- `.get("reasoning")` returns `None` instead of failing when a delta has no thinking in it.
- `print(..., end="", flush=True)` prints without starting a new line, and shows the text straight away instead of holding it back.

Ask the long question again:

```python
answer, usage = stream(question)
print(usage["completion_tokens"], "tokens, of which", usage["completion_tokens_details"]["reasoning_tokens"], "thinking")
```

You see something like this, with the thinking and the answer shortened:

```
[thinking after 1.0 seconds]
We need answer explain how internet works about 300 words. Need concise. We need produce final. ...
... 272 words. About 300. Good. Maybe final exactly this.
[answer after 17.7 seconds]
The internet is a global network of networks that lets devices exchange data using common rules. When you visit a website, your device (the client) first uses DNS to ...
...
[done after 20.1 seconds]
1858 tokens, of which 1509 thinking
```

Run it and watch. Text starts to appear almost at once, but it is the thinking. The answer itself only starts near the end, because the model thinks first and answers after (Lesson 4), and most of the tokens are thinking. The whole reply takes about as long as before: streaming does not make the model faster, it lets you show something while it works.

So what you stream decides what the person sees. Show them that something is happening as soon as the thinking starts, then stream the answer. Most chat apps show a "thinking" sign, and some let you open the thinking itself.

## Build it

Give the chat program from Lesson 7 a streamed reply. While the model thinks, it prints a dot for each piece of thinking, so you can see it working; then it streams the answer. In the `src` folder, create `09_stream_chat.py`:

```python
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
```

Run it from the `src` folder:

```bash
uv run 09_stream_chat.py
```

A session looks something like:

```
you: Tell me a two-sentence story about a dog.
model: ..............................................
The old dog waited by the door every evening, even after his boy had grown up and moved away. One rainy night, the door opened, and the boy—now a man—knelt down and said, "I'm home, buddy."
you: What was the dog called?
model: ............................
The story didn't give the dog a name—he was just called "the old dog," and the man affectionately called him "buddy."
you: quit
```

The full reply is still collected in `reply` and added to `messages`, so the model remembers the conversation as before.

Stream whenever a person is waiting to read the reply. When a program uses the reply instead, such as an agent reading the model's answer before its next step, there is nobody to show the words to, and the whole answer arrives no sooner. Streaming there only adds code. The agents in this course do not stream.

## Exercise

1. Add `"reasoning": {"enabled": False}` to the request in `stream` and ask the internet question again. When does the answer start now, and how does the total time compare?
2. Ask a one-word question with `stream`. How much of the reply is thinking?
3. Print `chunk` inside the loop for a short question with thinking off. How many chunks does a five-word reply take?

## Left out on purpose

We didn't cover streaming tool calls, which arrive in pieces too and have to be put back together. The agents in this course do not stream, so they don't need it.

## Stuck?

**Everything appears at once, at the end.**
Check both settings: `"stream": True` in the `json` body and `stream=True` in `requests.post`. Without the second, `requests` waits for the whole response. Check also `flush=True` in the `print`.

**`json.decoder.JSONDecodeError`.**
A line that is not a chunk reached `json.loads`. Check that the loop skips lines that do not start with `data: ` and stops at `[DONE]`.

**`AttributeError: 'str' object has no attribute 'decode'`.**
You called `.decode()` twice. Call it once, at the top of the loop.

---

Next: [Lesson 10: Usage and cost](10-usage-and-cost.md)
