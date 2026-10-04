# Lesson 12: Tool schemas

## The idea

Ask a model what time it is, and it cannot tell you. It is stateless and was trained in the past (Lesson 1): nothing in the request says what time it is now. Your program, though, can read the clock in one line of Python.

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
question = [{"role": "user", "content": "What time is it in Tokyo right now?"}]

data = chat(question, {})
print(data["choices"][0]["message"]["content"])
```

You see something like:

```
I don’t have access to a live clock, so I can’t give the exact current time in Tokyo right now.

Tokyo uses **Japan Standard Time (JST)**, which is **UTC+9** year-round (no daylight saving). If you tell me the current UTC time, I can convert it for you.
```

The model knows a lot about Tokyo, but not what time it is now.

### Describing a tool

A tool is described with a dictionary. Its `function` part has three things the model reads:

- `name`: what to call it.
- `description`: what it does and when to use it, in plain words.
- `parameters`: the arguments it takes, written as a **JSON Schema**. JSON Schema is a standard way to describe what a piece of JSON should look like. Here it says the arguments are an object with one property, `timezone`, which is a string and is required.

```python
get_current_time = {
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
}
```

IANA time zone names, such as `Asia/Kolkata`, are the standard names for time zones that computers use.

### The model asks

Send the same question with the tool in the `tools` parameter, a list of every tool the model may ask for:

```python
data = chat(question, {"tools": [get_current_time]})
choice = data["choices"][0]
print(choice["finish_reason"])
print(json.dumps(choice["message"], indent=2))
```

You see something like:

```
tool_calls
{
  "role": "assistant",
  "content": null,
  "refusal": null,
  "reasoning": "Simple query - need current time in Tokyo.",
  "tool_calls": [
    {
      "type": "function",
      "index": 0,
      "id": "call_91fbdc3c4f7d4f9696963502",
      "function": {
        "name": "get_current_time",
        "arguments": "{\"timezone\": \"Asia/Tokyo\"}"
      }
    }
  ],
  "reasoning_details": [ ... ]
}
```

The reply is not an answer: `content` is empty. `finish_reason` is `tool_calls`: the model stopped because it wants a tool run. The message has a `tool_calls` list, and each item is one request:

- `id`: a name for this request, so the result can be matched to it later.
- `function.name`: the tool to run.
- `function.arguments`: the arguments, as a JSON string.

The model read the description and chose `Asia/Tokyo`, the format the schema asked for. The arguments arrive as a string of JSON, not a dictionary, so turn them into one with `json.loads`:

```python
call = choice["message"]["tool_calls"][0]
arguments = json.loads(call["function"]["arguments"])
print(call["function"]["name"])
print(arguments["timezone"])
```

You see:

```
get_current_time
Asia/Tokyo
```

### The model decides

Having a tool does not mean the model uses it. Ask something the tool does not help with:

```python
data = chat([{"role": "user", "content": "What is the capital of Japan?"}], {"tools": [get_current_time]})
choice = data["choices"][0]
print(choice["finish_reason"])
print(choice["message"]["content"])
```

You see something like:

```
stop
The capital of Japan is **Tokyo**.

Tokyo has been Japan's capital since 1868, ...
```

It answered directly. Now ask about two places at once:

```python
data = chat([{"role": "user", "content": "What time is it in Tokyo and in London?"}], {"tools": [get_current_time]})
for call in data["choices"][0]["message"]["tool_calls"]:
    print(call["function"]["name"], call["function"]["arguments"])
```

You see something like:

```
get_current_time {"timezone": "Asia/Tokyo"}
get_current_time {"timezone": "Europe/London"}
```

Two requests in one reply, one for each city. A program that runs tools has to handle every item in the list, not just the first.

### What a tool costs

Tool descriptions are part of the request, so they are tokens the model reads every time (Lesson 3). Compare the input tokens of the same question with and without the tool:

```python
without = chat(question, {})
with_tool = chat(question, {"tools": [get_current_time]})
print(without["usage"]["prompt_tokens"], "without the tool")
print(with_tool["usage"]["prompt_tokens"], "with the tool")
```

You see something like:

```
39 without the tool
339 with the tool
```

One small tool added 300 tokens to every request that offers it.

## Build it

Describe a second tool. Models are unreliable at counting days between dates, but Python's `date` does it exactly. Write a schema for a `days_between` tool that takes two dates, and offer the model both tools:

```python
days_between = {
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
}

tools = [get_current_time, days_between]

data = chat([{"role": "user", "content": "How many days are there from 3 March 2025 to 17 November 2025?"}], {"tools": tools})
for call in data["choices"][0]["message"]["tool_calls"]:
    print(call["function"]["name"], call["function"]["arguments"])
```

You see something like:

```
days_between {"start":"2025-03-03","end":"2025-11-17"}
```

The model picked the right tool, and wrote both dates in the format the description asked for.

The description is all the model knows about your tool. It guessed `Asia/Tokyo` well because time zone names are common knowledge, but for your own tools, whose names mean nothing to it, the description is everything. Say what the tool does, when to use it, and exactly what each argument looks like. Keep the list of tools short, and make each one clearly different from the others: every tool is read on every request, and two tools that overlap leave the model guessing which to use.

## Exercise

1. Ask `What is the date today in Kolkata?` with the `get_current_time` tool. Does the model use it?
2. Remove the `description` of the `timezone` argument and ask about Tokyo again a few times. Do the arguments change?
3. Ask `How many days until 1 January 2027?` with both tools. Which tools does the model ask for, and why might it need two?
4. How many input tokens does the `days_between` tool add?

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
