# Lesson 18: Agent loop

## The idea

The chat program in Lesson 13 ran one round of tools. The model asked for a tool, the program ran it, the model answered. When a task needed a second round, such as reading a file and then writing a summary of it, the program gave up with "asked for more tools; this program only runs one round".

What the agent does for one prompt is a **turn**: it starts with your prompt and continues until the agent finishes its task and gives a final answer. A turn can take several rounds with the model and its tools.

The **loop** is how a turn is implemented. Ask the model. If it asks for tools, run them, add the results, and ask again. When it answers without asking for a tool, the turn is over. Each trip round the loop makes one **LLM call**: one request to the model. If the model asks for tools, your program runs them, and those are **tool calls**. A turn is made of one or more LLM calls.

That is all an **agent** is: a model, some tools, and a loop that carries out a turn. There is no special model and no new API. Everything you have built so far was an agent waiting for a loop.

## Try it

### The tools in a module

The file tools have been copied into four lessons. Before the loop, move them into a module, so a program can import them with one line. In the `src` folder, create `file_tools.py`:

```python
import json
import os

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
```

It is Lesson 13's code, unchanged: the `workspace` folder, `safe_path`, the three functions, the three descriptions, and `run_tool`. Its name has no number because later lessons import it too.

### The loop

In the `src` folder, start a notebook called `18_agent_loop`. In the first cell:

```python
import os

import requests
from dotenv import load_dotenv

from file_tools import run_tool, tools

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

Put three files in the workspace for the agent to work on:

```python
files = {
    "meeting.txt": ["Shop meeting, Friday", "We agreed to open on Sundays.", "Ravi will order the new signboard by Friday.", "Rent goes up next month."],
    "plan.txt": ["Plan", "Paint the shop in March.", "Hire one more helper in April."],
    "ideas.txt": ["Ideas", "Sell tea in paper cups.", "Start a loyalty card for regular customers.", "Add a small shelf of notebooks and pens."],
}
for name in files:
    with open("workspace/" + name, "w") as file:
        file.write("\n".join(files[name]) + "\n")
```

Now the loop. It is a function that takes a question, and keeps asking the model until the model answers without asking for a tool:

```python
def run_agent(question):
    messages = [
        {"role": "system", "content": "You are a helpful assistant. You work in a workspace folder."},
        {"role": "user", "content": question},
    ]
    llm_calls = 0
    while True:
        data = chat(messages, {"tools": tools})
        message = data["choices"][0]["message"]
        messages.append(message)
        llm_calls = llm_calls + 1
        print(f"LLM call {llm_calls}: {data['usage']['prompt_tokens']} input tokens")

        if not message.get("tool_calls"):
            return message["content"], messages

        for call in message["tool_calls"]:
            result = run_tool(call)
            print("  ", call["function"]["name"], call["function"]["arguments"], "->", result[:40].replace("\n", " "))
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
```

Read it from the top:

1. Start the conversation with a system message and the question.
2. `while True` asks the model, over and over, until a `return` ends it.
3. If the model's message has no tool calls, it is the final answer, so return it, along with the whole conversation.
4. Otherwise run every tool the model asked for, add each result as a `tool` message, and go round again.

That is the same round trip as Lesson 13. The only new thing is that it repeats.

### A task with two tools

```python
answer, messages = run_agent("Read meeting.txt and write a one-line summary of it to summary.txt.")
print(answer)
```

You see something like:

```
LLM call 1: 490 input tokens
   read_file {"path": "meeting.txt"} -> Shop meeting, Friday We agreed to open o
LLM call 2: 580 input tokens
   write_file {"path": "summary.txt", "content": "The shop will open on Sundays, ...\n"} -> Wrote 107 characters to summary.txt
LLM call 3: 687 input tokens
Done. I read `meeting.txt` and wrote this one-line summary to `summary.txt`:

