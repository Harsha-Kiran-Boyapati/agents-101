# Lesson 12: Tool schemas

## The idea

Ask a model what is in a file on your computer, and it cannot tell you. It is stateless (Lesson 1): it sees only the messages in the request, and your files are not in them. Your program, though, can read the file in two lines of Python.

**Tools** connect the two. In the request, you describe functions your program can run. When the model needs one, instead of answering it replies with a request to run it, naming the function and the arguments to pass. Your program runs it and sends back the result, and the model uses the result to answer. The model never runs anything itself: it only asks.

This lesson covers the first half: describing a tool, and reading the model's request to run it. Lesson 13 runs it.

## Try it

In the `src` folder, start a notebook called `12_tool_schemas`. In the first cell:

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

### Without a tool

```python
question = [{"role": "user", "content": "What is in my file meeting.txt?"}]

data = chat(question, {})
print(data["choices"][0]["message"]["content"])
```

You see something like:

```
I can’t access files on your device or local system, so I can’t see `meeting.txt` unless you upload it or paste its contents here.

If you upload the file or paste the text, I can summarize it, extract action items, or answer specific questions about it.
```

The model is honest: it cannot see your files.

### Describing a tool

A tool is described with a dictionary. Its `function` part has three things the model reads:

- `name`: what to call it.
- `description`: what it does and when to use it, in plain words.
- `parameters`: the arguments it takes, written as a **JSON Schema**. JSON Schema is a standard way to describe what a piece of JSON should look like. Here it says the arguments are an object with one property, `path`, which is a string and is required.

```python
read_file = {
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

The workspace is a folder you will make in the next lesson. Giving the model one folder to work in, instead of your whole computer, is a decision about safety, and it comes up again there.

### The model asks

Send the same question with the tool in the `tools` parameter, a list of every tool the model may ask for:

```python
data = chat(question, {"tools": [read_file]})
choice = data["choices"][0]
print(choice["finish_reason"])
print(json.dumps(choice["message"], indent=2))
```

You see something like:

```
tool_calls
{
  "role": "assistant",
  "content": "I'll take a look at that file for you.",
  "refusal": null,
  "reasoning": "The user is asking about their file meeting.txt. I should read it.",
  "tool_calls": [
    {
      "type": "function",
      "index": 0,
      "id": "call_00502d7e2b1d47099d95b15f",
      "function": {
        "name": "read_file",
        "arguments": "{\"path\": \"meeting.txt\"}"
      }
    }
  ],
  "reasoning_details": [ ... ]
}
```

The reply is not an answer. `content` is at most a line saying what the model is about to do, and `finish_reason` is `tool_calls`: the model stopped because it wants a tool run. The message has a `tool_calls` list, and each item is one request:

- `id`: a name for this request, so the result can be matched to it later.
- `function.name`: the tool to run.
- `function.arguments`: the arguments, as a JSON string.

The model read the description and gave `meeting.txt` as the `path`. The arguments arrive as a string of JSON, not a dictionary, so turn them into one with `json.loads`:

```python
call = choice["message"]["tool_calls"][0]
arguments = json.loads(call["function"]["arguments"])
print(call["function"]["name"])
print(arguments["path"])
```

You see:

```
read_file
meeting.txt
```

### The model decides

Having a tool does not mean the model uses it. Ask something the tool does not help with:

```python
data = chat([{"role": "user", "content": "What is the capital of Japan?"}], {"tools": [read_file]})
choice = data["choices"][0]
print(choice["finish_reason"])
print(choice["message"]["content"])
```

You see something like:

```
stop
The capital of Japan is **Tokyo**.
```

It answered directly. Now ask about two files at once:

```python
data = chat([{"role": "user", "content": "What is in meeting.txt, and what is in plan.txt?"}], {"tools": [read_file]})
for call in data["choices"][0]["message"]["tool_calls"]:
    print(call["function"]["name"], call["function"]["arguments"])
```

You see something like:

```
read_file {"path": "meeting.txt"}
read_file {"path": "plan.txt"}
```

Two requests in one reply, one for each file. A program that runs tools has to handle every item in the list, not just the first.

### What a tool costs

Tool descriptions are part of the request, so they are tokens the model reads every time (Lesson 3). Compare the input tokens of the same question with and without the tool:

```python
without = chat(question, {})
with_tool = chat(question, {"tools": [read_file]})
print(without["usage"]["prompt_tokens"], "without the tool")
print(with_tool["usage"]["prompt_tokens"], "with the tool")
```

You see something like:

```
38 without the tool
331 with the tool
```

One small tool added about 300 tokens to every request that offers it.

## Build it

Describe two more tools: one that writes a file, and one that lists the files in the workspace. `list_files` takes no arguments, so its `properties` is empty:

```python
write_file = {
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
}

list_files = {
    "type": "function",
    "function": {
        "name": "list_files",
        "description": "List the files in the workspace folder.",
        "parameters": {"type": "object", "properties": {}},
    },
}

tools = [list_files, read_file, write_file]

data = chat([{"role": "user", "content": "Save a shopping list with milk, eggs and bread to shopping.txt"}], {"tools": tools})
for call in data["choices"][0]["message"]["tool_calls"]:
    print(call["function"]["name"])
    print(json.loads(call["function"]["arguments"]))

data = chat([{"role": "user", "content": "What files do I have?"}], {"tools": tools})
for call in data["choices"][0]["message"]["tool_calls"]:
    print(call["function"]["name"], call["function"]["arguments"])
```

You see something like:

```
write_file
{'path': 'shopping.txt', 'content': 'milk\neggs\nbread\n'}
list_files {}
```

The model wrote the contents of the file itself, in the `content` argument, and picked `list_files` with no arguments for the second question.

The description is all the model knows about your tool. It gave `meeting.txt` as the path because the question named it. For your own tools, whose names mean nothing to it, the description is everything. Say what the tool does, when to use it, and exactly what each argument looks like. Keep the list of tools short, and make each one clearly different from the others: every tool is read on every request, and two tools that overlap leave the model guessing which to use.

The three tools are not equally safe. `list_files` and `read_file` only look. `write_file` changes things, and it replaces a file without asking. A tool that changes things deserves more care than one that reads. Lesson 13 keeps all three inside one folder, and Part 4 adds asking the user before a change is made.

## Exercise

1. Ask `Is there a file called notes.txt?` with all three tools. Which tool does the model ask for?
2. Remove the `description` of the `path` argument and ask about `meeting.txt` again a few times. Do the arguments change?
3. Ask `Read meeting.txt and write a one-line summary of it to summary.txt` with all three tools. Which tools does the model ask for in its first reply, and why only one?
4. How many input tokens do `write_file` and `list_files` add?

## Left out on purpose

We didn't cover `tool_choice`, which can force the model to use a tool or forbid it. The model choosing for itself is what you want almost all the time.

## Stuck?

**`KeyError: 'tool_calls'`.**
The model answered directly instead of asking for a tool. Check `finish_reason`: only when it is `tool_calls` is there a list to read.

**The status code is `400` and mentions `tools`.**
The schema is not valid. Check that `parameters` has `"type": "object"`, that every name in `required` is also in `properties`, and that the brackets match.

**`TypeError: string indices must be integers`.**
You read `arguments` as if it were a dictionary. It is a string: turn it into one with `json.loads` first.

---

Next: [Lesson 13: Tool calls](13-tool-calls.md)
