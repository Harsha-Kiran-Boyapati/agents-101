# Lesson 7: Messages and roles

## The idea

The `messages` list in a request is the conversation. Each message is a dictionary with a `role`, which says who is speaking, and `content`, which is the text.

| Role | Who is speaking | What it is for |
|---|---|---|
| `system` | you, the developer | Instructions for how the model should behave: its job, its tone, its rules. It goes first. |
| `user` | the person using your program | Questions and requests |
| `assistant` | the model | Its earlier replies |

A fourth role, `tool`, carries the results of tool calls. It comes with tools, later in this part. Any other role is rejected with a `400`.

The model is stateless: it knows only the messages in the request it is answering. To hold a conversation, your program keeps the list, adds each new message and each reply to it, and sends the whole list every time.

## Try it

In the `src` folder, start a notebook called `07_messages_and_roles`. In the first cell, load your settings and write a function that sends a list of messages and returns the whole response:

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
```

Run it. Nothing is printed.

### The system message

Ask the same question twice, each time with a different system message:

```python
question = {"role": "user", "content": "What is a token in AI?"}

teacher = chat([
    {"role": "system", "content": "You are a computer science teacher. Answer in one short sentence."},
    question,
])
baby = chat([
    {"role": "system", "content": "You are a baby. Answer in one short sentence."},
    question,
])

print(teacher["choices"][0]["message"]["content"])
print(baby["choices"][0]["message"]["content"])
```

You see something like:

```
A token is a basic unit of text—such as a word, subword, or character—that an AI model processes as input or output.
Token is a little word-chunk that AI gobbles to learn how to talk.
```

The user's question was the same both times. The system message alone decided how it was answered. In a real program, you write the system message and your user never sees it: it is where you describe the job the model is doing for you.

### The model forgets

Send two separate requests:

```python
first = chat([{"role": "user", "content": "My name is Harsha."}])
print(first["choices"][0]["message"]["content"])

second = chat([{"role": "user", "content": "What is my name?"}])
print(second["choices"][0]["message"]["content"])
```

You see something like:

```
Nice to meet you, Harsha! How can I help you today?
I don't know your name. You haven't told me.
```

The second request held only the question, so the model had no way to know the name.

### Send the history

Keep the messages in a list. Add the model's reply to it as an `assistant` message, then add the next question:

```python
messages = [{"role": "user", "content": "My name is Harsha."}]

data = chat(messages)
reply = data["choices"][0]["message"]["content"]
print(reply)

messages.append({"role": "assistant", "content": reply})
messages.append({"role": "user", "content": "What is my name?"})

data = chat(messages)
print(data["choices"][0]["message"]["content"])
```

You see something like:

```
Nice to meet you, Harsha! How can I help you today?
Your name is Harsha.
```

This time the request held all three messages, so the answer was in it.

The model cannot tell who wrote the `assistant` messages. Whatever is in the list as an `assistant` message, it treats as something it said.

## Build it

A chat program is this pattern in a loop. Each turn, it adds what you type, sends the whole list, and adds the reply. A program you run again and again belongs in a `.py` file, not a notebook.

In VS Code, create a file called `07_chat.py` in the `src` folder:

```python
import json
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

while True:
    text = input("you: ")
    if text == "quit":
        break
    messages.append({"role": "user", "content": text})

    data = chat(messages)
    reply = data["choices"][0]["message"]["content"]
    messages.append({"role": "assistant", "content": reply})

    print("model:", reply)
    print("prompt tokens:", data["usage"]["prompt_tokens"])

print(json.dumps(messages, indent=2))
```

Open a terminal in VS Code (**Terminal → New Terminal**), move into `src` and run it:

```bash
cd src
uv run 07_chat.py
```

Type a message and press Enter. Type `quit` to stop.

A session looks something like this:

```
you: Hi, I am Harsha.
model: Hi Harsha! Nice to meet you. How can I help you today?
prompt tokens: 52
you: What is the capital of France?
model: The capital of France is Paris.
prompt tokens: 80
you: What is my name?
model: Your name is Harsha.
prompt tokens: 96
you: quit
```

The prompt tokens go up every turn, because every request carries the whole conversation so far.

After you type `quit`, the program prints the whole `messages` list: the system message, then your messages and the model's replies, in order. That list is everything the model was sent on the last turn.

## Exercise

1. Change the system message so the model answers only in Telugu, or another language you know. Run the chat program and ask it a few questions in English.
2. Build a list in which an `assistant` message says `My favourite colour is green.`, followed by a `user` message asking `What is your favourite colour?`. Send it. What does the model answer?
3. Run the chat program for ten turns. By roughly how much do the prompt tokens grow each turn?
4. In `07_chat.py`, remove the line that appends the reply. Chat for a few turns. What changes?

## Left out on purpose

We didn't cover the `tool` role, the settings that change how the model answers, or what to do when a conversation grows too long for the context window. Those come later.

## Stuck?

**The status code is `400`.**
Check each message. Every one needs a `role` and a `content`, and the role must be `system`, `user` or `assistant`, spelled exactly.

**`KeyError: 'choices'`.**
The request failed, so the response holds an error instead of a reply. Print `data` to read the error.

**The model doesn't remember what I said.**
Check that you append both your message and the model's reply to `messages`, and that you send `messages` itself, not a new list.

**The chat program won't stop.**
Type `quit` in lowercase and press Enter, or press Ctrl + C.

**`No such file` when running `uv run 07_chat.py`.**
The terminal is in the wrong folder. Run it from the `src` folder, and check the file is saved there as `07_chat.py`.

---

Next: [Lesson 8: Request parameters](08-request-parameters.md)
