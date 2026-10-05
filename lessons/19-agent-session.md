# Lesson 19: Agent session

## The idea

The agent from Lesson 18 keeps everything it knows in one Python list, `messages`. Stop the program, press Ctrl + C, or let it crash, and the list is gone. Start it again and the agent has no idea what you did together a minute ago.

The model never remembered anything anyway (Lesson 1). What makes a conversation feel continuous is the **session**. Chat apps call each conversation a session, and so does everything else you use to talk to an agent. This lesson says what a session is, and saves one to a file so it outlives the program.

A session has these properties:

- **A session holds one line of thinking.** One piece of work, one conversation, one thread that the agent follows from beginning to end.
- **A session is what gives the illusion that the model remembers.** When you say "what did you write in that file?", the model can only answer because the session still has what was said before. The memory belongs to the session, not to the model.
- **A session consists of one or more turns.** A turn is the whole run for one prompt (Lesson 18), so each time you type a message and the agent works until it answers, the session grows by one turn.
- **A session grows by events.** An **event** is one thing that happened: you sent a message, the model replied, a tool returned a result. Events arrive on their own time. You might answer in a minute or tomorrow, and a tool might take an hour. A session is driven by events like these and waits between them, so it has no limit on how long it can last.
- **A session can be larger than a context window.** The session holds everything that happened. What goes to the model on each LLM call is chosen from it, and it may be only part of it (Lesson 3).
- **A session need not use the same model for all its LLM calls.** The history is a record the program keeps, not something stored inside one model, so any model can be handed it. A cheap model can do the early work and a stronger one the later.

So the **session** is the record of events, and the list of `messages` you send to the model is built from it, each time. That is the idea this lesson turns into code.

## Try it

In the `src` folder, start a notebook called `19_agent_session`. In the first cell:

```python
import json
import os
import time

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


with open("workspace/meeting.txt", "w") as file:
    file.write("Shop meeting, Friday\nWe agreed to open on Sundays.\nRavi will order the new signboard by Friday.\nRent goes up next month.\n")
```

The last lines put a file in the workspace for the agent to read.

### Saving events

A session is a file of events, one per line, each line a JSON object. Appending to the end is the only way an event is ever added. Nothing is edited or removed, so the file is a faithful record of what happened. `"a"` opens a file for **appending**: writes go to the end instead of replacing what is there.

```python
os.makedirs("sessions", exist_ok=True)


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
```

- The `.jsonl` ending stands for **JSON lines**: one JSON value per line, so a new event can be added without reading or rewriting the rest.
- `time.time()` is the time in seconds, so events can be put in order.
- A session is named by an `id`, which here is just a word you choose, and its file is `sessions/<id>.jsonl`.

There are three kinds of event in an agent session:

| Type | What happened | What it holds |
|---|---|---|
| `user_message` | you sent a prompt | the text |
| `llm_call` | the model replied | the model's name, its message, and the usage |
| `tool_result` | a tool ran | which tool request it answers, the tool's name and the result |

### Building the messages

The model needs a list of messages. The session has events. A function turns one into the other, and it runs before every LLM call:

```python
def to_messages(events):
    messages = [{"role": "system", "content": "You are a helpful assistant. You work in a workspace folder."}]
    for event in events:
        if event["type"] == "user_message":
            messages.append({"role": "user", "content": event["text"]})
        if event["type"] == "llm_call":
            messages.append(event["message"])
        if event["type"] == "tool_result":
            messages.append({"role": "tool", "tool_call_id": event["tool_call_id"], "content": event["result"]})
    return messages
```

Computing one thing from another each time you need it, instead of storing it, is called a **projection**. The messages are a projection of the events. Nothing keeps the list between calls, so it can never get out of step with the record, and a different function could project the same events into something else: a smaller list, a transcript for a person, a summary of what it cost.

### The loop, on a session

Lesson 18's loop, with each of its moves written to the session as an event, and the messages built from the session each time:

```python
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
            add_event(session_id, {"type": "tool_result", "tool_call_id": call["id"], "name": call["function"]["name"], "result": result})
```

The loop no longer keeps a `messages` list of its own. Everything it knows is in the file.

Start a new session and give it one turn. First remove any file from an earlier run, so the example repeats:

```python
if os.path.exists(session_path("shop")):
    os.remove(session_path("shop"))

answer = run_turn("shop", "Read meeting.txt and write a one-line summary of it to summary.txt.")
print(answer)
```

You see something like:

```
Done — summary.txt now contains a one-line summary:

> Friday shop meeting: we'll open on Sundays, Ravi will order the new signboard by Friday, and rent increases next month.
```

Look at the session:

```python
def describe(event):
    if event["type"] == "user_message":
        return event["text"][:50]
    if event["type"] == "llm_call":
        return event["model"] + ", " + str(event["usage"]["prompt_tokens"]) + " input tokens"
    return event["name"] + " -> " + event["result"][:40].replace("\n", " ")


for number, event in enumerate(load_events("shop")):
    print(number, event["type"], "|", describe(event))
```

