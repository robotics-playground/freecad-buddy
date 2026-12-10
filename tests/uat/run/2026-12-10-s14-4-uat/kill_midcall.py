"""TC-10-12: kill FreeCAD while a long script_exec runs; the call returns WORKER_CRASHED."""
import asyncio, json, subprocess, time, urllib.request
from _mcp import session, timed, new_doc

PID = json.load(urllib.request.urlopen("http://127.0.0.1:18765/healthz"))["freecad_pid"]

async def main():
    async with session() as s:
        doc = await new_doc(s, "kill")
        call = asyncio.create_task(timed(s, "script_exec", {"doc": doc, "code": "import time\ntime.sleep(150)", "timeout_s": 200}, "in flight"))
        await asyncio.sleep(6)
        subprocess.run(["docker", "exec", "-u", "cua", "fcb-desktop", "kill", "-KILL", str(PID)], check=True)
        print("killed", PID, flush=True)
        env, took = await call
        assert env["status"] == "WORKER_CRASHED", env
    print("KILL PASS")
asyncio.run(main())
