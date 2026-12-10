"""D-3: a dialog opened from Python holds the GIL; reads return TIMEOUT at budget + 5 s.
Run with `open` to open the dialog and read, with `after` once the dialog is closed."""
import asyncio, sys
from _mcp import session, timed, new_doc

CODE = ("from PySide import QtCore\nimport FreeCADGui\n"
        "QtCore.QTimer.singleShot(0, lambda: FreeCADGui.runCommand('Std_DlgPreferences'))\nresult='scheduled'")

async def main(step):
    async with session() as s:
        if step == "open":
            doc = await new_doc(s, "modal")
            await timed(s, "script_exec", {"doc": doc, "code": CODE}, "schedule dialog")
            await asyncio.sleep(3)
            env, took = await timed(s, "document_list", {}, "read 1 during dialog")
            assert env["status"] == "TIMEOUT" and 30 <= took < 40, (env["status"], took)
            print("doc", doc)
            env, took = await timed(s, "document_list", {}, "read 2 during dialog")
            assert env["status"] == "TIMEOUT" and env["detail"]["code"] == "bridge.busy", env
            assert env["detail"]["data"]["started"] is False, env
        else:
            env, took = await timed(s, "document_list", {}, "read after dialog closed")
            assert env["status"] == "OK", env
            for d in env["structured_content"]["documents"]:
                await timed(s, "document_close", {"doc": d["doc"]}, "close")
    print("MODAL", step, "DONE")
asyncio.run(main(sys.argv[1]))
