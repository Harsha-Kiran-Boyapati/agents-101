# Lesson 15: Using MCP tools

## The idea

Lesson 13 gave the model tools that were functions inside the program. Lesson 14 moved the same tools into an MCP server and called them by hand. This lesson joins the two: the program asks the server which tools it has, offers them to the model, and when the model asks for one, has the server run it.

The model does not know or care where a tool lives. It sees the same `tools` list and makes the same requests as in Lesson 13. Only your program changes: it gets the descriptions from the server instead of writing them, and it runs tools by sending `tools/call` instead of calling a function.

## Try it

In the `src` folder, start a notebook called `15_using_mcp_tools`. This lesson uses the two servers from Lesson 14, `14_files_server.py` and `14_time_server.py`. In the first cell:

```python
import json
import os
import subprocess
import sys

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

### An MCP client

Lesson 14 typed each message out by hand. Wrap that up in two functions: `rpc` sends a request to a server and returns the result of its reply, and `connect` starts a server and says hello:

```python
counter = {"requests": 0}


def rpc(server, method, params):
    counter["requests"] = counter["requests"] + 1
    message = {"jsonrpc": "2.0", "id": counter["requests"], "method": method, "params": params}
    server.stdin.write(json.dumps(message) + "\n")
    server.stdin.flush()
    return json.loads(server.stdout.readline())["result"]


def connect(script):
    server = subprocess.Popen(
        [sys.executable, script],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    rpc(server, "initialize", {
        "protocolVersion": "2025-11-25",
        "capabilities": {},
        "clientInfo": {"name": "agents-101", "version": "1.0"},
    })
    server.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
    server.stdin.flush()
    return server
```

Each request to a server needs its own `id`, so `rpc` counts them. The count lives in a dictionary outside the function, because a function can change what is inside a dictionary that was made outside it.

### From MCP tools to model tools

Make sure there is a file to read, then connect to the files server and list its tools. An MCP tool has a `name`, a `description` and an `inputSchema`; a tool for the model needs the same three things, arranged as in Lesson 12. Turn one into the other:

```python
os.makedirs("workspace", exist_ok=True)
with open("workspace/meeting.txt", "w") as file:
    file.write("Shop meeting, Friday\nWe agreed to open on Sundays.\nRavi will order the new signboard by Friday.\nRent goes up next month.\n")

files_server = connect("14_files_server.py")

tools = []
for tool in rpc(files_server, "tools/list", {})["tools"]:
    tools.append({
        "type": "function",
        "function": {
            "name": tool["name"],
            "description": tool["description"],
            "parameters": tool["inputSchema"],
        },
    })

print(json.dumps(tools[1], indent=2))
```

You see:

```
{
  "type": "function",
  "function": {
    "name": "read_file",
    "description": "Read a text file from the workspace folder and return its contents. Use this whenever the user asks about a file. The path is the file's name, such as notes.txt.",
    "parameters": {
      "properties": {
        "path": {
          "title": "Path",
          "type": "string"
        }
      },
      "required": [
        "path"
      ],
      "type": "object",
      "title": "read_fileArguments"
    }
  }
}
```

That is a tool description like the one you wrote by hand in Lesson 12, except that nobody wrote it: it came from the server.

### Running a tool on the server

When the model asks for a tool, send the request on to the server with `tools/call`, and put the text pieces of the result together:

```python
def run_tool(server, call):
    arguments = json.loads(call["function"]["arguments"])
    result = rpc(server, "tools/call", {"name": call["function"]["name"], "arguments": arguments})
    text = ""
    for piece in result["content"]:
        if piece["type"] == "text":
            text = text + piece["text"]
    return text
```

### The round trip

The same round trip as in Lesson 13, with `run_tool` now sending each request to the server:

```python
messages = [{"role": "user", "content": "What is in meeting.txt? Summarise it in one line."}]

data = chat(messages, {"tools": tools})
message = data["choices"][0]["message"]
messages.append(message)

for call in message["tool_calls"]:
    result = run_tool(files_server, call)
    print(call["function"]["name"], call["function"]["arguments"], "->", result[:40].replace("\n", " "))
    messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

data = chat(messages, {"tools": tools})
print(data["choices"][0]["message"]["content"])
```

You see something like:

```
read_file {"path":"meeting.txt"} -> Shop meeting, Friday We agreed to open o
**meeting.txt:** A Friday shop meeting where they agreed to open on Sundays, Ravi will order a new signboard by Friday, and rent is going up next month.
```

The model asked for the same tool with the same arguments as in Lesson 13. It cannot tell that the tool ran in another program.

```python
files_server.terminate()
```

## Build it

A chat program with every tool from both servers. It connects to each server, collects their tools into one list, and remembers which server each tool came from, so it can send each request to the right one. In the `src` folder, create `15_mcp_chat.py`:

```python
import json
import os
import subprocess
import sys

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

counter = {"requests": 0}


def rpc(server, method, params):
    counter["requests"] = counter["requests"] + 1
    message = {"jsonrpc": "2.0", "id": counter["requests"], "method": method, "params": params}
    server.stdin.write(json.dumps(message) + "\n")
    server.stdin.flush()
    return json.loads(server.stdout.readline())["result"]


def connect(script):
    server = subprocess.Popen(
        [sys.executable, script],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    rpc(server, "initialize", {
        "protocolVersion": "2025-11-25",
        "capabilities": {},
        "clientInfo": {"name": "agents-101", "version": "1.0"},
    })
    server.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
    server.stdin.flush()
    return server


tools = []
server_for = {}
for script in ["14_files_server.py", "14_time_server.py"]:
    server = connect(script)
    for tool in rpc(server, "tools/list", {})["tools"]:
        tools.append({
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["inputSchema"],
            },
        })
        server_for[tool["name"]] = server


def chat(messages):
    response = requests.post(
        OPENROUTER_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model, "messages": messages, "tools": tools},
    )
    return response.json()


