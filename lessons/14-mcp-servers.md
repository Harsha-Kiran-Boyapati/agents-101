# Lesson 14: MCP servers

## The idea

The tools in Lesson 13 live inside one program. A second program that wants them has to copy the functions, the schemas and `run_tool`. An app you did not write, such as a chat app or a code editor with an AI assistant, cannot use them at all.

The **Model Context Protocol (MCP)** solves this. It is an open standard, introduced by Anthropic in 2024, for putting tools in a separate program, called an **MCP server**, that any app which speaks MCP can connect to and use. Many AI apps and editors speak it, so a tool written once as an MCP server works in all of them, and there are already MCP servers for many services you may want an agent to use.

The program that connects to a server is the **client**. They talk by sending JSON messages back and forth. A local server runs as a separate program that the client starts, and the messages travel through that program's input and output, one message per line. Servers can also run on another computer and be reached over HTTP; this lesson uses a local one.

This lesson writes a server, and then talks to it by hand, to see the messages. Lesson 15 gives its tools to a model.

## Try it

The `mcp` package writes the server side for you. In the terminal, in the `agents-101` folder:

```bash
uv add mcp
```

### The server

Move the two tools from Lesson 13 into a server. In the `src` folder, create `14_clock_server.py`:

```python
from datetime import date, datetime
from zoneinfo import ZoneInfo

from mcp.server.mcpserver import MCPServer

server = MCPServer("clock")


@server.tool()
def get_current_time(timezone: str) -> str:
    """Get the current date and time in a time zone, given as an IANA name such as Asia/Kolkata."""
    return datetime.now(ZoneInfo(timezone)).strftime("%A %d %B %Y, %H:%M")


@server.tool()
def days_between(start: str, end: str) -> str:
    """Count the days from one date to another. Dates are written as YYYY-MM-DD."""
    return str((date.fromisoformat(end) - date.fromisoformat(start)).days)


server.run()
```

- `MCPServer("clock")` makes a server called `clock`.
- `@server.tool()` above a function makes it a tool of the server. Lines starting with `@` like this are called **decorators**: they hand the function below them to something else, here to the server.
- The text in triple quotes under each function, its **docstring**, becomes the tool's description.
- The **type hints** (Python 101, Lesson 20) say what each argument is; `timezone: str` makes `timezone` a string in the schema.
- `server.run()` starts the server and waits for messages.

There is no schema in the file. The `mcp` package writes it from the function's name, type hints and docstring.

You don't run the server yourself. The client starts it.

### Talking to the server

In the `src` folder, start a notebook called `14_mcp_servers`. In the first cell, start the server and write two small functions, one to send a message and one to read the reply:

```python
import json
import subprocess
import sys

server = subprocess.Popen(
    [sys.executable, "14_clock_server.py"],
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
      "name": "clock",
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
print(json.dumps(receive(), indent=2))
```

You see (shortened):

```
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "description": "Get the current date and time in a time zone, given as an IANA name such as Asia/Kolkata.",
        "inputSchema": {
          "properties": {
            "timezone": {
              "title": "Timezone",
              "type": "string"
            }
          },
          "required": [
            "timezone"
          ],
          "type": "object",
          "title": "get_current_timeArguments"
        },
        "name": "get_current_time",
        "outputSchema": { ... }
      },
      {
        "description": "Count the days from one date to another. Dates are written as YYYY-MM-DD.",
        ...
        "name": "days_between",
        ...
      }
    ]
  }
}
```

Each tool has a `name`, a `description` taken from the docstring, and an `inputSchema`: a JSON Schema like the one you wrote by hand in Lesson 12, written for you from the type hints.

### Calling a tool

Ask the server to run one:

