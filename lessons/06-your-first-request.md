# Lesson 6: Your first request

## The idea

You talk to an LLM by sending an HTTP request (Lesson 1). If HTTP or the `requests` package is new to you, Python 101 covers both in Lessons 21 and 22.

The request goes to the chat completions endpoint:

```
https://openrouter.ai/api/v1/chat/completions
```

It is a `POST` request with three parts:

- the **URL** above
- an **`Authorization` header** holding your API key, which tells OpenRouter whose account to charge
- a **JSON body** holding the name of the model and the messages to send it

The response is JSON too. It holds the model's reply, and also how many tokens the request used and what it cost.

This lesson sends one message and reads one reply. Lesson 7 covers conversations.

## One API for the whole course

Every time a program calls an LLM, it sends one individual request: a list of `messages` goes in, and a reply comes out. The format of these requests is OpenAI's **chat completions API**. OpenAI introduced it in 2023, when it opened the models behind ChatGPT to developers. Before that, its API took a single block of text and continued it.

ChatGPT made OpenAI the first provider most developers tried, so most tools and programs were written against its API. When other providers came along, they had two choices: invent their own format and ask every developer to rewrite their code, or accept OpenAI's format, so that existing code worked after changing one URL and one key. Many chose the second. Today, most providers, routers such as OpenRouter, and programs that run open models on your own machine accept the chat completions format. Libraries and frameworks support it too.

That makes it a **de facto standard**: a standard because nearly everyone uses it, not because a committee decided it.

Some providers also have their own formats for individual requests. Anthropic has the Messages API, and OpenAI has a newer one called the Responses API. This course uses only the chat completions API for every request it sends to an LLM. What you learn about messages, tools and streaming in Part 2 works with any provider that accepts the format, and changing the model or provider means changing a name, not rewriting code. Agents, which come later, are built from many of these individual requests.

## Try it

Open a terminal, move into your project folder and start Jupyter Notebook:

```bash
cd agents-101
uv run jupyter notebook
```

In the browser, open the `src` folder, then click **New**, then **Notebook**. Name it `06_first_request`.

In the first cell, type:

```python
import os

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
print(model)
```

Run the cell (Ctrl + Enter, or Cmd + Enter on a Mac). You see the model name from your `.env` file:

```
deepseek/deepseek-v4.1-flash
```

`load_dotenv()` reads your `.env` file and puts each line into the environment. `override=True` makes the values in `.env` win over any with the same name already set on your computer, so `.env` is the one place to change them. `os.environ` is a dictionary of everything in the environment, so `os.environ["OPENROUTER_API_KEY"]` gets your key. Your key is never typed in the notebook, which is the point. Print the model name, not the key.

`OPENROUTER_URL` holds the address of the chat completions endpoint. Every request in this course goes to it, so it is written once, here, and used by name everywhere else. A name in capitals marks a value that never changes while the program runs, called a **constant**.

In the next cell, send the request:

```python
response = requests.post(
    OPENROUTER_URL,
    headers={"Authorization": f"Bearer {api_key}"},
    json={
        "model": model,
        "messages": [{"role": "user", "content": "Say hello in five words."}],
    },
)
print(response.status_code)
```

Run it. It takes a few seconds, because the model thinks before it answers (Lesson 4). You see:

```
200
```

`200` means the request worked. Going through the code:

- `requests.post` sends a `POST`. Its first argument is the URL, `OPENROUTER_URL`.
- `headers` is a dictionary of headers. `Authorization: Bearer <key>` is how every request proves who it is from.
- `json` is the body. `requests` turns the dictionary into JSON and sets `content-type: application/json` for you.
- `"model"` names the model to use.
- `"messages"` is a list of messages. Here there is one, from the `user`, which is you. Its `content` is the text. Lesson 7 covers roles.

`.json()` turns the response into a dictionary:

```python
data = response.json()
print(data["choices"][0]["message"]["content"])
```

You see the model's reply. Yours will differ, because outputs vary (Lesson 1):

```
Hello, nice to meet you!
```

The reply sits inside `choices`, which is a list. The format comes from OpenAI's API, which can return several replies to one request, and that is why `choices` is a list. This model, like most, returns exactly one, so you take item `0`. Its `message` has a `role` and the `content`. Look at everything at the top level of the response:

```python
print(data.keys())
```

You see:

```
dict_keys(['id', 'object', 'created', 'model', 'provider', 'system_fingerprint', 'service_tier', 'choices', 'usage'])
```