> The shop will open on Sundays, Ravi will order a new signboard by Friday, and rent is going up next month.
```

LLM call 1 asked for `read_file`. LLM call 2 saw the contents and asked for `write_file`. LLM call 3 saw that the write worked and answered. The whole run was one turn, made of three LLM calls. The model decided each move itself: nobody told it to read first and then write.

### A task with more calls

Give it a bigger job:

```python
answer, messages = run_agent("Write a file called index.txt with one line for each .txt file in the workspace, except index.txt itself: the file's name, a dash, and a one-line summary of what is in it.")
print(answer)
```

You see something like:

```
LLM call 1: 517 input tokens
   list_files {} -> ideas.txt meeting.txt plan.txt summary.t
LLM call 2: 575 input tokens
   read_file {"path": "ideas.txt"} -> Ideas Sell tea in paper cups. Start a lo
   read_file {"path": "meeting.txt"} -> Shop meeting, Friday We agreed to open o
   read_file {"path": "plan.txt"} -> Plan Paint the shop in March. Hire one m
   read_file {"path": "summary.txt"} -> The shop will open on Sundays, Ravi will
LLM call 3: 844 input tokens
   write_file {"path":"index.txt","content":"ideas.txt - A list of business ideas ...\nmeeting.txt - Notes from a Friday shop meeting ...\n..."} -> Wrote 430 characters to index.txt
LLM call 4: 1026 input tokens
I've created `index.txt`. It lists each of the four other `.txt` files with a dash and a one-line summary:

- **ideas.txt** – business ideas (tea in paper cups, loyalty card, shelf of notebooks and pens)
- **meeting.txt** – Friday shop meeting notes (Sunday openings, signboard order, rent increase)
- **plan.txt** – plans to paint the shop in March and hire a helper in April
- **summary.txt** – a one-sentence summary of the meeting decisions and rent increase

`index.txt` itself is excluded, as requested.
```

The agent had to work out the job for itself. It listed the files, read every file it found in one LLM call, wrote the index in the next, and then answered. Notice that it found `summary.txt`, the file the first task left behind, and put that in the index too. The workspace is memory the agent shares between tasks, and it holds the results of earlier ones.

Look at what is in `index.txt` now:

```python
print(open("workspace/index.txt").read())
```

You see something like:

```
ideas.txt - A list of business ideas including selling tea in paper cups, a loyalty card, and a shelf of notebooks and pens.
meeting.txt - Notes from a Friday shop meeting about opening on Sundays, ordering a new signboard, and a rent increase.
plan.txt - A short plan to paint the shop in March and hire one more helper in April.
summary.txt - A one-sentence summary of the shop meeting decisions and the upcoming rent increase.
```

### What an LLM call costs

Look at the input tokens in the two runs. They go up with every LLM call: 490, 580 and 687 in the first run, and 517, 575, 844 and 1,026 in the second. Each request carries the whole conversation so far, so every LLM call re-reads everything before it, the file contents included (Lessons 3 and 10). An agent that makes 20 LLM calls with long files costs far more than 20 times a single request.

Look at the conversation itself, the list of messages the second run ended with:

```python
for message in messages:
    print(message["role"], "|", (message.get("content") or "")[:50].replace("\n", " "))
