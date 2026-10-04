# Lesson 10: Usage and cost

## The idea

Every response so far has ended with a `usage` block, and every request has cost a fraction of a cent. An agent does not send one request, though. It sends many, each one carrying the whole conversation so far, its instructions and the results of its tools. Fractions of a cent add up, and they do not add up evenly.

This lesson follows the money: what decides the price of one request, and where the cost of a whole conversation comes from.

## Try it

In the `src` folder, start a notebook called `10_usage_and_cost`. In the first cell:

```python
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

### Thinking is output

Thinking tokens are output tokens, and output costs more than input: for this model, about four times as much. Ask a question that needs working out, with thinking on and off:

```python
question = [{"role": "user", "content": "How many times does the letter r appear in the words strawberry, raspberry and blueberry together? Answer with the number only."}]

for settings in [{"reasoning": {"enabled": False}}, {"reasoning": {"effort": "low"}}]:
    data = chat(question, settings)
    usage = data["usage"]
    print(settings, usage["completion_tokens"], "output tokens", usage["cost"])
```

You see something like:

```
{'reasoning': {'enabled': False}} 2 output tokens 2.7e-06
{'reasoning': {'effort': 'low'}} 217 output tokens 0.00015225
```

A one-word answer with thinking costs many times what it costs without. In Lesson 8 the answer without thinking was wrong, so here the extra cost buys a right answer. In a short chat with thinking on, most of what you pay for is thinking.

### A conversation

Now a conversation. Real agents carry long instructions in their system message; the repeated sentence below stands in for them. Each turn adds a question, sends the whole list, and adds the reply, as in Lesson 7. Print what each turn costs and the running total:

```python
instructions = "You are a helpful assistant. Answer every question in one word. " * 60
messages = [{"role": "system", "content": instructions}]
total = 0

for question in ["Name a fruit.", "Name a colour.", "Name an animal.", "Name a city.", "Name a river.", "Name a planet."]:
    messages.append({"role": "user", "content": question})
    data = chat(messages, {"reasoning": {"enabled": False}})
    messages.append({"role": "assistant", "content": data["choices"][0]["message"]["content"]})
    usage = data["usage"]
    total = total + usage["cost"]
    cached = usage["prompt_tokens_details"]["cached_tokens"]
    print(data["provider"], usage["prompt_tokens"], "in,", usage["completion_tokens"], "out,", cached, "cached,", usage["cost"], "this turn,", round(total, 6), "total")
```

You see something like:

```
Fireworks 790 in, 2 out, 0 cached, 0.0002394 this turn, 0.000239 total
InferenceNet 799 in, 2 out, 768 cached, 9.2e-06 this turn, 0.000249 total
InferenceNet 808 in, 2 out, 768 cached, 9.38e-06 this turn, 0.000258 total
InferenceNet 817 in, 2 out, 768 cached, 9.56e-06 this turn, 0.000268 total
InferenceNet 826 in, 3 out, 768 cached, 1.019e-05 this turn, 0.000278 total
Wafer 836 in, 2 out, 0 cached, 4.3e-05 this turn, 0.000321 total
```

Four things stand out:

- **Input is the bill.** Each turn reads hundreds of tokens and writes a handful. The answers are almost free; what you pay for is sending the instructions and the history again every turn.
- **Input grows.** Every turn carries all the earlier ones, so each turn reads more than the last. Here it grows by only a few tokens a turn, because the answers are one word; in a real conversation it grows by whole replies.
- **Some input is cached.** `cached_tokens` counts input the provider recognised from an earlier request: the start of the list is the same every turn, so a provider can keep it ready instead of reading it again. Cached input is cheaper, by how much depends on the provider: here, the turns that hit the cache cost a small fraction of the ones that did not. Caching only works on the start of the list that has not changed, so keep what never changes, like instructions, at the start.
- **Who answered sets the price.** The model is open-weight, so OpenRouter sends each request to one of many providers, and each sets its own price (Lesson 5). Turns with almost the same tokens can cost several times more or less. `cost` is what you were actually charged, so it is the number to trust, not a price list.

### Your balance

OpenRouter also tells you how much you have spent in total. Send a `GET` to the credits endpoint:

```python
response = requests.get(
    "https://openrouter.ai/api/v1/credits",
    headers={"Authorization": f"Bearer {api_key}"},
)
print(response.json())
```

You see something like:

```
{'data': {'total_credits': 10, 'total_usage': 1.414012957}}
```

`total_credits` is what you have added, and `total_usage` is what you have spent, both in US dollars.

## Build it

Make the cost visible while you chat. In the `src` folder, create `10_cost_chat.py`, the chat program from Lesson 7 with the cost of each turn and the running total printed after each reply:

```python
import os

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def chat(messages):
    response = requests.post(
        OPENROUTER_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model, "messages": messages},
    )
    return response.json()


