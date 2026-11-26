import asyncio, httpx

async def f():
    base = "https://indiacode.ecourtsindia.com/api/v1"
    checks = [
        ("specific-relief-act", "10"), ("specific-relief-act", "21"),
        ("specific-relief-act", "38"), ("specific-relief-act", "14"),
        ("tp-act", "54"), ("tp-act", "55"),
        ("registration-act", "17"),
        ("contract-act", "37"), ("contract-act", "55"), ("contract-act", "73"), ("contract-act", "74"),
        ("limitation-act", "3"),
        ("code-on-wages-2019", "3"), ("code-on-wages-2019", "13"),
        ("payment-gratuity-act-1972", "4"),
        ("industrial-relations-code-2020", "2"),
        ("real-estate-regulation-development-act-2016", "18"),
        ("bns", "85"), ("bns", "356"),
        ("ipc", "498A"), ("ipc", "499"), ("ipc", "500"),
        ("ipc", "319"), ("bns", "115"), ("bns", "116"),
        ("dv-act", "3"), ("dv-act", "12"),
        ("hindu-marriage-act", "13"), ("hindu-marriage-act", "24"), ("hindu-marriage-act", "25"),
        ("special-marriage-act-1954", "27"),
        ("bnss", "144"), ("crpc", "125"),
        ("hindu-minority-guardianship-act-1956", "6"),
        ("guardians-wards-act-1890", "7"),
        ("mv-act", "165"),
        ("it-act", "43A"), ("it-act", "72A"), ("it-act", "66D"),
        ("income-tax-act", "147"), ("income-tax-act", "139"),
        ("cgst-act", "73"), ("cgst-act", "74"),
        ("environment-act", "3"),
        ("water-prevention-control-pollution-act-1974", "24"),
    ]
    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as c:
        results = await asyncio.gather(*[c.get(f"{base}/{a}/section/{s}") for a, s in checks], return_exceptions=True)
        ok, fail = [], []
        for (a, s), r in zip(checks, results):
            if isinstance(r, Exception):
                fail.append(f"ERR {a}/{s}: {type(r).__name__}")
            elif r.status_code == 200:
                h = r.json().get("section", {}).get("heading", "")
                ok.append(f"OK  {a}/{s}: {h[:55]}")
            else:
                fail.append(f"{r.status_code} {a}/{s}")
    for line in ok:
        print(line)
    print(f"\n--- FAIL ({len(fail)}) ---")
    for line in fail:
        print(line)

asyncio.run(f())
