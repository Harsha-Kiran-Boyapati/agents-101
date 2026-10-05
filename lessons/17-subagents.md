# Lesson 17: Subagents

## The idea

Lesson 16 kept instructions out of the conversation until they were needed. Tool results need the same care. When a tool returns a lot of text, such as a long file, all of it goes into the conversation as a `tool` message. It stays there, and every later request carries it again (Lesson 10), even when the question it answered was settled long ago.

A **subagent** keeps that text out. It is a separate conversation with the model, with its own system message and its own tools, that your program starts to do one job. The main conversation hands it a task through a tool, the subagent does the work in its own conversation, and only its final answer comes back as the tool's result. The long text is read in the subagent's conversation, which is thrown away when the job is done.

## Try it

In the `src` folder, start a notebook called `17_subagents`. In the first cell:

```python
import json
import os
import random

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def chat(messages, settings):
    body = {"model": model, "messages": messages}
    for key in settings:
        body[key] = settings[key]
    response = requests.post(
        OPENROUTER_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json=body,
    )
    return response.json()
```

### A big file

You need a long file. Write one: a server log of 400 lines, mostly routine, with three errors hidden in it:

```python
random.seed(1)
messages_seen = ["request served", "cache hit", "user logged in", "file saved", "health check ok"]
errors = {87: "payment failed for order 5521", 203: "database connection lost", 341: "payment failed for order 5588"}

lines = []
for i in range(400):
    if i in errors:
        lines.append(f"request {1000 + i}: ERROR {errors[i]}")
    else:
        lines.append(f"request {1000 + i}: INFO {random.choice(messages_seen)}")

os.makedirs("workspace", exist_ok=True)
with open("workspace/server.log", "w") as file:
    file.write("\n".join(lines) + "\n")

print(lines[0])
print(lines[87])
print(len("\n".join(lines)), "characters")
```

You see:

```
request 1000: INFO cache hit
request 1087: ERROR payment failed for order 5521
13059 characters
```

`random.seed(1)` makes the random choices the same every time, so everyone gets the same file. The errors are the lines for requests 1087, 1203 and 1341. Spotting three lines in 400 is tedious for a person and easy for a program.

Now the tool that reads it, with the same workspace guard as Lesson 13:

```python
WORKSPACE = os.path.abspath("workspace")


def safe_path(name):
    path = os.path.abspath(os.path.join(WORKSPACE, name))
    if path != WORKSPACE and not path.startswith(WORKSPACE + os.sep):
        raise ValueError("that path is outside the workspace")
    return path


def read_file(path):
    with open(safe_path(path)) as file:
        return file.read()


read_file_tool = {
    "type": "function",
    "function": {
        "name": "read_file",
        "description": "Read a text file from the workspace folder and return its contents. Use this whenever the user asks about a file.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "The file's name, such as notes.txt, inside the workspace folder.",
                },
            },
            "required": ["path"],
        },
    },
}
```

Write the round trip from Lesson 13 as a function, so it can be used for more than one conversation. It sends the messages, runs any tools the model asks for, asks again, and returns the answer and the `usage` of the last request:

```python
def run_round(messages, tools):
    data = chat(messages, {"tools": tools})
    message = data["choices"][0]["message"]
    messages.append(message)
    if message.get("tool_calls"):
        for call in message["tool_calls"]:
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": run_tool(call)})
        data = chat(messages, {"tools": tools})
        message = data["choices"][0]["message"]
        messages.append(message)
    return message["content"], data["usage"]


def run_tool(call):
    name = call["function"]["name"]
    arguments = json.loads(call["function"]["arguments"])
    print("[", name, call["function"]["arguments"], "]")
    try:
        if name == "read_file":
            return read_file(arguments["path"])
        return "Error: there is no tool called " + name
    except Exception as error:
        return "Error: " + str(error)
```

### Reading it in the main conversation

Ask a question that needs the file, and then a follow-up that does not:

```python
question = "Which errors are in server.log? Give each one's request number and what went wrong."

messages = [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": question},
]
answer, usage = run_round(messages, [read_file_tool])
print(answer)
print(usage["prompt_tokens"], "input tokens")

messages.append({"role": "user", "content": "Thanks. How many is that?"})
answer, usage = run_round(messages, [read_file_tool])
print(answer)
print(usage["prompt_tokens"], "input tokens")
```

You see something like:

```
[ read_file {"path": "server.log"} ]
There are **3 errors** in `server.log`:

| Request # | What went wrong |
|-----------|-----------------|
| 1087 | Payment failed for order 5521 |
| 1203 | Database connection lost |
| 1341 | Payment failed for order 5588 |

Everything else in the log (requests 1000–1399) is INFO-level activity such as cache hits, health checks, file saves, logins, and served requests.
4183 input tokens
That's **3 errors** total:

1. Request 1087 — payment failed for order 5521
2. Request 1203 — database connection lost
3. Request 1341 — payment failed for order 5588
4339 input tokens
```

The answer is right: the three errors are requests 1087, 1203 and 1341, as you can check in the file. But the follow-up, a question about one number, read 4,339 tokens: the whole log is in the history, and every request from now on carries it.

