# Lesson 16: Skills

## The idea

The system message (Lesson 7) is where you tell the model how to do its job. Some jobs need detailed instructions: a house style, a format, the steps of a procedure. An agent that does many jobs needs many sets of instructions, and if all of them sit in the system message, every request carries all of them, whatever it is about. That costs tokens on every request (Lesson 10) and fills the context window (Lesson 3) with instructions that mostly don't apply.

A **skill** is a set of instructions the model loads only when it needs them. Each skill is a folder with a file called `SKILL.md`. The file starts with a short header giving the skill's `name` and a `description` of when to use it, and the instructions follow. The format was introduced by Anthropic in 2025 for its own agents, and other agent tools have since taken it up.

A skill is not a new kind of thing for the model to understand. It reaches the model in two ordinary ways: as a few lines of text in the system message, and through a tool that returns the instructions when asked.

The trick is in what the model sees. The system message lists only the name and description of each skill, a line or two each. When a request matches a description, the model asks for the skill with a tool, and your program sends back the full instructions. The rest stay on disk.

## Try it

### The problem

In the `src` folder, start a notebook called `16_skills`. In the first cell:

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

Ask for a line for a shop's report:

```python
question = {"role": "user", "content": "My shop made 12345678 rupees this year and spent 4567890. Write one line for my report with both amounts and the profit."}

data = chat([question], {})
print(data["choices"][0]["message"]["content"])
```

You see something like:

```
Revenue: ₹12,345,678; Expenditure: ₹4,567,890; Profit: ₹7,777,788.
```

The sums are right, but the digits are grouped in threes, the international way. A reader in India expects lakhs and crores: 1,23,45,678.

### Writing a skill

Write the house style down as a skill. In the `src` folder, make a folder called `skills`, and inside it a folder called `indian-numbers`. Skill names use lowercase words joined by hyphens, and the folder has the same name as the skill. In it, create `SKILL.md`:

```markdown
---
name: indian-numbers
description: How to write amounts of money for Indian readers, in lakhs and crores. Use whenever a reply contains an amount in rupees.
---

# Writing amounts for Indian readers

- Group the digits the Indian way: the last three digits, then groups of two. 12345678 is written 1,23,45,678.
- Put ₹ in front, with no space: ₹1,23,45,678.
- After any amount of one lakh or more, give it in words in brackets, in lakhs or crores, to two decimal places: ₹1,23,45,678 (₹1.23 crore).
- One lakh is 1,00,000. One crore is 1,00,00,000.
- Never use millions or billions.
```

The part between the two `---` lines is the header. Everything after it is the instructions.

Write a second skill, so the model has a choice. Make a folder `skills/shop-minutes` with this `SKILL.md`:

```markdown
---
name: shop-minutes
description: The format for the minutes of a shop's meetings. Use when asked to turn meeting notes into minutes.
---

# Shop meeting minutes

Write plain text, with no Markdown, no tables and no blanks to fill in. Use up to three headings, in capitals, each followed by lines starting with "- ":

DECIDED: one line per decision.
TO DO: one line per task, written as "who: what, by when". If no one or no date was named, write "unassigned" or "no date".
NOTED: anything else worth remembering.

Leave out a heading that has nothing under it.
```

### Reading the skills

Write a function that reads a skill's file and splits it into its header and its instructions, and read every skill in the `skills` folder:

```python
def read_skill(name):
    with open(os.path.join("skills", name, "SKILL.md")) as file:
        text = file.read()
    start, header, body = text.split("---", 2)
    skill = {"body": body.strip()}
    for line in header.strip().splitlines():
        key, value = line.split(":", 1)
        skill[key.strip()] = value.strip()
    return skill


skills = []
for name in sorted(os.listdir("skills")):
    skills.append(read_skill(name))

for skill in skills:
    print(skill["name"], "-", skill["description"])
```

You see:

```
indian-numbers - How to write amounts of money for Indian readers, in lakhs and crores. Use whenever a reply contains an amount in rupees.
shop-minutes - The format for the minutes of a shop's meetings. Use when asked to turn meeting notes into minutes.
```