def run_tool(call):
    name = call["function"]["name"]
    arguments = json.loads(call["function"]["arguments"])
    result = rpc(server_for[name], "tools/call", {"name": name, "arguments": arguments})
    text = ""
    for piece in result["content"]:
        if piece["type"] == "text":
            text = text + piece["text"]
    return text


print("Tools:", ", ".join(server_for))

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

`server_for` is a dictionary from each tool's name to the server that has it. `", ".join(server_for)` joins the dictionary's keys, the tool names, with commas.

Run it from the `src` folder:

```bash
uv run 15_mcp_chat.py
```

A session looks something like:

```
Tools: list_files, read_file, write_file, get_current_time
you: What is in meeting.txt? One line.
  [ read_file {"path": "meeting.txt"} -> Shop meeting, Friday We agreed to open o ]
model: meeting.txt contains meeting notes: a Friday shop meeting where they agreed to open on Sundays, Ravi will order the new signboard by Friday, and rent goes up next month.
you: What time is it in Kolkata?
  [ get_current_time {"timezone": "Asia/Kolkata"} -> Monday 05 October 2026, 20:22 ]
model: It's 8:22 PM on Monday, October 5, 2026 in Kolkata.
you: Save a file todo.txt with: call Ravi, pay rent.
  [ write_file {"path": "todo.txt", "content": "call Ravi, pay rent"} -> Wrote 19 characters to todo.txt ]
model: Saved todo.txt with "call Ravi, pay rent".
you: What files do I have?
  [ list_files {} -> meeting.txt todo.txt ]
model: You have two files: meeting.txt and todo.txt.
you: quit
```

Two servers, four tools, one model, and the model picked the right tool each time, whichever server it lived on.

MCP changes where tools live, not how the model uses them, and that is its value: anyone can write a server, and every MCP client can use it without writing a schema or a function. The cost is the one from Lesson 12, multiplied. Every tool of every connected server is described in every request, whether the task needs it or not. Connect the servers a task needs, not every server you have.

## Exercise

1. Ask `15_mcp_chat.py` to write a file called `today.txt` that says what the date is in Kolkata. How many rounds of tools does that need, and what does the program do?
2. Count the input tokens of a request with all four tools, as in Lesson 12. How many does each tool add?
3. Start `15_mcp_chat.py`, save a file, quit, and start it again. Does the model still find the file? Why?
4. Write a third server with a tool of your own, and add it to the list of scripts in `15_mcp_chat.py`.

## Left out on purpose

We didn't use the client side of the `mcp` package, which does what `rpc` and `connect` do, and more. Writing them by hand shows the messages; the package is what you would use in a larger program.

## Stuck?

**`FileNotFoundError` or the program hangs at start.**
The program looks for `14_files_server.py` and `14_time_server.py` in the folder it runs from. Run it from the `src` folder, where the servers are.

**`KeyError: 'result'`.**
The server replied with an `error` instead of a `result`, for example because the method name is misspelled. Print the reply to read it.

**The model uses a tool, but the result is empty.**
The server's result had no text pieces. Print `result` in `run_tool` to see what it sent.

---

Next: [Lesson 16: Skills](16-skills.md)