### Handing it to a subagent

Now give the main conversation no `read_file` tool at all. Instead, give it a `delegate` tool, which hands a task to a subagent. The subagent is a function that starts a fresh conversation, with its own system message and the `read_file` tool, runs the round trip, and returns only the answer:

```python
def subagent(task):
    messages = [
        {"role": "system", "content": "You answer questions about files in the workspace. Use the read_file tool to read them. Reply with the answer only."},
        {"role": "user", "content": task},
    ]
    answer, usage = run_round(messages, [read_file_tool])
    print("  [ subagent read", usage["prompt_tokens"], "input tokens ]")
    return answer


delegate_tool = {
    "type": "function",
    "function": {
        "name": "delegate",
        "description": "Hand a task about the files in the workspace to a helper who can read them. The helper sees only the task you write, so include everything it needs, such as the file name. Returns the helper's answer.",
        "parameters": {
            "type": "object",
            "properties": {
                "task": {"type": "string", "description": "The task, written so it can be done without any other context."},
            },
            "required": ["task"],
        },
    },
}


def run_tool(call):
    name = call["function"]["name"]
    arguments = json.loads(call["function"]["arguments"])
    print("[", name, call["function"]["arguments"], "]")
    try:
        if name == "read_file":
            return read_file(arguments["path"])
        if name == "delegate":
            return subagent(arguments["task"])
        return "Error: there is no tool called " + name
    except Exception as error:
        return "Error: " + str(error)
```

This `run_tool` replaces the one above: it also knows `delegate`. The subagent uses the same `run_round` as the main conversation; the only differences are its messages and its tools.

Ask the same two questions:

```python
messages = [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": question},
]
answer, usage = run_round(messages, [delegate_tool])
print(answer)
print(usage["prompt_tokens"], "input tokens")

messages.append({"role": "user", "content": "Thanks. How many is that?"})
answer, usage = run_round(messages, [delegate_tool])
print(answer)
print(usage["prompt_tokens"], "input tokens")
```

You see something like:

```
[ delegate {"task": "Read the file server.log in the workspace. Find every error entry ... Provide the results as a list."} ]
[ read_file {"path": "server.log"} ]
  [ subagent read 4259 input tokens ]
Here are the errors in **server.log**:

| # | Request | What went wrong |
|---|---------|-----------------|
| 1 | **1087** | Payment failed for order 5521 |
| 2 | **1203** | Database connection lost |
| 3 | **1341** | Payment failed for order 5588 |

That's all three error entries — everything else in the log is INFO-level (cache hits, health checks, requests served, files saved, user logins). Note that the log doesn't include timestamps, so the request numbers are the only way to identify each entry.
666 input tokens
That's **3 errors** total.
814 input tokens
```

The same answer. The main model wrote a task for the subagent, in its own words, and the subagent read the whole log. But only the three errors came back into the main conversation, so the follow-up read 814 tokens instead of 4,339.

The log was still read once, by the subagent, and you paid for that. A subagent does not make the first question cheaper: it adds a request. It saves on everything after it, and keeps the main conversation about the conversation, not about the raw material.

## Build it

A chat program whose only tool is a subagent. It reads `workspace/server.log`, which the notebook above wrote, so run the notebook first. In the `src` folder, create `17_subagent_chat.py`:

```python
import json
import os

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

WORKSPACE = os.path.abspath("workspace")

read_file_tool = {
    "type": "function",
    "function": {
        "name": "read_file",
        "description": "Read a text file from the workspace folder and return its contents. Use this whenever the user asks about a file.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "The file's name, such as notes.txt, inside the workspace folder.",
                },
            },
            "required": ["path"],
        },
    },
}

delegate_tool = {
    "type": "function",
    "function": {
        "name": "delegate",
        "description": "Hand a task about the files in the workspace to a helper who can read them. The helper sees only the task you write, so include everything it needs, such as the file name. Returns the helper's answer.",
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


def safe_path(name):
    path = os.path.abspath(os.path.join(WORKSPACE, name))
    if path != WORKSPACE and not path.startswith(WORKSPACE + os.sep):
        raise ValueError("that path is outside the workspace")
    return path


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
        {"role": "system", "content": "You answer questions about files in the workspace. Use the read_file tool to read them. Reply with the answer only."},
        {"role": "user", "content": task},
    ]
    message, usage = run_round(messages, [read_file_tool])
    print("  [ subagent read", usage["prompt_tokens"], "input tokens ]")
    return message["content"]


def run_tool(call):
    name = call["function"]["name"]
    arguments = json.loads(call["function"]["arguments"])
    try:
        if name == "read_file":
            with open(safe_path(arguments["path"])) as file:
                return file.read()
        if name == "delegate":
            print("  [ delegating:", arguments["task"], "]")
            return subagent(arguments["task"])
        return "Error: there is no tool called " + name
    except Exception as error:
        return "Error: " + str(error)


messages = [
    {"role": "system", "content": "You are a helpful assistant. Keep answers short. To answer a question about a file, delegate once, asking for everything you need in that one task, then answer from the result."},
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
```

