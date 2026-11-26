"""Verify sections exist in the acts with real API IDs."""
import asyncio, httpx

BASE = "https://indiacode.ecourtsindia.com/api/v1"

CHECKS = [
    ("consumer-protection-act", "35"),
    ("consumer-protection-act", "2"),
    ("consumer-protection-act", "47"),
    ("ni-act", "138"),
    ("ni-act", "139"),
    ("contract-act", "73"),
    ("contract-act", "74"),
    ("tp-act", "105"),
    ("tp-act", "106"),
    ("sale-of-goods-act", "12"),
    ("sale-of-goods-act", "55"),
    ("specific-relief-act", "10"),
    ("specific-relief-act", "21"),
    ("ipc", "415"),
    ("ipc", "420"),
    ("bns", "316"),
    ("bns", "318"),
    ("it-act", "66"),
    ("it-act", "66C"),
    ("dv-act", "3"),
    ("dv-act", "12"),
    ("hindu-marriage-act", "13"),
    ("mv-act", "140"),
    ("mv-act", "165"),
    ("real-estate-regulation-development-act-2016", "18"),
    ("code-on-wages-2019", "3"),
    ("code-on-wages-2019", "13"),
    ("industrial-relations-code-2020", "2"),
    ("income-tax-act", "80C"),
    ("cgst-act", "16"),
    ("environment-act", "3"),
    ("crpc", "125"),
    ("bnss", "144"),
    ("limitation-act", "3"),
    ("registration-act", "17"),
    ("hindu-minority-guardianship-act-1956", "6"),
    ("guardians-wards-act-1890", "7"),
    ("special-marriage-act-1954", "27"),
    ("payment-gratuity-act-1972", "4"),
]


async def verify():
    ok = []
    fail = []
    async with httpx.AsyncClient(timeout=8, follow_redirects=True) as c:
        tasks = [c.get(f"{BASE}/{act}/section/{sec}") for act, sec in CHECKS]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for (act, sec), r in zip(CHECKS, results):
            if isinstance(r, Exception):
                fail.append((act, sec, f"ERR:{type(r).__name__}"))
            elif r.status_code == 200:
                heading = r.json().get("section", {}).get("heading", "?")
                ok.append((act, sec, heading))
            else:
                fail.append((act, sec, f"HTTP {r.status_code}"))

    print("=== OK ===")
    for act, sec, h in ok:
        print(f"  {act}/{sec}: {h[:60]}")
    print(f"\n=== FAIL ({len(fail)}) ===")
    for act, sec, err in fail:
        print(f"  {act}/{sec}: {err}")


asyncio.run(verify())
