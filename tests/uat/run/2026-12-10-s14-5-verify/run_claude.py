"""Run one real Claude Code `claude -p` CAP-2 trial and print a timestamped tool trace.

Usage: run_claude.py <mcp-config.json> <server-name> <idle-timeout-ms or ''>
"""

import datetime
import json
import os
import subprocess
import sys

config, server, idle = sys.argv[1], sys.argv[2], sys.argv[3]
prompt = (
    f"Use only the {server} MCP tools. Do these steps in order and do not retry a failed call. "
    "1) document_create with label CapTwoVerify. "
    "2) script_exec on that document with code exactly `import time\ntime.sleep(40)` and timeout_s 120. "
    "3) document_close that document. "
    "Then reply with the script_exec status, or its error text verbatim if it failed."
)
env = dict(os.environ)
env.pop("CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT", None)
if idle:
    env["CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"] = idle
command = [
    "claude", "-p", prompt,
    "--mcp-config", config, "--strict-mcp-config",
    "--allowedTools", f"mcp__{server}",
    "--output-format", "stream-json", "--verbose",
    "--model", "sonnet",
]
print("CMD", f"CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT={idle or '(unset)'}", " ".join(
    part if " " not in part and "\n" not in part else "'<prompt>'" for part in command), flush=True)


def now() -> str:
    return datetime.datetime.now(datetime.UTC).isoformat(timespec="milliseconds")


process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
for line in process.stdout:
    try:
        event = json.loads(line)
    except json.JSONDecodeError:
        continue
    kind = event.get("type")
    if kind == "system" and event.get("subtype") == "init":
        servers = event.get("mcp_servers")
        print("INIT", now(), json.dumps(servers), event.get("claude_code_version"), flush=True)
    message = event.get("message") or {}
    for block in message.get("content") or [] if isinstance(message.get("content"), list) else []:
        if block.get("type") == "tool_use":
            print("USE", now(), block.get("name"), json.dumps(block.get("input"))[:200], flush=True)
        elif block.get("type") == "tool_result":
            content = block.get("content")
            text = content if isinstance(content, str) else json.dumps(content)
            print("RES", now(), text[:400], flush=True)
    if kind == "result":
        print("RESULT", now(), str(event.get("result"))[:600], flush=True)
process.wait()
print("EXIT", process.returncode, process.stderr.read()[-400:], flush=True)
