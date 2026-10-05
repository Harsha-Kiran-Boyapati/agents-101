# Lesson 20: Agent harness

## The idea

A model does one thing: messages in, one message out. Everything else an agent does is code around the model. That code builds the messages from the session, sends them, runs the tools the model asks for, saves what happened, and decides when to stop. All of it together is the **harness**.

Lessons 18 and 19 wrote parts of the harness inside each program: the loop, the tools, the session. This lesson gathers them into one place, a class, and adds the part that was missing: limits.

The harness matters as much as the model. The same model in two harnesses is two different agents. The harness decides what the agent can do (its tools), what it remembers (its session), how much it can spend (its limits), and what happens when something goes wrong. A model cannot do any of that for itself. Lesson 18 ended on this: the loop stops only when the model decides to stop, and a model that never decides, or keeps retrying something that cannot work, costs more with every LLM call (Lesson 10). A harness enforces limits that the model cannot talk its way past.

This one limits three things in every turn:

- **LLM calls.** A turn may make at most so many.
- **Cost.** A turn may spend at most so many dollars.
- **Repeats.** If the agent makes the same tool call again and again, it is stuck.

When a limit is reached, the harness does not just cut the agent off. It tells the model it has to stop, and makes one last LLM call, with tools switched off, so the model reports what it did and what is left. You get an answer instead of silence.

## Try it

### A session store

The session code from Lesson 19 was functions that took a session id every time. Move it into a class, which bundles the id with the functions that use it. In the `src` folder, create `session_store.py`:

```python
import json
import os
import time


class SessionStore:
    def __init__(self, session_id):
        os.makedirs("sessions", exist_ok=True)
        self.path = os.path.join("sessions", session_id + ".jsonl")

    def add(self, event):
        event["time"] = time.time()
        with open(self.path, "a") as file:
            file.write(json.dumps(event) + "\n")

    def events(self):
        if not os.path.exists(self.path):
            return []
        events = []
        with open(self.path) as file:
            for line in file:
                events.append(json.loads(line))
        return events
```

`SessionStore("shop")` is a store for the session called `shop`. `add` appends one event, and `events` reads them all back. Nothing else in the program needs to know the data lives in a file, which matters in Part 8, when it stops living in one.

### The harness

In the `src` folder, create `harness.py`:

```python
import json
import os

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


class Harness:
    def __init__(self, store, tools, run_tool, system, max_calls=10, max_cost=0.05, max_repeats=3):
        self.store = store
        self.tools = tools
        self.run_tool = run_tool
        self.system = system
        self.max_calls = max_calls
        self.max_cost = max_cost
        self.max_repeats = max_repeats
        self.api_key = os.environ["OPENROUTER_API_KEY"]
        self.model = os.environ["OPENROUTER_MODEL"]

    def messages(self):
        messages = [{"role": "system", "content": self.system}]
        for event in self.store.events():
            if event["type"] == "user_message":
                messages.append({"role": "user", "content": event["text"]})
            if event["type"] == "llm_call":
                messages.append(event["message"])
            if event["type"] == "tool_result":
                messages.append({"role": "tool", "tool_call_id": event["tool_call_id"], "content": event["result"]})
            if event["type"] == "stopped":
                messages.append({"role": "user", "content": event["note"]})
        return messages

    def call_model(self, use_tools=True):
        body = {"model": self.model, "messages": self.messages(), "tools": self.tools}
        if not use_tools:
            body["tool_choice"] = "none"
        response = requests.post(
            OPENROUTER_URL,
            headers={"Authorization": f"Bearer {self.api_key}"},
            json=body,
            timeout=120,
        )
        data = response.json()
        if "choices" not in data:
            self.store.add({"type": "error", "text": str(data)[:300]})
            return None
        message = data["choices"][0]["message"]
        self.store.add({"type": "llm_call", "model": data["model"], "message": message, "usage": data["usage"]})
        return message

    def repair(self):
        events = self.store.events()
        answered = set()
        for event in events:
            if event["type"] == "tool_result":
                answered.add(event["tool_call_id"])
        for event in events:
            if event["type"] == "llm_call" and event["message"].get("tool_calls"):
                for call in event["message"]["tool_calls"]:
                    if call["id"] not in answered:
                        self.store.add({
                            "type": "tool_result",
                            "tool_call_id": call["id"],
                            "name": call["function"]["name"],
                            "result": "Error: the program stopped before this tool ran.",
                        })

    def turn_cost(self):
        cost = 0
        in_turn = False
        for event in self.store.events():
            if event["type"] == "user_message":
                in_turn = True
                cost = 0
            if in_turn and event["type"] == "llm_call":
                cost = cost + event["usage"].get("cost", 0)
        return cost

    def stop(self, reason, note):
        self.store.add({"type": "stopped", "reason": reason, "note": note})
        message = self.call_model(use_tools=False)
        if message is None:
            return "The agent stopped (" + reason + ").", reason
        return message["content"], reason

    def run_turn(self, text):
        self.repair()
        self.store.add({"type": "user_message", "text": text})
        calls = 0
        seen = []
        while True:
            message = self.call_model()
            calls = calls + 1
            if message is None:
                return "The request to the model failed.", "error"

            if not message.get("tool_calls"):
                return message["content"], "done"

            for call in message["tool_calls"]:
                result = self.run_tool(call)
                self.store.add({"type": "tool_result", "tool_call_id": call["id"], "name": call["function"]["name"], "result": result})
                seen.append((call["function"]["name"], json.dumps(json.loads(call["function"]["arguments"]), sort_keys=True)))

            if seen.count(seen[-1]) >= self.max_repeats:
                return self.stop("repeated call", "[harness] You have made the same tool call " + str(self.max_repeats) + " times. Stop and tell the user what you tried and why it did not work.")
            if self.turn_cost() > self.max_cost:
                return self.stop("cost limit", "[harness] This turn has reached its cost limit. Stop and tell the user what you have done and what is left.")
            if calls >= self.max_calls:
                return self.stop("call limit", "[harness] This turn has used its " + str(self.max_calls) + " LLM calls. Stop and tell the user what you have done and what is left.")
```

