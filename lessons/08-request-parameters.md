# Lesson 8: Request parameters

## The idea

The chat program in Lesson 7 sends only `model` and `messages`. Everything else is left to the model's defaults: whether it thinks before answering, how long its reply can be, how much its answers vary. In Lesson 6, almost all the tokens you paid for were thinking you never asked for.

**Parameters** are extra settings in the body of the request that let you decide those things yourself. This lesson tries the three you will hear about most:

- `reasoning`: whether the model thinks first, and how much
- `max_tokens`: the most tokens the model may produce
- `temperature`: how much the answers vary

One of these you will change often, one you will set as a safety net, and one you will mostly leave alone.

Each model supports its own list of parameters. Its page on OpenRouter shows the list.

## Try it

In the `src` folder, start a notebook called `08_request_parameters`. In the first cell, load your settings and write a `chat` function that takes the parameters as a dictionary and adds them to the body:

```python
import os
import time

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

### Turning thinking off

Most of the tokens in each reply are thinking, and you pay for every one, so the first thing to try is turning it off. `reasoning` is a dictionary: `{"enabled": False}` turns thinking off, and `{"effort": "low"}` or `{"effort": "high"}` sets how much the model thinks.

Ask a question that needs some working out, three ways, and time each request as well. `time.time()` gives the current time in seconds, so the difference between two calls is how long the request took:

```python
question = [{"role": "user", "content": "How many times does the letter r appear in the words strawberry, raspberry and blueberry together? Answer with the number only."}]

for settings in [
    {"reasoning": {"enabled": False}},
    {"reasoning": {"effort": "low"}},
    {"reasoning": {"effort": "high"}},
]:
    start = time.time()
    data = chat(question, settings)
    seconds = round(time.time() - start, 1)
    answer = data["choices"][0]["message"]["content"]
    thinking = data["usage"]["completion_tokens_details"]["reasoning_tokens"]
    print(settings, answer, thinking, "thinking tokens", seconds, "seconds")
```

You see something like:

```
{'reasoning': {'enabled': False}} 6 0 thinking tokens 1.7 seconds
{'reasoning': {'effort': 'low'}} 8 209 thinking tokens 1.6 seconds
{'reasoning': {'effort': 'high'}} 8 193 thinking tokens 1.7 seconds
```

Without thinking, the reply is wrong, and it was not even faster. The answer is 8: three in strawberry, three in raspberry, two in blueberry. The model has to name a number straight away, and it reads tokens, not letters (Lesson 2), so it guesses. With thinking, it spells each word out and counts before it answers. On a question this size, low and high effort think about as much, take about as long, and both get it right.

So thinking is not waste: it is what makes the answer right. This is the parameter you will change most. Leave thinking on, start at low effort, and raise it only when the model gets things wrong. Turn it off only for tasks that need no working out, such as reformatting text.

### Capping the cost

Thinking tokens cost money, so the next idea is to put a ceiling on them. `max_tokens` caps how many tokens the model may produce. Ask for an explanation, with thinking on and a cap of 50:

```python
question = [{"role": "user", "content": "Explain what an LLM is."}]

data = chat(question, {"max_tokens": 50})
choice = data["choices"][0]
print(choice["message"]["content"])
print(choice["finish_reason"])
print(data["usage"]["completion_tokens_details"]["reasoning_tokens"])
```

You see:

```
None
length
50
```

There is no reply at all. All 50 tokens went on thinking, because thinking tokens count toward `max_tokens`, and you paid for all 50. `finish_reason` is `length` instead of `stop`: the model was cut off, it did not finish.

Turn thinking off and cap it at 20:

```python
data = chat(question, {"max_tokens": 20, "reasoning": {"enabled": False}})
choice = data["choices"][0]
print(choice["message"]["content"])
print(choice["finish_reason"])
```

You see something like:

```
# What is an LLM?

