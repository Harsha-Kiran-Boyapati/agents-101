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