```python
send({
    "jsonrpc": "2.0",
    "id": 3,
    "method": "tools/call",
    "params": {"name": "get_current_time", "arguments": {"timezone": "Asia/Kolkata"}},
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
        "text": "Sunday 04 October 2026, 14:20",
        "type": "text"
      }
    ],
    "isError": false,
    "structuredContent": {
      "result": "Sunday 04 October 2026, 14:20"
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
    "params": {"name": "get_current_time", "arguments": {"timezone": "Asia/Atlantis"}},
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
        "text": "Error executing tool get_current_time",
        "type": "text"
      }
    ],
    "isError": true
  }
}
```

Below it you also see a long traceback. That is the server's log, not the reply: the server prints the errors it catches to its error output, which shows up in your notebook.

The server did not crash. It caught the error and sent it back as a result with `isError` set to `true`, the same idea as `run_tool` in Lesson 13. But the message only says the tool failed, not why: the reason, that `Asia/Atlantis` does not exist, went to the log. A model reading this result could not tell what to fix. To give it the reason, catch the error inside the tool and return a message that says what went wrong, as `run_tool` did.

When you are done, stop the server:

```python
server.terminate()
```

## Build it

A server can hold data as well as run code. Write a second server that keeps notes in a file. In the `src` folder, create `14_notes_server.py`:

```python
import json
import os

from mcp.server.mcpserver import MCPServer

server = MCPServer("notes")


def load_notes():
    if not os.path.exists("notes.json"):
        return []
    with open("notes.json") as file:
        return json.load(file)


@server.tool()
def add_note(text: str) -> str:
    """Save a short note to read later."""
    notes = load_notes()
    notes.append(text)
    with open("notes.json", "w") as file:
        json.dump(notes, file, indent=2)
    return "Saved. There are now " + str(len(notes)) + " notes."


@server.tool()
def list_notes() -> str:
    """List every saved note."""
    notes = load_notes()
    if not notes:
        return "There are no notes."
    return "\n".join(notes)


server.run()
```

Then talk to it from the notebook. Start it, say hello, list its tools, add a note, and list the notes:

```python
server = subprocess.Popen(
    [sys.executable, "14_notes_server.py"],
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

send({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "add_note", "arguments": {"text": "Buy milk"}}})
print(receive()["result"]["content"][0]["text"])

send({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "list_notes", "arguments": {}}})
print(receive()["result"]["content"][0]["text"])

server.terminate()
```

You see something like:

```
add_note - Save a short note to read later.
list_notes - List every saved note.
Saved. There are now 1 notes.
Buy milk
```

The notes are in `src/notes.json`, and they are still there the next time the server starts.

Make a tool an MCP server when more than one program should use it: your own agents, a chat app, an editor. For a tool that only one program uses, a plain function, as in Lesson 13, is simpler. And remember what a server is: a program running on your computer with your permissions. Before you connect an MCP server someone else wrote, make sure you trust it as you would any program you install.

## Exercise

1. Send `tools/call` for a tool that does not exist. What does the server reply?
2. Send a message with a `method` the server does not know, such as `hello`. What comes back?
3. Add a `delete_notes` tool to `14_notes_server.py` that empties the notes, and check that `tools/list` shows it.
4. Remove the docstring from `list_notes` and list the tools again. What is its description now?

## Left out on purpose

We didn't cover the other two things a server can offer, **resources** (data the app can read) and **prompts** (ready-made messages), or servers reached over HTTP. Tools are what agents use most.

## Stuck?

**`ModuleNotFoundError: No module named 'mcp'`.**
Run `uv add mcp` in the `agents-101` folder, then restart the notebook.

**`receive()` never returns.**
The server is waiting for a message, or it crashed when it started. Check the terminal where Jupyter Notebook runs: the server's errors appear there. Check also that every message you send ends with a new line, which `send` does.

**`json.decoder.JSONDecodeError` from `receive()`.**
The server stopped, so there was nothing to read. Start it again with `subprocess.Popen` and say hello again with `initialize`.

---

Next: [Lesson 15: Using MCP tools](15-using-mcp-tools.md)
