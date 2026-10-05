# Lesson 13: Tool calls

## The idea

In Lesson 12 the model asked to read `meeting.txt`, and the request stopped there. Now finish it: run the function, send the result back, and let the model answer.

The result goes back as part of the conversation. The model is stateless, so the next request has to hold everything: the question, the model's message asking for the tool, and a new message with role `tool` holding the result. That is the `tool` role from Lesson 7.

There is one more job first. A tool that reads and writes files, handed to a model, needs a boundary. This lesson gives the model one folder, called the workspace, and nothing outside it.

## Try it

In the `src` folder, start a notebook called `13_tool_calls`. In the first cell:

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

### A workspace

Make a folder for the model to work in, and put two files in it:

```python
os.makedirs("workspace", exist_ok=True)

meeting = [
    "Shop meeting, Friday",
    "We agreed to open on Sundays.",
    "Ravi will order the new signboard by Friday.",
    "Rent goes up next month.",
]
with open("workspace/meeting.txt", "w") as file:
    file.write("\n".join(meeting) + "\n")

plan = [
    "Plan",
    "Paint the shop in March.",
    "Hire one more helper in April.",
]
with open("workspace/plan.txt", "w") as file:
    file.write("\n".join(plan) + "\n")
```

`os.makedirs` makes the folder, and `exist_ok=True` means it is not an error if the folder is already there. The two files are in `src/workspace`.

### The tools themselves

So far the tools were only descriptions. Write the Python functions behind them. First a guard, `safe_path`, that turns a file name from the model into a full path and refuses any path that leaves the workspace:

```python
WORKSPACE = os.path.abspath("workspace")


def safe_path(name):
    path = os.path.abspath(os.path.join(WORKSPACE, name))
    if path != WORKSPACE and not path.startswith(WORKSPACE + os.sep):
        raise ValueError("that path is outside the workspace")
    return path
```

- `os.path.abspath` gives the full path of the workspace folder.
- `os.path.join(WORKSPACE, name)` puts the file name after it, and `abspath` then cleans up any `..`, which means "one folder up". `workspace/../../.env` becomes the full path of a `.env` file two folders above.
- `os.sep` is the separator between folders on your computer, `/` or `\`.
- A path inside the workspace starts with the workspace's path followed by a separator. Anything else is outside, and `safe_path` raises an error.

Try it on a good name and a bad one:

```python
print(safe_path("meeting.txt"))
print(safe_path("../../.env"))
```

The first prints the full path of `meeting.txt`. The second raises:

```
ValueError: that path is outside the workspace
```

Your `.env` file holds your API key. If a model, tricked by some text it read, ever asked for it, `safe_path` is what stops the request. Never let a tool take a path from a model without a check like this.

Now the three tools:

```python
def list_files():
    names = sorted(os.listdir(WORKSPACE))
    if not names:
        return "The workspace is empty."
    return "\n".join(names)


def read_file(path):
    with open(safe_path(path)) as file:
        return file.read()


def write_file(path, content):
    with open(safe_path(path), "w") as file:
        file.write(content)
    return "Wrote " + str(len(content)) + " characters to " + path


print(list_files())
print(read_file("meeting.txt"))
```

You see:

```
meeting.txt
plan.txt
Shop meeting, Friday
We agreed to open on Sundays.
Ravi will order the new signboard by Friday.
Rent goes up next month.
```

All three return text, because the result goes back to the model inside a message, and a message's content is text. `os.listdir` lists the names in a folder, and `sorted` puts them in order.

And the three descriptions from Lesson 12:

```python
tools = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List the files in the workspace folder.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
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
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write text to a file in the workspace folder. If the file already exists, it is replaced.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "The file's name, such as notes.txt, inside the workspace folder.",
                    },
                    "content": {"type": "string", "description": "The full text to write to the file."},
                },
                "required": ["path", "content"],
            },
        },
    },
]
```

### Running a requested tool

The model's request names a tool and gives its arguments as a JSON string. Write one function that takes a request, runs the right tool and returns the result:

```python
def run_tool(call):
    name = call["function"]["name"]
    arguments = json.loads(call["function"]["arguments"])
    try:
        if name == "list_files":
            return list_files()
        if name == "read_file":
            return read_file(arguments["path"])
        if name == "write_file":
            return write_file(arguments["path"], arguments["content"])
        return "Error: there is no tool called " + name
    except Exception as error:
        return "Error: " + str(error)
