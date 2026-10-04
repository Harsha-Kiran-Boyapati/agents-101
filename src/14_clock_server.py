from datetime import date, datetime
from zoneinfo import ZoneInfo

from mcp.server.mcpserver import MCPServer

server = MCPServer("clock")


@server.tool()
def get_current_time(timezone: str) -> str:
    """Get the current date and time in a time zone, given as an IANA name such as Asia/Kolkata."""
    return datetime.now(ZoneInfo(timezone)).strftime("%A %d %B %Y, %H:%M")


@server.tool()
def days_between(start: str, end: str) -> str:
    """Count the days from one date to another. Dates are written as YYYY-MM-DD."""
    return str((date.fromisoformat(end) - date.fromisoformat(start)).days)


server.run()
