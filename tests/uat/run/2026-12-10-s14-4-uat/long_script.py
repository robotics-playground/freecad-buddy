"""A 45 s script_exec with timeout_s 120 completes; 601 and 0 are INVALID_INPUT."""
import asyncio
from _mcp import session, timed, new_doc

async def main():
    async with session() as s:
        doc = await new_doc(s, "long")
        env, took = await timed(s, "script_exec", {"doc": doc, "code": "import time\ntime.sleep(45)\nresult='done'", "timeout_s": 120}, "45s")
        assert env["status"] == "OK" and took > 44, (env["status"], took)
        for bad in (601, 0):
            env, took = await timed(s, "script_exec", {"doc": doc, "code": "result=1", "timeout_s": bad}, f"timeout_s={bad}")
            assert env["status"] == "INVALID_INPUT" and took < 5, env
        await timed(s, "document_close", {"doc": doc}, "close")
    print("LONG PASS")
asyncio.run(main())