```

If the tool fails, `run_tool` does not crash: it returns the error as text. Try it with a file that does not exist, and with a path that leaves the workspace:

```python
print(run_tool({"function": {"name": "read_file", "arguments": '{"path": "missing.txt"}'}}))
print(run_tool({"function": {"name": "read_file", "arguments": '{"path": "../../.env"}'}}))
```

You see:

```
Error: [Errno 2] No such file or directory: '.../agents-101/src/workspace/missing.txt'
Error: that path is outside the workspace
```

### The round trip

Now the whole exchange. Ask, add the model's message to the list, run every tool it asks for, add each result as a `tool` message, and ask again:

```python
messages = [{"role": "user", "content": "What is in meeting.txt, and what is in plan.txt? Summarise each in one line."}]

data = chat(messages, {"tools": tools})
message = data["choices"][0]["message"]
messages.append(message)

for call in message["tool_calls"]:
    result = run_tool(call)
    print(call["function"]["name"], call["function"]["arguments"], "->", result[:40].replace("\n", " "))
    messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

data = chat(messages, {"tools": tools})
print(data["choices"][0]["message"]["content"])
```

You see something like:

```
read_file {"path":"meeting.txt"} -> Shop meeting, Friday We agreed to open o
read_file {"path":"plan.txt"} -> Plan Paint the shop in March. Hire one m
Here are the one-line summaries:

- **meeting.txt** — Notes from Friday's shop meeting: the team agreed to open on Sundays, Ravi is to order a new signboard by Friday, and rent will increase next month.
- **plan.txt** — The shop's plan: paint the shop in March and hire one more helper in April.
```

Each `tool` message carries the `tool_call_id` of the request it answers, so the model knows which result belongs to which request. Look at the list that the second request sent:

```python
for message in messages:
    print(message["role"], "|", (message.get("content") or "")[:50].replace("\n", " "))
```

You see something like:

```
user | What is in meeting.txt, and what is in plan.txt? S
assistant | I'll read both files for you.
tool | Shop meeting, Friday We agreed to open on Sundays.
tool | Plan Paint the shop in March. Hire one more helper
```

The user's question, the model's message asking for two files, and the two results. From these, the model wrote its answer. It never saw your files; it saw two strings your program put in the conversation.

### When a tool fails

Ask for a file that is not there, and say what to do if it cannot be read:

```python
messages = [{"role": "user", "content": "Read missing.txt. If it can't be read, just tell me the error."}]

data = chat(messages, {"tools": tools})
message = data["choices"][0]["message"]
messages.append(message)

for call in message["tool_calls"]:
    result = run_tool(call)
    print(call["function"]["name"], call["function"]["arguments"], "->", result[:60])
    messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

data = chat(messages, {"tools": tools})
print(data["choices"][0]["message"]["content"])
```

You see something like:

```
read_file {"path": "missing.txt"} -> Error: [Errno 2] No such file or directory: '.../agents-101/src/workspace/missing.txt'
Couldn't read `missing.txt` — here's the error:

```
Error: [Errno 2] No such file or directory: '.../agents-101/src/workspace/missing.txt'
```

