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
