# Lesson 14: MCP servers

## The idea

The tools in Lesson 13 live inside one program. A second program that wants them has to copy the functions, the schemas and `run_tool`. An app you did not write, such as a chat app or a code editor with an AI assistant, cannot use them at all.

The **Model Context Protocol (MCP)** solves this. It is an open standard, introduced by Anthropic in 2024, for putting tools in a separate program, called an **MCP server**, that any app which speaks MCP can connect to and use. Many AI apps and editors speak it, so a tool written once as an MCP server works in all of them, and there are already MCP servers for many services you may want an agent to use, file access among them.

To the model, a tool from an MCP server is an ordinary tool, the same kind as in Lesson 13. MCP changes where the tool lives and how your program reaches it, not what the model sees. Lesson 15 shows this.

The program that connects to a server is the **client**. They talk by sending JSON messages back and forth. A local server runs as a separate program that the client starts, and the messages travel through that program's input and output, one message per line. Servers can also run on another computer and be reached over HTTP; this lesson uses a local one.

This lesson writes a server, and then talks to it by hand, to see the messages. Lesson 15 gives its tools to a model.

## Try it

The `mcp` package writes the server side for you. In the terminal, in the `agents-101` folder:

```bash
uv add mcp
```

### The server

Move the three file tools from Lesson 13 into a server. In the `src` folder, create `14_files_server.py`:

```python
import os

from mcp.server.mcpserver import MCPServer

server = MCPServer("files")

WORKSPACE = os.path.abspath("workspace")
os.makedirs(WORKSPACE, exist_ok=True)


def safe_path(name):
    path = os.path.abspath(os.path.join(WORKSPACE, name))
    if path != WORKSPACE and not path.startswith(WORKSPACE + os.sep):
        raise ValueError("that path is outside the workspace")
    return path


@server.tool()
def list_files() -> str:
    """List the files in the workspace folder."""
    names = sorted(os.listdir(WORKSPACE))
    if not names:
        return "The workspace is empty."
    return "\n".join(names)


@server.tool()
def read_file(path: str) -> str:
    """Read a text file from the workspace folder and return its contents. Use this whenever the user asks about a file. The path is the file's name, such as notes.txt."""
    with open(safe_path(path)) as file:
        return file.read()


@server.tool()
def write_file(path: str, content: str) -> str:
    """Write text to a file in the workspace folder. If the file already exists, it is replaced. The path is the file's name, such as notes.txt."""
    with open(safe_path(path), "w") as file:
        file.write(content)
    return "Wrote " + str(len(content)) + " characters to " + path


server.run()
```

- `MCPServer("files")` makes a server called `files`.
- `@server.tool()` above a function makes it a tool of the server. Lines starting with `@` like this are called **decorators**: they hand the function below them to something else, here to the server.
- The text in triple quotes under each function, its **docstring**, becomes the tool's description.
- The **type hints** say what each argument is; `path: str` makes `path` a string in the schema, and `-> str` says the tool returns text.
- `server.run()` starts the server and waits for messages.

The functions are Lesson 13's, with the `@server.tool()` lines added. There is no schema in the file: the `mcp` package writes it from each function's name, type hints and docstring. Because the server is a separate program, it has its own copy of the workspace guard: it cannot rely on the client for safety.

You don't run the server yourself. The client starts it.

### Talking to the server

In the `src` folder, start a notebook called `14_mcp_servers`. In the first cell, start the server and write two small functions, one to send a message and one to read the reply:

```python
import json
import os
import subprocess
import sys

os.makedirs("workspace", exist_ok=True)
with open("workspace/meeting.txt", "w") as file:
    file.write("Shop meeting, Friday\nWe agreed to open on Sundays.\n")

server = subprocess.Popen(
    [sys.executable, "14_files_server.py"],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    text=True,
)


def send(message):
    server.stdin.write(json.dumps(message) + "\n")
    server.stdin.flush()


def receive():
    return json.loads(server.stdout.readline())
```

