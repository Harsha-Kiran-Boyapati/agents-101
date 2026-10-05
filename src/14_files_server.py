import os

from mcp.server.mcpserver import MCPServer

server = MCPServer("files")

WORKSPACE = os.path.abspath("workspace")
os.makedirs(WORKSPACE, exist_ok=True)


def safe_path(name):
    path = os.path.abspath(os.path.join(WORKSPACE, name))
    if path != WORKSPACE and not path.startswith(WORKSPACE + os.sep):
        raise ValueError("that path is outside the workspace")
    return path


@server.tool()
def list_files() -> str:
    """List the files in the workspace folder."""
    names = sorted(os.listdir(WORKSPACE))
    if not names:
        return "The workspace is empty."
    return "\n".join(names)


@server.tool()
def read_file(path: str) -> str:
    """Read a text file from the workspace folder and return its contents. Use this whenever the user asks about a file. The path is the file's name, such as notes.txt."""
    with open(safe_path(path)) as file:
        return file.read()


@server.tool()
def write_file(path: str, content: str) -> str:
    """Write text to a file in the workspace folder. If the file already exists, it is replaced. The path is the file's name, such as notes.txt."""
    with open(safe_path(path), "w") as file:
        file.write(content)
    return "Wrote " + str(len(content)) + " characters to " + path


server.run()