```

You see something like:

```
system | You are a helpful assistant. You work in a workspa
user | Write a file called index.txt with one line for ea
assistant | 
tool | ideas.txt meeting.txt plan.txt summary.txt
assistant | 
tool | Ideas Sell tea in paper cups. Start a loyalty card
tool | Shop meeting, Friday We agreed to open on Sundays.
tool | Plan Paint the shop in March. Hire one more helper
tool | The shop will open on Sundays, Ravi will order a n
assistant | 
tool | Wrote 430 characters to index.txt
assistant | I've created `index.txt`. It lists each of the fou
```

The user's task, then pairs of the model's request and the tool results, then the final answer. This list is the whole record of what the agent did. Every later part of the course, from traces to the event log, is a way of keeping and reading this list.

## Build it

Put the loop in a chat program. It is Lesson 13's `13_file_chat.py` with the one-round limit replaced by the loop, and the tools imported from `file_tools`. In the `src` folder, create `18_agent.py`:

```python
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
```

There are two loops now. The outer one is the conversation: it waits for you to type, and goes round once per turn. The inner one is the agent: it goes round once per LLM call, until the model answers. `break` ends the inner loop when the model gives its answer, and the program carries on to print it.

Run it from the `src` folder:

```bash
uv run 18_agent.py
```

A session looks something like:

```
you: Write index.txt with one line per .txt file in the workspace (not index.txt itself): the name, a dash, and a one-line summary.
  [ LLM call 1 list_files {} -> ideas.txt index.txt meeting.txt plan.txt ]
  [ LLM call 2 read_file {"path":"ideas.txt"} -> Ideas Sell tea in paper cups. Start a lo ]
  [ LLM call 2 read_file {"path":"meeting.txt"} -> Shop meeting, Friday We agreed to open o ]
  [ LLM call 2 read_file {"path":"plan.txt"} -> Plan Paint the shop in March. Hire one m ]
  [ LLM call 2 read_file {"path":"summary.txt"} -> The shop will open on Sundays, Ravi will ]
  [ LLM call 3 write_file {"path": "index.txt", "content": "ideas.txt - Business ideas: ..."} -> Wrote 442 characters to index.txt ]
model: Wrote `index.txt` with one line per .txt file (excluding itself):

- `ideas.txt` - Business ideas: tea in paper cups, loyalty card, notebook/pen shelf.
- `meeting.txt` - Friday meeting: Sunday opening, Ravi's signboard order, rent increase.
- `plan.txt` - Paint shop in March, hire a helper in April.
- `summary.txt` - Sunday opening, signboard order by Friday, rent going up.
you: Which file in the index is about money?
model: Two entries touch on money, since both mention rent:

- `meeting.txt` — notes that rent goes up next month.
- `summary.txt` — repeats the rent increase next month.

If you meant the entry whose main point is money, that's `summary.txt`.
you: quit
```

The second question was answered from the conversation, with no tool: the first answer is still in `messages`.

Because the agent asks for the next move itself, it can do work you did not spell out. That is its value, and also its risk. This program stops only when the model decides to stop. If the model never decides, or keeps asking for tools that never help, the loop never ends, and every LLM call costs more than the last. Lesson 20 puts limits on the loop, in the agent harness.

## Exercise

1. Ask `18_agent.py` to `Read every file in the workspace and write a file called all.txt with all their contents joined together.` How many LLM calls does it take?
2. Ask it to read a file that does not exist, and then to write a file saying what happened. What does the agent do after the error?
3. Ask the same question twice in a row, such as the index task. Does the agent make the same tool calls both times? Why might it not?
4. In `18_agent_loop`, print the length of `messages` after each LLM call. How fast does it grow?
5. Take away the `write_file` tool by giving the loop only the first two items of `tools`, and ask for the index file. What does the agent do?

## Left out on purpose

We didn't cover stopping an agent that goes wrong, limiting how many LLM calls it makes, or how much it may spend. That comes in Lesson 20, the agent harness. We also didn't cover running the tool calls of one LLM call at the same time, which would be faster when it reads several files.

## Stuck?

**`ModuleNotFoundError: No module named 'file_tools'`.**
Python looks for `file_tools.py` in the folder you run from. Run the program from the `src` folder, and check that the file is saved there with that exact name.

**The program never finishes.**
The model keeps asking for tools. Stop it with Ctrl + C, then read the `LLM call` lines to see what it keeps doing.

**`KeyError: 'choices'`.**
The request failed, so the response holds an error. Print `data` to read it (Lesson 11).

**The status code is `400` after the first LLM call.**
Every tool call needs a `tool` message answering it, with the matching `tool_call_id`, right after the model's message. Check that you append the model's message first and one result for each item in `tool_calls`.

---

Next: [Lesson 19: Agent session](19-agent-session.md)
