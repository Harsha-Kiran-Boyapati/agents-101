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
