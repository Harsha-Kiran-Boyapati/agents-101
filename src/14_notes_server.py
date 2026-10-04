import json
import os

from mcp.server.mcpserver import MCPServer

server = MCPServer("notes")


def load_notes():
    if not os.path.exists("notes.json"):
        return []
    with open("notes.json") as file:
        return json.load(file)


@server.tool()
def add_note(text: str) -> str:
    """Save a short note to read later."""
    notes = load_notes()
    notes.append(text)
    with open("notes.json", "w") as file:
        json.dump(notes, file, indent=2)
    return "Saved. There are now " + str(len(notes)) + " notes."


@server.tool()
def list_notes() -> str:
    """List every saved note."""
    notes = load_notes()
    if not notes:
        return "There are no notes."
    return "\n".join(notes)


server.run()