Go through it by method:

- `__init__` takes what the harness needs: the session store, the tools and the function that runs them, the system message, and the three limits. The defaults are 10 LLM calls, 5 cents and 3 repeats per turn.
- `messages` is the projection from Lesson 19: it builds the list for the model from the events. A `stopped` event becomes a message from the harness to the model.
- `call_model` makes one LLM call and saves it as an event. If the API returns an error, it saves an `error` event and returns `None`. With `use_tools=False` it sends `tool_choice: "none"`, which tells the model not to call a tool.
- `repair` fixes a session that was cut off. If the program stopped between the model asking for a tool and the tool's result being saved, the log ends with a request that has no answer, and the model's API refuses that (Lesson 19). `repair` adds an error result for each such request.
- `turn_cost` adds up the cost of the LLM calls since the last user message.
- `stop` records why the turn is ending, makes the last LLM call and returns its answer along with the reason.
- `run_turn` is the loop from Lesson 18, with the limits checked after each round of tool calls. It returns two things: the answer and why the turn ended, which is one of `done`, `call limit`, `cost limit`, `repeated call` or `error`.

The limits are checked after the tool results have been saved, never between a tool request and its result, so a session never ends half-finished by a limit.

### Using it

In the `src` folder, start a notebook called `20_agent_harness`. In the first cell:

```python
import json
import os

from file_tools import run_tool, tools
from harness import Harness
from session_store import SessionStore

system = "You are a helpful assistant. You work in a workspace folder."

files = {
    "meeting.txt": ["Shop meeting, Friday", "We agreed to open on Sundays.", "Ravi will order the new signboard by Friday.", "Rent goes up next month."],
    "plan.txt": ["Plan", "Paint the shop in March.", "Hire one more helper in April."],
    "ideas.txt": ["Ideas", "Sell tea in paper cups.", "Start a loyalty card for regular customers."],
}
for name in files:
    with open("workspace/" + name, "w") as file:
        file.write("\n".join(files[name]) + "\n")


def make_harness(session_id, tool_runner=run_tool, **limits):
    path = os.path.join("sessions", session_id + ".jsonl")
    if os.path.exists(path):
        os.remove(path)
    return Harness(SessionStore(session_id), tools, tool_runner, system, **limits)
```

`make_harness` starts every example from a clean session. `**limits` passes on any limits you give it, such as `max_calls=2`.

A normal turn first:

```python
harness = make_harness("h1")
answer, reason = harness.run_turn("Read meeting.txt and write a one-line summary of it to summary.txt.")
print(reason)
print(answer)
```

