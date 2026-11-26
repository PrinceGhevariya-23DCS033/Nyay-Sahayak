"""Discover correct IndiaCode act IDs for common Indian Acts."""
import asyncio
import httpx

BASE = "https://indiacode.ecourtsindia.com/api/v1"

SEARCH_TERMS = [
    "Consumer Protection",
    "Negotiable Instruments",
    "Indian Contract",
    "Transfer of Property",
    "Real Estate Regulation",
    "Protection of Women",
    "Domestic Violence",
    "Payment of Wages",
    "Industrial Disputes",
    "Minimum Wages",
    "Hindu Marriage",
    "Motor Vehicles",
    "Information Technology",
    "Sale of Goods",
    "Specific Relief",
    "Limitation",
    "Registration",
    "Payment of Gratuity",
    "Income-tax",
    "Code of Civil Procedure",
]


async def discover():
    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        for term in SEARCH_TERMS:
            r = await client.get(
                f"{BASE}/acts",
                params={"q": term, "jurisdiction": "central", "limit": 3},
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
