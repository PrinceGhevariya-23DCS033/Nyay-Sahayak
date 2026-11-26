"""Quick live test of the IndiaCode eCourtsIndia API endpoints used by FastLegalRetriever."""
import asyncio
import httpx

BASE = "https://indiacode.ecourtsindia.com/api/v1"


async def test():
    async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:

        # Test 1: Consumer Protection Act section 35
        print("1. Consumer Protection Act 2019 section 35...")
        r = await client.get(f"{BASE}/consumer-protection-act-2019/section/35")
        print(f"   Status: {r.status_code}")
        if r.status_code == 200:
            d = r.json()
            sec = d.get("section", {})
            print(f"   Heading: {sec.get('heading', '')}")
            txt = sec.get("text", "")
            print(f"   Text (first 120): {txt[:120]}")
            print(f"   Inline judgments: {len(d.get('judgments', []))}")

        # Test 2: Negotiable Instruments Act section 138
        print("\n2. Negotiable Instruments Act section 138...")
        r2 = await client.get(f"{BASE}/negotiable-instruments-act/section/138")
        print(f"   Status: {r2.status_code}")
        if r2.status_code == 200:
            d2 = r2.json()
            sec2 = d2.get("section", {})
            print(f"   Heading: {sec2.get('heading', '')}")
            print(f"   Inline judgments: {len(d2.get('judgments', []))}")

        # Test 3: Judgments for consumer-protection-act-2019 section 35
        print("\n3. Judgments for consumer-protection-act-2019 section 35...")
        r3 = await client.get(
            f"{BASE}/judgments",
            params={"act": "consumer-protection-act-2019", "section": "35", "limit": 3},
        )
        print(f"   Status: {r3.status_code}")
        if r3.status_code == 200:
            d3 = r3.json()
            jj = d3.get("judgments", [])
            print(f"   Judgments found: {len(jj)}")
            if jj:
                print(f"   First case: {jj[0].get('title', '')[:80]}")
                print(f"   Court: {jj[0].get('court_name', '')}")

        # Test 4: Indian Contract Act 1872 section 73
        print("\n4. Indian Contract Act 1872 section 73...")
        r4 = await client.get(f"{BASE}/indian-contract-act-1872/section/73")
        print(f"   Status: {r4.status_code}")
        if r4.status_code == 200:
            d4 = r4.json()
            sec4 = d4.get("section", {})
            print(f"   Heading: {sec4.get('heading', '')}")
            print(f"   Text (first 120): {sec4.get('text', '')[:120]}")

        # Test 5: Transfer of Property Act section 105
        print("\n5. Transfer of Property Act section 105...")
        r5 = await client.get(f"{BASE}/transfer-of-property-act/section/105")
        print(f"   Status: {r5.status_code}")
        if r5.status_code == 200:
            d5 = r5.json()
            sec5 = d5.get("section", {})
            print(f"   Heading: {sec5.get('heading', '')}")

        # Test 6: BNS section 316 (cheating / fraud)
        print("\n6. BNS section 316 (cheating)...")
        r6 = await client.get(f"{BASE}/bns/section/316")
        print(f"   Status: {r6.status_code}")
        if r6.status_code == 200:
            d6 = r6.json()
            sec6 = d6.get("section", {})
            print(f"   Heading: {sec6.get('heading', '')}")

        # Test 7: RERA section 18
        print("\n7. RERA section 18...")
        r7 = await client.get(f"{BASE}/real-estate-regulation-and-development-act-2016/section/18")
        print(f"   Status: {r7.status_code}")

        print("\nDone.")


asyncio.run(test())