- The first lines make sure `workspace/meeting.txt` exists, so the server has something to read.
- `subprocess.Popen` starts another program and keeps it running alongside yours. `sys.executable` is the Python running your notebook, so the server runs with the same packages.
- `stdin=subprocess.PIPE` and `stdout=subprocess.PIPE` connect to the server's input and output, so you can write to it and read from it. `text=True` means you send and receive text, not bytes.
- `send` writes a message as one line of JSON, and `flush` pushes it out straight away.
- `receive` reads one line and turns it back into a dictionary.

### Saying hello

Every conversation with an MCP server starts with an `initialize` message, in which the client says which version of the protocol it speaks and who it is:

```python
send({
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-11-25",
        "capabilities": {},
        "clientInfo": {"name": "agents-101", "version": "1.0"},
    },
})
print(json.dumps(receive(), indent=2))
```

You see:

```
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "capabilities": {
      "prompts": {
        "listChanged": false
      },
      "resources": {
        "listChanged": false,
        "subscribe": false
      },
      "tools": {
        "listChanged": false
      }
    },
    "protocolVersion": "2025-11-25",
    "serverInfo": {
      "name": "files",
      "version": ""
    }
  }
}
```

The messages follow a standard called **JSON-RPC**: each one names a `method`, the thing to do, and its `params`. A request has an `id`, and the reply carries the same `id`, so you know which request it answers. The server replied with its name and its **capabilities**, the kinds of things it offers. `tools` is one of them.

The client then confirms with a **notification**: a message with no `id`, which gets no reply.

```python
send({"jsonrpc": "2.0", "method": "notifications/initialized"})
```

### Listing the tools

Ask the server what tools it has:

```python
send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
tools = receive()["result"]["tools"]
print(json.dumps(tools[1], indent=2))
```

You see the second tool, `read_file`:

```
{
  "description": "Read a text file from the workspace folder and return its contents. Use this whenever the user asks about a file. The path is the file's name, such as notes.txt.",
  "inputSchema": {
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
  },
  "name": "read_file",
  "outputSchema": { ... }
}
```

Each tool has a `name`, a `description` taken from the docstring, and an `inputSchema`: a JSON Schema like the one you wrote by hand in Lesson 12, written for you from the type hints. Print the names of all three:

```python
for tool in tools:
    print(tool["name"])
```

You see:

```
list_files
read_file
write_file
```

### Calling a tool

Ask the server to run one:

```python
send({
    "jsonrpc": "2.0",
    "id": 3,
    "method": "tools/call",
    "params": {"name": "read_file", "arguments": {"path": "meeting.txt"}},
})
print(json.dumps(receive(), indent=2))
```

You see something like:

```
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "text": "Shop meeting, Friday\nWe agreed to open on Sundays.\n",
        "type": "text"
      }
    ],
    "isError": false,
    "structuredContent": {
      "result": "Shop meeting, Friday\nWe agreed to open on Sundays.\n"
    }
  }
}
```

The result is in `content`, a list of pieces; here one piece of text. `isError` is `false`. Now one that fails:

```python
send({
    "jsonrpc": "2.0",
    "id": 4,
    "method": "tools/call",
    "params": {"name": "read_file", "arguments": {"path": "missing.txt"}},
})
print(json.dumps(receive(), indent=2))
```

You see:

```
{
  "jsonrpc": "2.0",
  "id": 4,
  "result": {
    "content": [
      {
        "text": "Error executing tool read_file",
        "type": "text"
      }
    ],
    "isError": true
  }
}
```

Below it you also see a long traceback. That is the server's log, not the reply: the server prints the errors it catches to its error output, which shows up in your notebook.

The server did not crash. It caught the error and sent it back as a result with `isError` set to `true`, the same idea as `run_tool` in Lesson 13. But the message only says the tool failed, not why: the reason, that `missing.txt` does not exist, went to the log. A model reading this result could not tell what to fix. To give it the reason, catch the error inside the tool and return a message that says what went wrong, as `run_tool` did. The next section does that.

