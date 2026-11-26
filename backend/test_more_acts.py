import asyncio, httpx

async def find():
    base = "https://indiacode.ecourtsindia.com/api/v1"
    # Try without jurisdiction filter
    terms = ["environment", "water", "industrial disputes", "wages", "industrial"]
    async with httpx.AsyncClient(timeout=15) as c:
        for q in terms:
            r = await c.get(f"{base}/acts", params={"q": q, "limit": 5})
            if r.status_code == 200:
                acts = r.json().get("acts", [])
                print(f"--- {q} ---")
                for a in acts[:4]:
                    print(f"  {a['short_title'][:65]:67s}  id={a['id']}")
            print()

asyncio.run(find())
