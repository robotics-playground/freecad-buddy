"""Busy refusal: QueueLimit 5 s (env), a 14 s script holds FreeCAD, a second call waits 5 s."""
import asyncio
from _mcp import session, timed, new_doc

async def main():
    async with session() as a, session() as b:
        doc = await new_doc(a, "busy")
        slow = asyncio.create_task(timed(a, "script_exec", {"doc": doc, "code": "import time\ntime.sleep(14)\nresult='slept'", "timeout_s": 60}, "A slow"))
        await asyncio.sleep(1.5)
        refused, took = await timed(b, "document_list", {}, "B queued")
        assert refused["status"] == "TIMEOUT" and refused["detail"]["code"] == "bridge.busy", refused
        assert refused["detail"]["data"]["started"] is False
        assert 4.5 < took < 7, took
        await slow
        again, _ = await timed(b, "document_list", {}, "B resend")
        assert again["status"] == "OK", again
        await timed(a, "document_close", {"doc": doc}, "close")
    print("BUSY PASS")
asyncio.run(main())