messages = [
    {"role": "system", "content": "You are a helpful assistant. Keep answers to one or two sentences."},
]
total = 0

while True:
    text = input("you: ")
    if text == "quit":
        break
    messages.append({"role": "user", "content": text})

    data = chat(messages)
    reply = data["choices"][0]["message"]["content"]
    messages.append({"role": "assistant", "content": reply})

    usage = data["usage"]
    total = total + usage["cost"]
    print("model:", reply)
    print("  ", usage["prompt_tokens"], "in,", usage["completion_tokens"], "out, $", usage["cost"], "this turn, $", round(total, 6), "so far")
```

Run it from the `src` folder:

```bash
uv run 10_cost_chat.py
```

A session looks something like:

```
you: What is a token?
model: In AI, a token is a small chunk of text—such as a word, part of a word, or punctuation—that a model processes as a unit. In security, a token can also be a digital credential used to prove identity or authorize access.
   49 in, 286 out, $ 0.0003579 this turn, $ 0.000358 so far
you: And a context window?
model: A context window is the maximum number of tokens a model can process and “remember” at one time, including both the input prompt and its generated output. Once text exceeds that limit, older content must be dropped, summarized, or handled separately.
   110 in, 107 out, $ 9.155e-05 this turn, $ 0.000449 so far
you: Which is bigger?
model: The context window is much bigger—it's a limit measured in tokens, so it typically spans thousands to millions of tokens, while a single token is just one small piece of text.
   167 in, 149 out, $ 9.775e-05 this turn, $ 0.000547 so far
you: quit
```

Watch which number grows: the input, every turn.

When you build an agent, think about cost per task, not per request: add up every request it took to finish the job. Two things drive that total: thinking, which is output, and everything sent again on every request, which is input. In a short chat, thinking dominates. In an agent, with long instructions, a growing history and tool results, input usually does, so that is where to look when a task costs too much. While you are learning, the amounts are tiny and not worth optimising. What is worth doing once is giving your API key a credit limit on the OpenRouter keys page, so that a program stuck in a loop cannot spend all your credit.

## Exercise

1. Run the conversation cell twice. Do the providers and the cached tokens change between runs?
2. Make `instructions` ten times longer and run the conversation again. How does the total cost change?
3. Chat with `10_cost_chat.py` for ten turns. Which turn cost the most?
4. Print `usage["cost_details"]` for one request. Which part of the cost is input, and which is output?

## Left out on purpose

We didn't cover choosing providers yourself. OpenRouter lets you set which providers it may use, or ask for the cheapest, but the defaults are fine for learning.

## Stuck?

**`KeyError: 'cost'`.**
`cost` is added by OpenRouter. If you send requests to a provider directly, its `usage` has the token counts but no cost; work it out from the provider's prices.

**`cached_tokens` is always 0.**
Caching needs a long enough start of the list that repeats exactly, and a provider that caches. Short conversations, or requests that land on different providers, may never hit the cache.

---

Next: [Lesson 11: API errors and rate limits](11-api-errors-and-rate-limits.md)