**LLM** stands for **Large Language Model**. It's
length
```

Now there is a reply, but it stops mid-sentence. The model did not write a shorter answer; it wrote its usual long one and was cut off.

`max_tokens` does not make answers short. It is a safety net: it stops a reply that runs away. Set it well above what a normal reply needs, and leave room for thinking. To get a short answer, ask for one (see Build it).

### Making answers vary

`temperature` is the parameter most people have heard of. When the model picks the next token, it has a list of likely candidates, each with a probability, and it picks one at random according to those probabilities. `temperature` changes how spread out that pick is:

- `0` makes it pick the most likely token almost every time, so the same question gives nearly the same answer.
- Higher values give less likely tokens more of a chance, so the answers should vary more.

It goes from 0 to 2. Ask for a random fruit four times at each end. Thinking is turned off, because many models that think ignore temperature:

```python
question = [{"role": "user", "content": "Give me a random fruit. Reply with one word."}]

for temperature in [0, 1.5]:
    answers = []
    for i in range(4):
        data = chat(question, {"temperature": temperature, "reasoning": {"enabled": False}})
        answers.append(data["choices"][0]["message"]["content"].strip())
    print(temperature, answers)
```

You see something like:

```
0 ['Mango', 'Mango', 'Mango', 'Mango']
1.5 ['Mango', 'Kiwi', 'Mango', 'Mango']
```

`.strip()` removes spaces at the start and end of the reply, which some providers add.

Even at 1.5, close to the top of the range, the model mostly says Mango. Temperature 0 does not promise the same answer every time either: OpenRouter can send each request to a different provider, and providers do not all compute exactly the same way.

Leave temperature at its default. It does little that you can count on, models that think often ignore it, and for an agent you want steady behaviour more than surprise. When you want variety, ask for it in the prompt.

## Build it

Both things that `max_tokens` and `temperature` failed to do, a short answer and varied answers, are easy to get by asking.

A short answer. Put the instruction in a system message:

```python
messages = [
    {"role": "system", "content": "Answer in one sentence."},
    {"role": "user", "content": "Explain what an LLM is."},
]

data = chat(messages, {"reasoning": {"enabled": False}})
print(data["choices"][0]["message"]["content"])
print(data["choices"][0]["finish_reason"])
print(data["usage"]["completion_tokens"])
```

You see something like:

```
An LLM, or large language model, is a type of AI system trained on vast amounts of text to understand and generate human-like language.
stop
29
```

The answer is complete, `finish_reason` is `stop`, and it used only a few more tokens than the reply that was cut off at 20.

Varied answers. Ask for several different ones in one request:

```python
messages = [{"role": "user", "content": "Give me five different fruits, one per line, with no other text."}]

data = chat(messages, {"reasoning": {"enabled": False}})
print(data["choices"][0]["message"]["content"])
```

You see something like:

```
Apple
Banana
Cherry
Mango
Orange
```

Five different fruits from one request, with no temperature at all.

## Exercise

1. Run the thinking cell three times. Does the answer without thinking change between runs?
2. Find a question the model gets right without thinking, and one it gets wrong.
3. Ask `Write a one-line poem about rain.` four times at temperature 0 and four times at 1.5. How different are the answers?
4. Misspell `temperature` as `temprature` and send a request. What happens?

## Left out on purpose

We didn't cover the other parameters, such as `top_p`, `stop` and `seed`. You will rarely need them. Tools are parameters too; they come later in this part.

## Stuck?

**The reply is `None`.**
The model used all of `max_tokens` thinking. Raise `max_tokens`, or turn thinking off.

**A parameter has no effect.**
Check its spelling. A misspelled parameter is not an error: the request succeeds, and the parameter is ignored. Check also that the model supports it, on its OpenRouter page.

**The status code is `400`.**
A value is out of range, such as a temperature above 2. Print `data` to read the error.

---

Next: [Lesson 9: Streaming](09-streaming.md)
