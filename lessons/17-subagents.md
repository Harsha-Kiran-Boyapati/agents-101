# Lesson 17: Subagents

## The idea

Lesson 16 kept instructions out of the conversation until they were needed. Tool results need the same care. When a tool returns a lot of text, such as a long file or a big list, all of it goes into the conversation as a `tool` message. It stays there, and every later request carries it again (Lesson 10), even when the question it answered was settled long ago.

A **subagent** keeps that text out. It is a separate conversation with the model, with its own system message and its own tools, that your program starts to do one job. The main conversation hands it a task through a tool, the subagent does the work in its own conversation, and only its final answer comes back as the tool's result. The long text is read in the subagent's conversation, which is thrown away when the job is done.

## Try it

In the `src` folder, start a notebook called `17_subagents`. In the first cell:

```python
import json
import os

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

### A big tool result

`jsonplaceholder.typicode.com` is a free practice server that returns made-up data, including a list of 200 to-dos. Make a tool that returns all of it:

```python
def get_todos():
    return requests.get("https://jsonplaceholder.typicode.com/todos").text


todos_tool = {
    "type": "function",
    "function": {
        "name": "get_todos",
        "description": "Get the whole to-do list, as JSON. Each to-do has a userId, an id, a title and whether it is completed.",
        "parameters": {"type": "object", "properties": {}},
    },
}

print(len(get_todos()), "characters")
```

You see:

```
24311 characters
```

`.text` is the body of the response as text, without turning it into a dictionary, since it goes to the model as text anyway. An empty `properties` means the tool takes no arguments.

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
    print("[", name, call["function"]["arguments"], "]")
    if name == "get_todos":
        return get_todos()
    return "Error: there is no tool called " + name
```

### Reading it in the main conversation

Ask a question that needs the list, and then a follow-up that does not:

```python
question = "Which of user 5's to-dos are not finished yet? List their titles."

messages = [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": question},
]
answer, usage = run_round(messages, [todos_tool])
print(answer)
print(usage["prompt_tokens"], "input tokens")

messages.append({"role": "user", "content": "Thanks. How many is that?"})
answer, usage = run_round(messages, [todos_tool])
print(answer)
print(usage["prompt_tokens"], "input tokens")
```

You see something like:

```
[ get_todos {} ]
Here are user 5's to-dos that are **not finished** (completed = false):

1. **voluptates eum voluptas et dicta** (id 82)
2. **sunt veritatis ut voluptate** (id 84)
...
8. **excepturi a et neque qui expedita vel voluptate** (id 100)

That's 8 unfinished to-dos out of user 5's 20 total.
8641 input tokens
That's **8** unfinished to-dos for user 5.
9116 input tokens
```

The answer is right. But the follow-up, a question about one number, read thousands of tokens: the whole list is in the history, and every request from now on carries it.

### Handing it to a subagent

Now give the main conversation no `get_todos` tool at all. Instead, give it a `delegate` tool, which hands a task to a subagent. The subagent is a function that starts a fresh conversation, with its own system message and the `get_todos` tool, runs the round trip, and returns only the answer:

```python
def subagent(task):
    messages = [
        {"role": "system", "content": "You answer questions about a to-do list. Use the get_todos tool to read it. Reply with the answer only."},
        {"role": "user", "content": task},
    ]
    answer, usage = run_round(messages, [todos_tool])
    print("  [ subagent read", usage["prompt_tokens"], "input tokens ]")
    return answer


delegate_tool = {
    "type": "function",
    "function": {
        "name": "delegate",
        "description": "Hand a task about the to-do list to a helper who can read the list. The helper sees only the task you write, so include everything it needs. Returns the helper's answer.",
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
    if name == "get_todos":
        return get_todos()
    if name == "delegate":
        return subagent(arguments["task"])
    return "Error: there is no tool called " + name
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
[ delegate {"task":"Look at the to-do list for user 5. Find all to-dos belonging to user 5 that are NOT finished (i.e., not marked complete/done). List the titles of those unfinished to-dos. If there are none, say so explicitly."} ]
[ get_todos {} ]
  [ subagent read 8677 input tokens ]
Here are user 5's to-dos that are **not finished yet**:

1. voluptates eum voluptas et dicta
2. sunt veritatis ut voluptate
...
8. excepturi a et neque qui expedita vel voluptate

That's a total of **8 unfinished to-dos**.
619 input tokens
That's **8** unfinished to-dos for user 5.
777 input tokens
```

