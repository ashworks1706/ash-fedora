"""`box mcp`: the sandbox tools for agents, as an MCP server on stdin/stdout.

An agent (Claude Code, Hermes, ...) starts `box mcp` and sends JSON-RPC messages, one per
line. Only sandboxes are offered, never `box run` apps or anything else on the laptop.
Each tool call is logged with who=mcp in ~/.local/state/box/box.log.

Add to Claude Code:  claude mcp add --scope user box -- box mcp
"""
import json
import sys

import sandbox

PROTOCOL = "2025-06-18"

TOOLS = [
    {"name": "sandbox_create",
     "description": "Make a throwaway Linux sandbox (a small virtual machine when available). "
                    "No network unless internet=true, and then only public websites (pip, apt, git over https). "
                    "It is deleted automatically after `hours` (default 2). Returns its name.",
     "inputSchema": {"type": "object", "properties": {
         "name": {"type": "string", "description": "a-z, 0-9 and -; made up if left out"},
         "image": {"type": "string", "description": f"container image, default {sandbox.IMAGE}"},
         "internet": {"type": "boolean", "description": "allow public websites through a filtering proxy"},
         "hours": {"type": "number", "description": f"lifetime, at most {sandbox.MAX_HOURS}"}}}},
    {"name": "sandbox_exec",
     "description": "Run a shell command (sh) in the sandbox, in /work. Returns the exit code and the output. "
                    "Files and installed packages stay for the next command; background programs do not.",
     "inputSchema": {"type": "object", "required": ["name", "command"], "properties": {
         "name": {"type": "string"},
         "command": {"type": "string"},
         "timeout_seconds": {"type": "integer", "description": f"default {sandbox.DEFAULT_TIMEOUT}, "
                                                               f"at most {sandbox.MAX_TIMEOUT}"}}}},
    {"name": "sandbox_write_file",
     "description": "Write a text file in the sandbox. Relative paths are under /work.",
     "inputSchema": {"type": "object", "required": ["name", "path", "content"], "properties": {
         "name": {"type": "string"}, "path": {"type": "string"}, "content": {"type": "string"}}}},
    {"name": "sandbox_read_file",
     "description": "Read a text file from the sandbox. Relative paths are under /work.",
     "inputSchema": {"type": "object", "required": ["name", "path"], "properties": {
         "name": {"type": "string"}, "path": {"type": "string"}}}},
    {"name": "sandbox_list",
     "description": "List the sandboxes with their image, network and expiry time.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "sandbox_destroy",
     "description": "Delete a sandbox and everything in it.",
     "inputSchema": {"type": "object", "required": ["name"], "properties": {"name": {"type": "string"}}}},
]


def call(tool, args):
    """Run one tool; return the text for the agent."""
    if tool == "sandbox_create":
        made = sandbox.create(args.get("name"), args.get("image") or sandbox.IMAGE,
                              bool(args.get("internet")), args.get("hours", sandbox.DEFAULT_HOURS), who="mcp")
        return json.dumps(made)
    if tool == "sandbox_exec":
        done = sandbox.run_command(args["name"], args["command"],
                                   args.get("timeout_seconds", sandbox.DEFAULT_TIMEOUT), who="mcp")
        return f"exit code {done['exit_code']} ({done['seconds']} s)\n{done['output']}"
    if tool == "sandbox_write_file":
        return "wrote " + sandbox.write_file(args["name"], args["path"], args["content"], who="mcp")
    if tool == "sandbox_read_file":
        return sandbox.read_file(args["name"], args["path"], who="mcp")
    if tool == "sandbox_list":
        return json.dumps(sandbox.list_all())
    if tool == "sandbox_destroy":
        sandbox.remove(args["name"], who="mcp")
        return f"deleted {args['name']}"
    raise sandbox.SandboxError(f"unknown tool {tool}")


def answer(msg):
    """The JSON-RPC result for one request, or None for a notification."""
    method, params = msg.get("method"), msg.get("params") or {}
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", PROTOCOL),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "box", "version": "1.0"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        try:
            text, failed = call(params.get("name"), params.get("arguments") or {}), False
        except (sandbox.SandboxError, KeyError, ValueError, TypeError) as e:
            text, failed = f"error: {e}", True
        return {"content": [{"type": "text", "text": text}], "isError": failed}
    raise LookupError(method)


def serve():
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if "id" not in msg:          # a notification, such as notifications/initialized
            continue
        try:
            reply = {"jsonrpc": "2.0", "id": msg["id"], "result": answer(msg)}
        except LookupError as e:
            reply = {"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32601, "message": f"unknown method {e}"}}
        sys.stdout.write(json.dumps(reply) + "\n")
        sys.stdout.flush()
