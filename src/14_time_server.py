from datetime import datetime
from zoneinfo import ZoneInfo

from mcp.server.mcpserver import MCPServer

server = MCPServer("time")


@server.tool()
def get_current_time(timezone: str) -> str:
    """Get the current date and time in a time zone, given as an IANA name such as Asia/Kolkata."""
    try:
        return datetime.now(ZoneInfo(timezone)).strftime("%A %d %B %Y, %H:%M")
    except Exception as error:
        return "Error: " + str(error)


server.run()
