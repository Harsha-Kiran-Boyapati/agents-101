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