The ones to know:

| Key | What it holds |
|---|---|
| `model` | The model that answered |
| `provider` | The provider that ran it |
| `choices` | The reply, in a list with one item |
| `usage` | The tokens the request used, and its cost |

Now look at the choice itself:

```python
choice = data["choices"][0]
print(choice["finish_reason"])
print(choice["message"]["role"])
```

You see:

```
stop
assistant
```

`finish_reason` says why the model stopped. `stop` means it finished its answer (Lesson 1). The reply's role is `assistant`, which is the name for the model's side of a conversation.

Now `usage`. Print the whole block first. `json.dumps` with `indent=2` (Python 101, Lesson 16) lays out the nested dictionaries so they are easy to read:

```python
import json

usage = data["usage"]
print(json.dumps(usage, indent=2))
```

You see something like:

```
{
  "prompt_tokens": 36,
  "completion_tokens": 141,
  "total_tokens": 177,
  "cost": 0.000108,
  "is_byok": false,
  "prompt_tokens_details": {
    "cached_tokens": 0,
    "cache_write_tokens": 0,
    "audio_tokens": 0,
    "video_tokens": 0
  },
  "cost_details": {
    "upstream_inference_cost": 0.000108,
    "upstream_inference_prompt_cost": 6.48e-06,
    "upstream_inference_completions_cost": 0.00010152
  },
  "completion_tokens_details": {
    "reasoning_tokens": 135,
    "image_tokens": 0,
    "audio_tokens": 0
  }
}
```

This lesson uses four of these fields. Print them one by one:

```python
print(usage["prompt_tokens"])
print(usage["completion_tokens"])
print(usage["completion_tokens_details"]["reasoning_tokens"])
print(usage["cost"])
```

You see something like:

```
36
141
135
0.000108
```

- `prompt_tokens` is what you sent. You wrote five words, and the count is more than that, because messages carry a few extra tokens of formatting.
- `completion_tokens` is what the model produced. The reply was five words, but the count is over a hundred, because it includes the model's thinking.
- `reasoning_tokens` is the part of that spent thinking (Lesson 4). Most of the output is thinking, even for a five-word answer.
- `cost` is the price of the request in US dollars. Here it is a hundredth of a cent. You are charged for the thinking tokens too (Lesson 2).

## Build it

Wrap the request in a function that takes a question and returns the reply:

```python
def ask(question):
    response = requests.post(
        OPENROUTER_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": model,
            "messages": [{"role": "user", "content": question}],
        },
    )
    data = response.json()
    return data["choices"][0]["message"]["content"]
```

Ask it some questions:

```python
print(ask("What is the capital of France?"))
print(ask("Explain what a token is in one sentence."))
```

Ask the first question twice. The wording may change between runs, even though the question did not.

## Exercise

1. Ask a question of your own with `ask`.
2. Change `ask` so it returns the whole `data` dictionary, and print the `model` and `provider` for a question of your choice. Which provider answered?
3. Send a request with the `headers` line removed. What status code do you get?
4. Change `"role": "user"` to `"role": "robot"` and send the request. What status code do you get? Print `response.text` to read the error.

## Left out on purpose

We didn't cover roles, how to hold a conversation, the settings that change how the model answers, streaming, or what to do when a request fails. Those come in the next lessons.

## Stuck?

**`KeyError: 'OPENROUTER_API_KEY'`.**
Python cannot find your `.env` file. Check that `.env` is in the `agents-101` folder, not in `src`, that its name is exactly `.env`, and that it has the line `OPENROUTER_API_KEY=...`. Then restart the notebook: stop Jupyter Notebook with Ctrl + C in the terminal, start it again, and run the cell again.

**`ModuleNotFoundError: No module named 'dotenv'` or `'requests'`.**
You started Jupyter Notebook from outside the project. Open a terminal, go into the `agents-101` folder, and run `uv run jupyter notebook` there.

**The status code is `401`.**
OpenRouter did not accept your key. Check that the `Authorization` header is there and that the key in `.env` is complete, with no spaces and no quotes around it.

**The status code is `402`.**
Your account has no credit. Add some on the OpenRouter credits page (Lesson 0).

**It takes a long time.**
Thinking models can take several seconds. If it takes over a minute, run the cell again.

---

Next: [Lesson 7: Messages and roles](07-messages-and-roles.md)