You see something like:

```
0 user_message | Read meeting.txt and write a one-line summary of i
1 llm_call | deepseek/deepseek-v4.1-flash, 490 input tokens
2 tool_result | read_file -> Shop meeting, Friday We agreed to open o
3 llm_call | deepseek/deepseek-v4.1-flash, 579 input tokens
4 tool_result | write_file -> Wrote 120 characters to summary.txt
5 llm_call | deepseek/deepseek-v4.1-flash, 737 input tokens
```

That is one turn: one prompt and three LLM calls, with the two tool results between them. `enumerate` gives each event its number as the loop goes.

### Picking it up again

Now do what Lesson 18 could not. Everything the agent needs is in the file, so a program that has never seen this conversation can continue it. Ask a follow-up using only the session id:

```python
answer = run_turn("shop", "What did you write in summary.txt? Answer from memory, without reading the file.")
print(answer)
print(len(load_events("shop")), "events")
```

You see something like:

```
From memory, I wrote this single line to summary.txt:

> Friday shop meeting: we'll open on Sundays, Ravi will order the new signboard by Friday, and rent increases next month.

That was my summary of the four points in meeting.txt: the meeting context, the decision to open on Sundays, Ravi's signboard task, and the rent increase.
8 events
```

The agent answered correctly because the session held the earlier turn. You could stop the program, shut the laptop, and run this cell tomorrow: the answer would be the same, because the memory is in `sessions/shop.jsonl`, not in a variable.

Open `sessions/shop.jsonl` in VS Code and look at it. One line per event, in order, and each `llm_call` holds the whole message the model sent, with its usage. This file is more than the model needs. It is also what you will want when something goes wrong: a complete account of what the agent did and what it cost.

## Build it

A chat program on top of sessions. You give it a session name when you start it. If the session exists, it picks up where it left off, and if not, it starts a new one. In the `src` folder, create `19_agent.py`:

```python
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
```

`sys.argv` is a list of what you typed on the command line: the program's file name first, then everything after it. So `uv run 19_agent.py shop` gives `["19_agent.py", "shop"]`, and `sys.argv[1]` is `shop`. `sys.exit()` ends the program.

Run it from the `src` folder:

```bash
uv run 19_agent.py shop2
```

Ask it something that makes it use a file, then type `quit`. Run the same command again:

```bash
uv run 19_agent.py shop2
```

A first run, and a second run after typing `quit`, look something like:

```
Starting session shop2
you: How many lines does meeting.txt have?
  [ read_file {"path": "meeting.txt"} -> Shop meeting, Friday We agreed to open o ]
model: meeting.txt has 4 lines.
you: quit

Resuming session shop2 with 4 events
you: And what was the last line?
model: The last line is: "Rent goes up next month."
you: quit
```

The second run said "Resuming session shop2 with 4 events". It had never seen the first conversation, and still it answered from it, without reading the file again.

One session, one line of thinking: start a different name for different work, and each keeps its own file. Keep a session for one job. A session that wanders across many jobs fills with things that no longer matter, and a model reading it has to sort them out.

Everything goes into the log, and everything in the log goes to the model, which is fine for a short session and a problem for a long one. A session that runs for days will not fit in a context window (Lesson 3). The fix is not to delete events, which would destroy the record. It is to change `to_messages` so it builds a smaller list from the same events, and Part 5 does that.

## Exercise

1. Run `19_agent.py` with a session name, ask three questions, quit, and open `sessions/<name>.jsonl`. How many events are there, and which kinds?
2. Add up the `cost` of every `llm_call` in a session file with a short program. How much did your session cost?
3. Edit `.env` to set `OPENROUTER_MODEL` to a different model, and resume a session. Look at the `model` of the new `llm_call` events. Does the agent still know what happened before?
4. Write a `to_transcript(events)` function that returns only the user messages and the model's final answers, one per line, for a person to read.
5. Start a new session with the same name as an old one. What happens, and what would you want to happen?

## Left out on purpose

We didn't cover what to do when two programs write to the same session at once, how to keep the file small, or storing sessions in a database instead of files. Part 8 moves sessions into a database behind an API.

## Stuck?

**`Usage: uv run 19_agent.py <session name>`.**
You ran the program without a session name. Give one after the file name.

**The status code is `400` when resuming.**
The program stopped between the model asking for a tool and the tool's result being saved, so the session ends with a tool request that has no answer, and the model's API refuses it. Open the session file and delete its last line or lines until it ends on a `user_message` or a finished `llm_call`, or start a new session.

**`json.decoder.JSONDecodeError` when resuming.**
A line of the file was cut off, for example because the program was killed while writing. Delete that last line.

**`FileNotFoundError` for `workspace/meeting.txt`.**
The folder `workspace` is made when `file_tools` is imported. Run the notebook's first cell from the `src` folder.

---

Next: [Lesson 20: Agent harness](20-agent-harness.md)
