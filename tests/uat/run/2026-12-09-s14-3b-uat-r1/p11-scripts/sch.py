import asyncio,json,sys
from h1lib import *
async def main():
    async with h1(env_with(),"/tmp/sch.err") as s:
        for t in await tools(s):
            if t.name in sys.argv[1:]: print(t.name,json.dumps(t.inputSchema)[:1500])
asyncio.run(main())
