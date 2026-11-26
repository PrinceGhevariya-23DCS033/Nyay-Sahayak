"""Find remaining act IDs."""
import asyncio
import httpx

BASE = "https://indiacode.ecourtsindia.com/api/v1"

SEARCH_TERMS = [
    "Real Estate",
    "Payment of Wages",
    "Minimum Wages",
    "Payment of Gratuity",
    "Industrial Disputes",
    "Indian Penal Code",
    "Contract Labour",
    "Special Marriage",
    "Hindu Minority",
    "Guardians and Wards",
    "Central Goods",
    "Environment Protection",
    "Water Prevention",
    "Criminal Procedure",
    "Bharatiya Nyaya",
    "Bharatiya Nagarik",
]


async def discover():
    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        for term in SEARCH_TERMS:
            # try all jurisdictions
            r = await client.get(
                f"{BASE}/acts",
                params={"q": term, "limit": 3},
            )
            if r.status_code == 200:
                acts = r.json().get("acts", [])
                if acts:
                    for a in acts[:2]:
                        print(f"{a.get('short_title','')[:60]:62s} -> id={a.get('id','')}")
                else:
                    print(f"No result for: {term}")
            else:
                print(f"HTTP {r.status_code} for: {term}")

asyncio.run(discover())