The same answer. The main model wrote a task for the subagent, in its own words, and the subagent read the whole list. But only the eight titles came back into the main conversation, so the follow-up read 777 tokens instead of 9,116.

The list was still read once, by the subagent, and you paid for that. A subagent does not make the first question cheaper: it adds a request. It saves on everything after it, and keeps the main conversation about the conversation, not about the raw material.

## Build it

A chat program whose only tool is a subagent. In the `src` folder, create `17_subagent_chat.py`:

```python
import json
import os

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

todos_tool = {
    "type": "function",
    "function": {
        "name": "get_todos",
        "description": "Get the whole to-do list, as JSON. Each to-do has a userId, an id, a title and whether it is completed.",
        "parameters": {"type": "object", "properties": {}},
    },
}

delegate_tool = {
    "type": "function",
    "function": {
        "name": "delegate",
        "description": "Hand a task about the to-do list to a helper who can read the list. The helper sees only the task you write, so include everything it needs. Returns the helper's answer.",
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
        {"role": "system", "content": "You answer questions about a to-do list. Use the get_todos tool to read it. Reply with the answer only."},
        {"role": "user", "content": task},
    ]
    message, usage = run_round(messages, [todos_tool])
    print("  [ subagent read", usage["prompt_tokens"], "input tokens ]")
    return message["content"]


def run_tool(call):
    name = call["function"]["name"]
    arguments = json.loads(call["function"]["arguments"])
    if name == "get_todos":
        return requests.get("https://jsonplaceholder.typicode.com/todos").text
    if name == "delegate":
        print("  [ delegating:", arguments["task"], "]")
        return subagent(arguments["task"])
    return "Error: there is no tool called " + name


messages = [
    {"role": "system", "content": "You are a helpful assistant. Keep answers short."},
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
you: Which of user 5's to-dos are not finished yet?
  [ delegating: Look at user 5's to-do list and report which of their to-dos are not finished (i.e., not marked as completed/done). List each unfinished to-do item, including any details like title, due date, or priority if available. ]
  [ subagent read 8677 input tokens ]
model: User 5 has 8 unfinished to-dos (out of 20):

- #82 – voluptates eum voluptas et dicta
- #84 – sunt veritatis ut voluptate
...
- #100 – excepturi a et neque qui expedita vel voluptate
  [ main conversation read 722 input tokens ]
you: How many does user 3 have finished?
  [ delegating: Look at user 3's to-do list. Count how many of their to-dos are marked as finished/completed, and report that count (also give the total number of to-dos user 3 has). ]
  [ subagent read 8666 input tokens ]
model: User 3 has finished 7 to-dos (out of 20 total).
  [ main conversation read 1007 input tokens ]
you: Thanks!
model: You're welcome! Let me know if you need anything else.
  [ main conversation read 1036 input tokens ]
you: quit
```

Both answers are right; you can check them against the list in Python. The subagent read over 8,000 tokens for each question, while the main conversation stayed near 1,000.

Use a subagent for a job that reads much more than it returns: searching through files, reading a long document, going through a big list. Do not use one for small jobs. Each subagent costs at least two more requests, and it knows nothing except the task it is given, so the main model has to write that task well. Watch the `delegating` lines: when a subagent gives a poor answer, the task it was given is the first place to look.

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

## Exercise

1. In `17_subagent_chat.py`, ask two questions about different users. Does the main conversation's input grow by the size of the list each time, or only by the answers?
2. Change the subagent's system message to make it answer in Telugu, and ask a question. What language does the main model reply in, and why?
3. Ask the main model a question that needs the to-do list and the current time. What happens with only the `delegate` tool?
4. Give the subagent's `chat` a different model, by setting `"model"` to another name from OpenRouter, and compare the answers.

## Left out on purpose

We didn't cover running several subagents at once, each on its own part of a job. That needs the loop from Part 3 and requests sent in parallel.

## Stuck?

**The subagent's answer is wrong or off the point.**
Print the task it was given. The subagent sees only that text, so if the task leaves something out, the subagent cannot know it.

**The main model reads the list itself.**
It cannot, unless `get_todos` is in the main conversation's tools. Check that the main conversation is given only `delegate_tool`.

**`requests.exceptions.ConnectionError` from `get_todos`.**
The practice server could not be reached. Check your internet connection and try again.

---

Next: [Lesson 18: The agent loop](18-the-agent-loop.md)