You see something like:

```
done
Done. Here's what I found and wrote:

**meeting.txt** contents:
- Shop meeting, Friday
- Agreed to open on Sundays
- Ravi will order the new signboard by Friday
- Rent goes up next month

**summary.txt** (one line):
> The shop will open on Sundays, Ravi will order the new signboard by Friday, and rent is increasing next month.
```

The turn ended with `done`: the model answered on its own, inside every limit.

### The call limit

Give the harness a task that needs more LLM calls than it is allowed:

```python
harness = make_harness("h2", max_calls=2)
answer, reason = harness.run_turn("Write index.txt with one line for each .txt file in the workspace: the name, a dash, and a one-line summary.")
print(reason)
print(answer)

for event in harness.store.events():
    print(event["type"], event.get("reason", ""))
```

You see something like:

```
call limit
I've read all four files in the workspace, but I ran out of my allotted model calls before writing `index.txt`, so **that file has not been created yet**.

**Done:**
- Listed the workspace: `ideas.txt`, `meeting.txt`, `plan.txt`, `summary.txt`
- Read all four files

**Left to do:**
- Write `index.txt` with one line per file

Here is the content I had drafted, ready to write once I'm able to proceed:
...
user_message 
llm_call 
tool_result 
llm_call 
tool_result 
tool_result 
tool_result 
tool_result 
stopped call limit
llm_call
```

The agent listed the files and read them in two LLM calls, and then the limit stopped it before it could write the index. The `stopped` event is in the session, followed by the model's last LLM call, in which it reported what it had done and what was missing.

### The cost limit

A limit in dollars. Set one so small that a single LLM call crosses it:

```python
harness = make_harness("h3", max_cost=0.00005)
answer, reason = harness.run_turn("Write index.txt with one line for each .txt file in the workspace: the name, a dash, and a one-line summary.")
print(reason)
print(round(harness.turn_cost(), 6), "dollars")
```

You see something like:

```
cost limit
0.000465 dollars
```

Real limits are bigger. The default, 5 cents, is far more than a turn like this one needs: its cost is a few hundredths of a cent. It is there for the day something goes wrong.

### The repeat limit

To see the repeat guard, you need an agent that is stuck. Make a tool runner that always fails, and give it to the harness:

```python
def broken_tool(call):
    return "Error: the file service is temporarily unavailable, please try again."


harness = make_harness("h4", tool_runner=broken_tool, max_repeats=2)
answer, reason = harness.run_turn("Read meeting.txt and tell me what it says.")
print(reason)
print(answer)
```

You see something like:

```
repeated call
I wasn't able to read `meeting.txt`, so I can't tell you what it says yet.

What I tried:
1. **`read_file("meeting.txt")`** — returned `Error: the file service is temporarily unavailable, please try again.`
2. **A second attempt**, this time calling `list_files` and `read_file` together — both returned the same error.

Why it didn't work: the failure is on the file service side, not with the file itself. ...
```

The model asked for the same tool with the same arguments twice, got the same error, and the harness stopped it. This model is sensible, and left alone it usually gives up after two or three tries. A weaker model, or a harder task, can retry for much longer, and the guard costs six lines.

### Repairing a session

Simulate a crash. Write a session that ends with a tool request that was never answered, then run a turn on it:

```python
store = SessionStore("h5")
if os.path.exists(store.path):
    os.remove(store.path)
store.add({"type": "user_message", "text": "Read meeting.txt"})
store.add({"type": "llm_call", "model": "none", "usage": {"cost": 0}, "message": {
    "role": "assistant",
    "content": None,
    "tool_calls": [{"id": "call_1", "type": "function", "function": {"name": "read_file", "arguments": json.dumps({"path": "meeting.txt"})}}],
}})

harness = Harness(store, tools, run_tool, system)
answer, reason = harness.run_turn("Please try again.")
print(reason)
for event in store.events():
    print(event["type"], event.get("name", ""), event.get("result", "")[:50].replace("\n", " "))
```

You see something like:

```
done
user_message  
llm_call  
tool_result read_file Error: the program stopped before this tool ran.
user_message  
llm_call  
tool_result read_file Shop meeting, Friday We agreed to open on Sundays.
llm_call  
```

Without `repair`, this would be a `400` error (Lesson 19). With it, the unanswered request gets an error result, the model sees that and tries again, and the session carries on.

