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
