# Lesson 13: Tool calls

## The idea

In Lesson 12 the model asked for `get_current_time` with `Asia/Tokyo`, and the request stopped there. Now finish it: run the function, send the result back, and let the model answer.

The result goes back as part of the conversation. The model is stateless, so the next request has to hold everything: the question, the model's message asking for the tool, and a new message with role `tool` holding the result. That is the `tool` role from Lesson 7.

## Try it

The tools need time zone data. Mac and Linux have it built in; Windows does not, so add the `tzdata` package, which provides it. In the terminal, in the `agents-101` folder:

```bash
uv add tzdata
```

In the `src` folder, start a notebook called `13_tool_calls`. In the first cell:

```python
import json
import os
from datetime import date, datetime
from zoneinfo import ZoneInfo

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

### The tools themselves

So far the tools were only descriptions. Write the Python functions behind them:

```python
def get_current_time(timezone):
    return datetime.now(ZoneInfo(timezone)).strftime("%A %d %B %Y, %H:%M")


def days_between(start, end):
    return str((date.fromisoformat(end) - date.fromisoformat(start)).days)


print(get_current_time("Asia/Kolkata"))
print(days_between("2025-03-03", "2025-11-17"))
```

You see something like:

```
Sunday 04 October 2026, 14:17
259
```

- `ZoneInfo(timezone)` looks up a time zone by its IANA name, and `datetime.now` gives the time there.
- `strftime` writes the date and time as text; `%A` is the day of the week, `%d %B %Y` the date and `%H:%M` the time.
- `date.fromisoformat` reads a date written as `YYYY-MM-DD`. Subtracting two dates gives the gap between them, and `.days` is its length in days.

Both functions return text, because the result goes back to the model inside a message, and a message's content is text.

And the two descriptions from Lesson 12:

```python
tools = [
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "Get the current date and time in a time zone. Use this whenever the user asks about the current time or date anywhere.",
            "parameters": {
                "type": "object",
                "properties": {
                    "timezone": {
                        "type": "string",
                        "description": "An IANA time zone name, such as Asia/Kolkata or Europe/London.",
                    },
                },
                "required": ["timezone"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "days_between",
            "description": "Count the days from one date to another. Use this for any question about how many days lie between two dates.",
            "parameters": {
                "type": "object",
                "properties": {
                    "start": {"type": "string", "description": "The first date, written as YYYY-MM-DD."},
                    "end": {"type": "string", "description": "The second date, written as YYYY-MM-DD."},
                },
                "required": ["start", "end"],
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
        if name == "get_current_time":
            return get_current_time(arguments["timezone"])
        if name == "days_between":
            return days_between(arguments["start"], arguments["end"])
        return "Error: there is no tool called " + name
    except Exception as error:
        return "Error: " + str(error)
```

If the tool fails, `run_tool` does not crash: it returns the error as text. Try it with a time zone that does not exist:

```python
print(run_tool({"function": {"name": "get_current_time", "arguments": '{"timezone": "Asia/Atlantis"}'}}))
```

You see:

```
Error: 'No time zone found with key Asia/Atlantis'
```

### The round trip

Now the whole exchange. Ask, add the model's message to the list, run every tool it asks for, add each result as a `tool` message, and ask again:

```python
messages = [{"role": "user", "content": "What time is it in Tokyo and in London?"}]

data = chat(messages, {"tools": tools})
message = data["choices"][0]["message"]
messages.append(message)

for call in message["tool_calls"]:
    result = run_tool(call)
    print(call["function"]["name"], call["function"]["arguments"], "->", result)
    messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

data = chat(messages, {"tools": tools})
print(data["choices"][0]["message"]["content"])
```

You see something like:

```
get_current_time {"timezone": "Asia/Tokyo"} -> Sunday 04 October 2026, 17:47
get_current_time {"timezone": "Europe/London"} -> Sunday 04 October 2026, 09:47
Here are the current times:

- **Tokyo (JST):** Sunday, 4 October 2026, 17:47 (5:47 PM)
- **London (BST):** Sunday, 4 October 2026, 09:47 (9:47 AM)

Tokyo is 8 hours ahead of London right now — London is still on British Summer Time until late October, after which the gap will grow to 9 hours.
```

Each `tool` message carries the `tool_call_id` of the request it answers, so the model knows which result belongs to which request. Look at the list that the second request sent:

```python
for message in messages:
    print(message["role"], message.get("content"))
```

You see something like:

```
user What time is it in Tokyo and in London?
assistant I'll check the current time in both cities for you.
tool Sunday 04 October 2026, 17:47
tool Sunday 04 October 2026, 09:47
```

The user's question, the model's message asking for two tools, and the two results. From these, the model wrote its answer. It never saw your clock; it saw two strings your program put in the conversation.

### When a tool fails

Ask about a place whose time zone does not exist:

```python
messages = [{"role": "user", "content": "Use the Asia/Atlantis time zone and tell me the time there."}]

data = chat(messages, {"tools": tools})
message = data["choices"][0]["message"]
messages.append(message)

for call in message["tool_calls"]:
    result = run_tool(call)
    print(call["function"]["name"], call["function"]["arguments"], "->", result)
    messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

data = chat(messages, {"tools": tools})
print(data["choices"][0]["message"]["content"])
```

You see something like:

```
get_current_time {"timezone":"Asia/Atlantis"} -> Error: 'No time zone found with key Asia/Atlantis'
I couldn't get a time for that zone — the lookup failed with "No time zone found with key Asia/Atlantis."

That's expected: **Asia/Atlantis isn't a real IANA time zone**. ...

If you tell me which one you had in mind — or the actual city/region — I'll pull the current time for it.
```

The error went back as the result, and the model read it and explained the problem.

Send tool errors back to the model instead of crashing. The model can often recover by itself: it can fix its arguments, try another way, or tell the user what went wrong. A crash ends the conversation.

## Build it

Give the chat program from Lesson 7 the two tools. Each turn, if the model asks for tools, the program runs them, sends the results, and asks again. In the `src` folder, create `13_tool_chat.py`:

```python
import json
import os
from datetime import date, datetime
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

tools = [
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "Get the current date and time in a time zone. Use this whenever the user asks about the current time or date anywhere.",
            "parameters": {
                "type": "object",
                "properties": {
                    "timezone": {
                        "type": "string",
                        "description": "An IANA time zone name, such as Asia/Kolkata or Europe/London.",
                    },
                },
                "required": ["timezone"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "days_between",
            "description": "Count the days from one date to another. Use this for any question about how many days lie between two dates.",
            "parameters": {
                "type": "object",
                "properties": {
                    "start": {"type": "string", "description": "The first date, written as YYYY-MM-DD."},
                    "end": {"type": "string", "description": "The second date, written as YYYY-MM-DD."},
                },
                "required": ["start", "end"],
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


def get_current_time(timezone):
    return datetime.now(ZoneInfo(timezone)).strftime("%A %d %B %Y, %H:%M")


def days_between(start, end):
    return str((date.fromisoformat(end) - date.fromisoformat(start)).days)


def run_tool(call):
    name = call["function"]["name"]
    arguments = json.loads(call["function"]["arguments"])
    try:
        if name == "get_current_time":
            return get_current_time(arguments["timezone"])
        if name == "days_between":
            return days_between(arguments["start"], arguments["end"])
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
            print("  [", call["function"]["name"], call["function"]["arguments"], "->", result, "]")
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
uv run 13_tool_chat.py
```

A session looks something like:

```
you: What time is it in Kolkata?
  [ get_current_time {"timezone":"Asia/Kolkata"} -> Sunday 04 October 2026, 14:18 ]
model: It's 2:18 PM IST on Sunday, 4 October 2026 in Kolkata.
you: How many days from 1 January 2026 to 15 August 2026?
  [ days_between {"start":"2026-01-01","end":"2026-08-15"} -> 226 ]
model: There are 226 days between 1 January 2026 and 15 August 2026.
you: quit
```

Now start the program again, and make this the first question:

```
you: How many days until 1 January 2027?
  [ get_current_time {"timezone":"UTC"} -> Sunday 04 October 2026, 08:48 ]
model: (asked for more tools; this program only runs one round)
```

This question needs two steps: the model has to find out today's date before it can count the days to it. It asked for the time, got it, and then asked for `days_between`, a second round this program does not run. Later in a conversation where the date has already come up, the model can skip the first step, because the date is in the history. Running rounds until the model stops asking is a loop, and that loop is what Part 3 builds. It is what turns a model with tools into an agent.

## Exercise

1. Ask `13_tool_chat.py` a question that needs no tool. What happens?
2. Ask about the time in three cities at once. How many tool calls does the model make in one reply?
3. Change `run_tool` so that it raises errors instead of returning them, and ask about Asia/Atlantis. What happens to the conversation?
4. Add a third tool of your own, such as one that adds two numbers, with its schema and its function. Does the model use it?

## Left out on purpose

We didn't cover running more than one round of tools. That needs the loop from Part 3.

## Stuck?

**`ZoneInfoNotFoundError` for every time zone.**
Your computer has no time zone data. Run `uv add tzdata` in the `agents-101` folder.

**The status code is `400` on the second request.**
Every tool request needs a `tool` message answering it, with the matching `tool_call_id`, right after the model's message. Check that you appended the model's message first, then one result for every item in `tool_calls`.

**`KeyError: 'tool_calls'`.**
The model answered directly. Use `message.get("tool_calls")`, which gives `None` instead of failing.

---

Next: [Lesson 14: MCP servers](14-mcp-servers.md)