## Build it

The chat program from Lesson 19, with the harness in place of the loop. In the `src` folder, create `20_agent.py`:

```python
import sys

from file_tools import run_tool, tools
from harness import Harness
from session_store import SessionStore

if len(sys.argv) < 2:
    print("Usage: uv run 20_agent.py <session name>")
    sys.exit()

session_id = sys.argv[1]
store = SessionStore(session_id)
count = len(store.events())
if count == 0:
    print("Starting session", session_id)
else:
    print("Resuming session", session_id, "with", count, "events")

system = "You are a helpful assistant. You work in a workspace folder. Keep your final answers short."
harness = Harness(store, tools, run_tool, system, max_calls=8, max_cost=0.02)

while True:
    text = input("you: ")
    if text == "quit":
        break
    answer, reason = harness.run_turn(text)
    print("model:", answer)
    if reason != "done":
        print("  [ turn ended:", reason, "]")
```

The program is short, and that is the point. It holds a prompt, a session id and a place to print. The loop, the tools, the session and the limits are all in the harness, which another program can reuse.

Run it from the `src` folder:

```bash
uv run 20_agent.py shop3
```

Ask it for something that needs many LLM calls, such as `Read every file in the workspace and write all.txt with their contents joined together.` With a limit of 8 calls it should finish. Then change `max_calls=8` to `max_calls=2` in the file, start a new session name, and run the same request again. The two runs look something like this:

```
Starting session shop3
you: Read every file in the workspace and write all.txt with their contents joined together.
model: Wrote **all.txt** (370 characters) containing the combined contents of all four files: ideas.txt, meeting.txt, plan.txt, and summary.txt, separated by blank lines.
you: quit

Starting session shop4
you: Read every file in the workspace and write all.txt with their contents joined together.
model: I'm out of turns for this step, so here's the status:

**Done:**
- Listed the workspace: `all.txt`, `ideas.txt`, `meeting.txt`, `plan.txt`, `summary.txt`
- Read the contents of `ideas.txt`, `meeting.txt`, `plan.txt`, and `summary.txt`

**Not done:**
- Writing `all.txt` with the joined contents of the other files — this is still outstanding.
  [ turn ended: call limit ]
you: quit
```

When the limit hits, the program shows the reason after the model's report, and the session stays in a state you can resume.

Set limits as a safety net, well above what a normal turn needs, as you did with `max_tokens` in Lesson 8. A limit that is too tight cuts off good work, and a limit that is too loose protects nothing. Keep the three limits separate, because they catch different failures: the call limit catches endless loops, the cost limit catches calls that are individually expensive, and the repeat limit catches an agent that is stuck sooner than either.

The harness is where an agent gets its character. When something about an agent frustrates you, such as what it forgets, what it is allowed to touch, or how it fails, look first at the harness before blaming the model.

## Exercise

1. Run `20_agent.py` with a request that needs several LLM calls, and look at the session file. Find the `stopped` event if there is one, and count the `llm_call` events.
2. Change `max_repeats` to 1 and ask for something that needs two reads of the same file. What happens, and is that a good setting?
3. Add a fourth limit to the harness: a time limit, `max_seconds`, checked at the same place as the others. What does the agent do when it is reached?
4. In `call_model`, when the API returns an error, retry up to three times before giving up, as in Lesson 11.
5. Ask the agent to write a file, and stop the program with Ctrl + C in the middle of a turn. Start the same session again and send a message. What did `repair` do?

## Left out on purpose

We didn't cover asking the user before the agent does something it cannot undo, running the tools in a safe place, or keeping a session within the context window. Those come next, in Parts 4 and 5.

## Stuck?

**`ModuleNotFoundError: No module named 'harness'`.**
Run the program from the `src` folder, where `harness.py`, `session_store.py` and `file_tools.py` are, and check the file names.

**`KeyError: 'OPENROUTER_API_KEY'`.**
The harness reads your `.env` file when it loads. Check that the file is in the `agents-101` folder, not in `src`.

**Every turn ends with `error`.**
The model's API returned an error, such as a wrong model name or no credit. Open the session file and read the `error` event: it holds the start of the response (Lesson 11).

**The turn ends at `call limit` on every request.**
The limit is lower than the task needs. Raise `max_calls`, or look at the `llm_call` events to see whether the agent is wandering.

---

Next: Part 4 starts with a bash tool.
