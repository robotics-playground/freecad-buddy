import asyncio,json,sys
from pc import P
async def main():
    async with P() as p:
        print(json.dumps(await p.call(sys.argv[1],json.loads(sys.argv[2])))[:600])
asyncio.run(main())