- `os.path.join` builds the path `skills/indian-numbers/SKILL.md` in the right form for your computer.
- `text.split("---", 2)` cuts the text at the first two `---` lines into three parts: the empty text before the first, the header, and the instructions.
- `line.split(":", 1)` cuts a header line at its first colon into the key and the value.
- `os.listdir("skills")` lists the folders in `skills`, and `sorted` puts them in order.

### Offering the skills

The system message lists each skill by name and description, and a tool lets the model load one:

```python
system = "You can use skills: instructions for particular jobs. Before doing a job that matches a skill, load it with the load_skill tool and follow it.\n\nSkills:\n"
for skill in skills:
    system = system + "- " + skill["name"] + ": " + skill["description"] + "\n"

load_skill = {
    "type": "function",
    "function": {
        "name": "load_skill",
        "description": "Load the full instructions of a skill, by its name.",
        "parameters": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "The name of the skill."}},
            "required": ["name"],
        },
    },
}

print(system)
```

You see:

```
You can use skills: instructions for particular jobs. Before doing a job that matches a skill, load it with the load_skill tool and follow it.

Skills:
- indian-numbers: How to write amounts of money for Indian readers, in lakhs and crores. Use whenever a reply contains an amount in rupees.
- shop-minutes: The format for the minutes of a shop's meetings. Use when asked to turn meeting notes into minutes.
```

### The round trip

The same round trip as in Lesson 13. When the model asks for a skill, send back its instructions:

```python
def ask(question):
    messages = [{"role": "system", "content": system}, question]
    data = chat(messages, {"tools": [load_skill]})
    message = data["choices"][0]["message"]
    messages.append(message)
    if message.get("tool_calls"):
        for call in message["tool_calls"]:
            name = json.loads(call["function"]["arguments"])["name"]
            print("[loading skill", name + "]")
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": read_skill(name)["body"]})
        data = chat(messages, {"tools": [load_skill]})
    print(data["choices"][0]["message"]["content"])


ask(question)
```

You see something like:

```
[loading skill indian-numbers]
**Income ₹1,23,45,678 (₹1.23 crore), expenditure ₹45,67,890 (₹45.68 lakh), profit ₹77,79,788 (₹77.80 lakh).**

Figures:
- Income: 12345678 − 4567890 = 7779788 profit
- All three amounts written in Indian digit grouping with the words in brackets, as per the skill.
```

The model saw a rupee amount, matched it to the description of `indian-numbers`, loaded it, and followed it: lakhs and crores, ₹ in front, words in brackets.

Check the profit, though. 12345678 minus 4567890 is 7777788, and this run got it wrong. Without the skill, the same model got it right. A skill shapes how the model writes; it does not make its arithmetic reliable. For sums that must be right, give the model a tool that does them, with Python doing the arithmetic. Now some meeting notes:

```python
ask({"role": "user", "content": "Write these notes up as minutes: we agreed to open on Sundays, Ravi will order the new signboard by Friday, rent goes up next month."})
```

You see something like:

```
[loading skill shop-minutes]
DECIDED
- The shop will open on Sundays.

TO DO
- Ravi: order the new signboard, by Friday.

NOTED
- Rent goes up next month.
```

It picked the other skill. And a question no skill matches:

```python
ask({"role": "user", "content": "What is the capital of Japan?"})
```

You see something like:

```
The capital of Japan is **Tokyo**.
```

No skill was loaded.

### What it saves

Compare the input tokens of a system message that lists the skills with one that holds all their instructions:

```python
everything = "Follow these instructions.\n\n"
for skill in skills:
    everything = everything + skill["body"] + "\n\n"

hello = {"role": "user", "content": "Hello!"}
listed = chat([{"role": "system", "content": system}, hello], {"tools": [load_skill]})
full = chat([{"role": "system", "content": everything}, hello], {})
print(listed["usage"]["prompt_tokens"], "with the skills listed")
print(full["usage"]["prompt_tokens"], "with all the instructions")
```

You see something like:

```
402 with the skills listed
275 with all the instructions
```

With two short skills, listing them costs more than including them: the `load_skill` tool itself takes tokens, as every tool does (Lesson 12). But the listed version stays nearly the same size as skills are added, a line each, while the full version grows by every word of every skill. A real agent may have dozens of skills, each pages long, and a line per skill in the system message is all it ever carries until one is needed.

## Build it