When you are done, stop the server:

```python
server.terminate()
```

## Build it

A second server, for a second job: telling the time. A model cannot know it, and this one returns the reason when something goes wrong. In the `src` folder, create `14_time_server.py`:

```python
from datetime import datetime
from zoneinfo import ZoneInfo

from mcp.server.mcpserver import MCPServer

server = MCPServer("time")


@server.tool()
def get_current_time(timezone: str) -> str:
    """Get the current date and time in a time zone, given as an IANA name such as Asia/Kolkata."""
    try:
        return datetime.now(ZoneInfo(timezone)).strftime("%A %d %B %Y, %H:%M")
    except Exception as error:
        return "Error: " + str(error)


server.run()
```

`ZoneInfo` looks up a time zone by its IANA name, such as `Asia/Kolkata`, and `strftime` writes the date and time as text. Windows has no time zone data of its own, so add the `tzdata` package, which provides it:

```bash
uv add tzdata
```

Then talk to it from the notebook. Start it, say hello, list its tools, and call it twice, once with a real time zone and once with one that does not exist:

```python
server = subprocess.Popen(
    [sys.executable, "14_time_server.py"],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    text=True,
)

send({
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-11-25",
        "capabilities": {},
        "clientInfo": {"name": "agents-101", "version": "1.0"},
    },
})
receive()
send({"jsonrpc": "2.0", "method": "notifications/initialized"})

send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
for tool in receive()["result"]["tools"]:
    print(tool["name"], "-", tool["description"])

for zone in ["Asia/Kolkata", "Asia/Atlantis"]:
    send({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "get_current_time", "arguments": {"timezone": zone}}})
    result = receive()["result"]
    print(result["isError"], result["content"][0]["text"])

server.terminate()
```

You see something like:

```
get_current_time - Get the current date and time in a time zone, given as an IANA name such as Asia/Kolkata.
False Monday 05 October 2026, 20:20
False Error: 'No time zone found with key Asia/Atlantis'
```

This time the failure comes back as ordinary text that names the cause, so the model can read it and try again with a real time zone.

Make a tool an MCP server when more than one program should use it: your own agents, a chat app, an editor. For a tool that only one program uses, a plain function, as in Lesson 13, is simpler. And remember what a server is: a program running on your computer with your permissions. Before you connect an MCP server someone else wrote, make sure you trust it as you would any program you install. A file server that can write is a good example of why.

## Exercise

1. Send `tools/call` for a tool that does not exist. What does the server reply?
2. Send a message with a `method` the server does not know, such as `hello`. What comes back?
3. Call `read_file` with the path `../../.env`. What does the server reply, and why is that the right reply?
4. Add a `delete_file` tool to `14_files_server.py`. Before you do, decide what could go wrong if a model had it, and what you would put in the tool to guard against that.
5. Remove the docstring from `list_files` and list the tools again. What is its description now?

## Left out on purpose

We didn't cover the other two things a server can offer, **resources** (data the app can read) and **prompts** (ready-made messages), or servers reached over HTTP. Tools are what agents use most.

## Stuck?

**`ModuleNotFoundError: No module named 'mcp'`.**
Run `uv add mcp` in the `agents-101` folder, then restart the notebook.

**`receive()` never returns.**
The server is waiting for a message, or it crashed when it started. Check the terminal where Jupyter Notebook runs: the server's errors appear there. Check also that every message you send ends with a new line, which `send` does.

**`json.decoder.JSONDecodeError` from `receive()`.**
The server stopped, so there was nothing to read. Start it again with `subprocess.Popen` and say hello again with `initialize`.

**`ZoneInfoNotFoundError` for every time zone.**
Your computer has no time zone data. Run `uv add tzdata` in the `agents-101` folder.

---

Next: [Lesson 15: Using MCP tools](15-using-mcp-tools.md)