Here `run_round` returns the whole last message, so the loop can check whether the model asked for tools again.

Run it from the `src` folder:

```bash
uv run 17_subagent_chat.py
```

A session looks something like:

```
you: Which errors are in server.log?
  [ delegating: Read the file server.log in the workspace. Report every error entry you find: quote each error line exactly (or the key message), and give its line number and any timestamp/severity present. Also state the total number of error lines, and if the file does not exist or contains no errors, say so explicitly. ]
  [ subagent read 4248 input tokens ]
model: server.log contains **3 errors** (all other 397 lines are INFO):

| Line | Request | Error |
|---|---|---|
| 88 | 1087 | payment failed for order 5521 |
| 204 | 1203 | database connection lost |
| 342 | 1341 | payment failed for order 5588 |

So: two payment failures and one lost database connection. No timestamps are recorded in the file.
  [ main conversation read 800 input tokens ]
you: How many lines in server.log are INFO?
model: **397** lines are INFO (out of 400 total).
  [ main conversation read 904 input tokens ]
you: Thanks!
model: You're welcome! Let me know if you need anything else from server.log.
  [ main conversation read 988 input tokens ]
you: quit
```

Use a subagent for a job that reads much more than it returns: searching through files, reading a long document, going through a big log. Do not use one for small jobs. Each subagent costs at least two more requests, and it knows nothing except the task it is given, so the main model has to write that task well. Watch the `delegating` lines: when a subagent gives a poor answer, the task it was given is the first place to look.

A subagent can also have a different system message, different tools, even a different model from the main conversation: a cheap fast model for reading, a careful one for the conversation. In Part 3, both sides become loops, and a subagent becomes a full agent of its own.

### Waiting, or not

In everything above, the parent waits. The `delegate` call does not return until the subagent is done, and its result is the subagent's answer:

```
assistant: asks for delegate(task)
           ... the subagent runs, and the parent waits ...
tool:      the subagent's answer
```

That is the simple case, and it suits a job the parent needs the answer to before it can go on. When the parent has other work to do, or several subagents could run at once, the call can instead return straight away, and the answer arrives later as a new message:

```
assistant: asks for delegate(task, background=true)
tool:      "Started task abc123. You will be notified when it finishes."
           ... the parent carries on, or ends its turn; the subagent runs elsewhere ...
user:      "Task abc123 finished: the subagent's answer"
```

Two messages instead of one, and there is a reason for it. The model's request for a tool needs a result before the next request (Lesson 13), so something has to come back at once. When the subagent finishes, no tool call is waiting any more, so the answer comes in as a message of its own.

Coding agents such as Claude Code and opencode work this way for background subagents, and Codex has the parent ask for the result with a separate `wait` tool instead of being told. Building it yourself needs three things this lesson doesn't have: a way to run the subagent alongside the parent, somewhere to keep its answer, and a loop that can take a new message between steps. The loop comes in Part 3.

### One mechanism

MCP servers, skills and subagents look like three separate ideas, but the model sees none of them as such. A request to the model has only two inputs that matter here: the **messages** and the **tools**. Everything in Part 2 is your program deciding what to put in those two.

| Idea | What the model sees | What your program does when the model asks |
|---|---|---|
| A tool from an MCP server | an entry in the `tools` list | sends the request on to the server and returns its result |
| A skill | a line in the system message, and a `load_skill` tool | returns the skill's instructions as the tool result |
| A subagent | a `delegate` tool | runs another conversation with the model and returns its final answer |

In every row, the model asks for a tool by name and gets back text in a `tool` message (Lesson 13). It cannot tell whether that text came from a function, a server, a file or another model. That is why tools are the central idea of the course so far, and why the loop in Part 3 only needs to handle tool calls.

## Exercise

1. In `17_subagent_chat.py`, ask three questions about `server.log`, such as how many `INFO` lines it has. Does the main conversation's input grow by the size of the log each time, or only by the answers?
2. Change the subagent's system message to make it answer in Telugu, and ask a question. What language does the main model reply in, and why?
3. Ask the main model to write the three errors to a file called `errors.txt`. What happens with only the `delegate` tool, and which tool would you give the main model to fix that?
4. Give the subagent's `chat` a different model, by setting `"model"` to another name from OpenRouter, and compare the answers.

## Left out on purpose

We didn't cover running several subagents at once, each on its own part of a job. That needs the loop from Part 3 and requests sent in parallel.

## Stuck?

**The subagent's answer is wrong or off the point.**
Print the task it was given. The subagent sees only that text, so if the task leaves something out, the subagent cannot know it.

**The main model reads the file itself.**
It cannot, unless `read_file` is in the main conversation's tools. Check that the main conversation is given only `delegate_tool`.

**`Error: [Errno 2] No such file or directory`.**
`workspace/server.log` does not exist yet. Run the notebook's first cells, which write it, and run the program from the `src` folder.

---

Next: [Lesson 18: The agent loop](18-the-agent-loop.md)