The file doesn't exist in the workspace. Let me know if you'd like me to list the files that are there, or if it's under a different name.
```

The error went back as the result, and the model read it and explained the problem.

Send tool errors back to the model instead of crashing. The model can often recover by itself: it can fix its arguments, try another file, or tell the user what went wrong. A crash ends the conversation.

## Build it

Give the chat program from Lesson 7 the three tools. Each turn, if the model asks for tools, the program runs them, sends the results, and asks again. In the `src` folder, create `13_file_chat.py`:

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
os.makedirs(WORKSPACE, exist_ok=True)

tools = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List the files in the workspace folder.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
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
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write text to a file in the workspace folder. If the file already exists, it is replaced.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "The file's name, such as notes.txt, inside the workspace folder.",
                    },
                    "content": {"type": "string", "description": "The full text to write to the file."},
                },
                "required": ["path", "content"],
            },
        },
    },
]


def chat(messages):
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


def list_files():
    names = sorted(os.listdir(WORKSPACE))
    if not names:
        return "The workspace is empty."
    return "\n".join(names)


def read_file(path):
    with open(safe_path(path)) as file:
        return file.read()


def write_file(path, content):
    with open(safe_path(path), "w") as file:
        file.write(content)
    return "Wrote " + str(len(content)) + " characters to " + path


def run_tool(call):
    name = call["function"]["name"]
    arguments = json.loads(call["function"]["arguments"])
    try:
        if name == "list_files":
            return list_files()
        if name == "read_file":
            return read_file(arguments["path"])
        if name == "write_file":
            return write_file(arguments["path"], arguments["content"])
        return "Error: there is no tool called " + name
    except Exception as error:
        return "Error: " + str(error)


messages = [
    {"role": "system", "content": "You are a helpful assistant. Keep answers to one or two sentences."},
]

while True:
    text = input("you: ")
    if text == "quit":
        break
    messages.append({"role": "user", "content": text})

    message = chat(messages)["choices"][0]["message"]
    messages.append(message)

    if message.get("tool_calls"):
        for call in message["tool_calls"]:
            result = run_tool(call)
            print("  [", call["function"]["name"], call["function"]["arguments"], "->", result[:40].replace("\n", " "), "]")
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
        message = chat(messages)["choices"][0]["message"]
        messages.append(message)

    if message.get("tool_calls"):
        print("model: (asked for more tools; this program only runs one round)")
        messages.pop()
    else:
        print("model:", message["content"])
```

`message.get("tool_calls")` is `None` when the model answered directly, so the program only runs tools when there are some to run. If the model asks for tools a second time, this program cannot follow, so it says so and removes that request from the history: a request for tools with no results after it would make the next request fail.

Run it from the `src` folder:

```bash
uv run 13_file_chat.py
```

A session looks something like:

```
you: What files do I have?
  [ list_files {} -> meeting.txt plan.txt ]
model: You have two files: `meeting.txt` and `plan.txt`.
you: Summarise meeting.txt in one line.
  [ read_file {"path": "meeting.txt"} -> Shop meeting, Friday We agreed to open o ]
model: Friday shop meeting: Sundays will now be open, Ravi will order a new signboard by Friday, and rent increases next month.
you: Save a shopping list with milk, eggs and bread to shopping.txt
  [ write_file {"path": "shopping.txt", "content": "Milk\nEggs\nBread\n"} -> Wrote 16 characters to shopping.txt ]
model: Saved your shopping list (milk, eggs, bread) to `shopping.txt`.
you: quit
```

Now start the program again, and make this the first question:

```
you: Read meeting.txt and write a one-line summary of it to summary.txt
  [ read_file {"path": "meeting.txt"} -> Shop meeting, Friday We agreed to open o ]
model: (asked for more tools; this program only runs one round)
```

This question needs two steps: the model has to read the file before it can write a summary of it. It read the file, got the contents, and then asked for `write_file`, a second round this program does not run. Running rounds until the model stops asking is a loop, and that loop is what Part 3 builds. It is what turns a model with tools into an agent.

## Exercise

1. Ask `13_file_chat.py` a question that needs no tool. What happens?
2. Ask it to save three things you need to do today in a file called `todo.txt`, then look in the `workspace` folder. Is the file there?
3. Ask it to read `../../.env`. What does the model say, and what would `safe_path` have done if the model had asked anyway?
4. Change `run_tool` so that it raises errors instead of returning them, and ask about a file that does not exist. What happens to the conversation?
5. Add a fourth tool of your own, such as one that counts the words in a file, with its schema and its function. Does the model use it?

## Left out on purpose

We didn't cover running more than one round of tools. That needs the loop from Part 3. We also didn't cover running programs: a tool that lets a model run commands is far more powerful than one that reads and writes files, and it comes in Part 4 with the protection it needs.

## Stuck?

**`FileNotFoundError` for a file the model wrote about.**
The tools work inside `workspace`, next to where you run the program. Run the program from the `src` folder, and check that the file is in `src/workspace`.

**`ValueError: that path is outside the workspace`.**
`safe_path` refused a path that leaves the workspace. That is it doing its job.

**The status code is `400` on the second request.**
Every tool request needs a `tool` message answering it, with the matching `tool_call_id`, right after the model's message. Check that you appended the model's message first, then one result for every item in `tool_calls`.

**`KeyError: 'tool_calls'`.**
The model answered directly. Use `message.get("tool_calls")`, which gives `None` instead of failing.

---

Next: [Lesson 14: MCP servers](14-mcp-servers.md)