Write a skill of your own and give the chat program every skill in the folder. In the `src` folder, create `16_skill_chat.py`:

```python
import json
import os

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["OPENROUTER_MODEL"]
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def read_skill(name):
    with open(os.path.join("skills", name, "SKILL.md")) as file:
        text = file.read()
    start, header, body = text.split("---", 2)
    skill = {"body": body.strip()}
    for line in header.strip().splitlines():
        key, value = line.split(":", 1)
        skill[key.strip()] = value.strip()
    return skill


skill_names = sorted(os.listdir("skills"))

system = "You are a helpful assistant. You can use skills: instructions for particular jobs. Before doing a job that matches a skill, load it with the load_skill tool and follow it.\n\nSkills:\n"
for name in skill_names:
    skill = read_skill(name)
    system = system + "- " + skill["name"] + ": " + skill["description"] + "\n"

tools = [
    {
        "type": "function",
        "function": {
            "name": "load_skill",
            "description": "Load the full instructions of a skill, by its name.",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string", "description": "The name of the skill."}},
                "required": ["name"],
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


def run_tool(call):
    name = json.loads(call["function"]["arguments"])["name"]
    if name not in skill_names:
        return "Error: there is no skill called " + name
    return read_skill(name)["body"]


print("Skills:", ", ".join(skill_names))

messages = [{"role": "system", "content": system}]

while True:
    text = input("you: ")
    if text == "quit":
        break
    messages.append({"role": "user", "content": text})

    message = chat(messages)["choices"][0]["message"]
    messages.append(message)

    if message.get("tool_calls"):
        for call in message["tool_calls"]:
            print("  [ loading skill", call["function"]["arguments"], "]")
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": run_tool(call)})
        message = chat(messages)["choices"][0]["message"]
        messages.append(message)

    if message.get("tool_calls"):
        print("model: (asked for more tools; this program only runs one round)")
        messages.pop()
    else:
        print("model:", message["content"])
```

Before you run it, add a skill of your own: a folder in `skills` with a `SKILL.md`, for a job you know how you want done. It could be the format of a leave letter, the way your college writes dates, or how to reply to a customer complaint. Then run it from the `src` folder:

```bash
uv run 16_skill_chat.py
```

A session with the two skills from Try it looks something like:

```
Skills: indian-numbers, shop-minutes
you: We sold 250000 rupees of tea and 1875000 of snacks. Give me the total.
  [ loading skill {"name":"indian-numbers"} ]
model: **Total: ₹21,25,000 (₹21.25 lakh)**

That's tea ₹2,50,000 plus snacks ₹18,75,000.
you: And what was the total for tea and snacks in words only?
model: Twenty-one point two five lakh rupees.
you: quit
```

A loaded skill stays in the history, so later turns can use it without loading it again.

Use a skill for know-how: how a job should be done. Use a tool for an action: something only your program can do, like reading the clock. The description decides whether a skill is ever used, just as with tools: the model only sees that line, so say what the skill is for and when to use it, in the words a request would use. Keep each skill to one job; a skill that covers many jobs gets loaded for all of them.

## Exercise

1. Change the description of `indian-numbers` to `Number formatting.` and ask the money question again. Is the skill still loaded?
2. Ask for the money line and the minutes in one message. Which skills does the model load?
3. Add a line to `indian-numbers` asking for amounts in Telugu words too, and ask the money question. Does the reply follow it?
4. Measure the tokens again, with ten copies of the two skills in the full system message. How do the two numbers compare now?

## Left out on purpose

We didn't cover skills that bring files with them, such as templates or scripts the model can run. A skill folder can hold more files next to `SKILL.md`; using them needs tools that read files and run programs, which come in Part 4.

## Stuck?

**`FileNotFoundError` for `skills`.**
The program looks for the `skills` folder in the folder it runs from. Run it from `src`, and check that `skills` is inside `src`.

**`ValueError: not enough values to unpack`.**
A `SKILL.md` does not start with a header between two `---` lines, or a header line has no colon. Check the top of each file.

**The model never loads a skill.**
Check that the system message lists the skills, by printing `system`, and that the request has the `load_skill` tool. Then make the description say plainly when to use the skill.

---

Next: [Lesson 17: Subagents](17-subagents.md)
