import asyncio
from h1lib import *
async def main():
    async with h1(env_with(set={"FREECAD_BUDDY_WORKDIR":EV+"tc-11-19-workdir"}),EV+"tc-11-19-h1.stderr.log") as s:
        await tools(s)
asyncio.run(main())
