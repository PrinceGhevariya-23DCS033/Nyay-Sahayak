"""
End-to-end test of the Module 2 legal guidance pipeline.
Tests:
1. Domain classifier
2. Fast legal retriever (live IndiaCode API)
3. Model router (LLM call — checks timeout and model selection)
"""
import sys, os, time
sys.path.insert(0, ".")

print("=" * 60)
print("MODULE 2 END-TO-END VALIDATION")
print("=" * 60)

# ── Test 1: Domain Classifier ──────────────────────────────────
print("\n[1] Domain Classifier")
from app.ai.fast_legal_retriever import classify_domains, domains_to_targets

cases = [
    ("I ordered a phone online from Flipkart and it was never delivered. I want my money back.", ["online_purchase"]),
    ("My landlord is not returning my security deposit of Rs 50000 after I vacated the flat.", ["security_deposit"]),
    ("My employer has not paid my salary for 3 months.", ["unpaid_wages"]),
    ("My husband is physically beating me and threatening to throw me out of the house.", ["domestic_violence"]),
    ("The builder has not given me possession of my flat for 3 years despite full payment.", ["builder_flat"]),
    ("Someone issued me a cheque of Rs 1 lakh which bounced.", ["cheque_bounce"]),
    ("My account was hacked and Rs 20000 was transferred out via UPI fraud.", ["cyber_crime"]),
]

all_passed = True
for situation, expected_domains in cases:
    domains = classify_domains(situation)
    hit = any(d in domains for d in expected_domains)
    status = "PASS" if hit else "FAIL"
    if not hit:
        all_passed = False
    print(f"  [{status}] {situation[:55]:<57} -> {domains}")

# ── Test 2: Fast Legal Retriever ───────────────────────────────
print("\n[2] Fast Legal Retriever (live API)")
from app.ai.fast_legal_retriever import fast_legal_retriever

test_situations = [
    "I ordered a phone online and it was never delivered. I want refund.",
    "My landlord is withholding my security deposit without reason.",
    "My employer has not paid salary for 2 months.",
]

for situation in test_situations:
    t0 = time.time()
    result = fast_legal_retriever.retrieve_sync(situation)
    elapsed = time.time() - t0
    acts = result.get("acts", [])
    judgments = result.get("judgments", [])
    domains = result.get("domains", [])
    print(f"\n  Situation: {situation[:60]}")
    print(f"  Domains:   {domains}")
    print(f"  Acts:      {len(acts)}  |  Judgments: {len(judgments)}  |  Time: {elapsed:.1f}s")
    for a in acts[:3]:
        print(f"    - {a.get('act_name','?')[:45]} S.{a.get('section','?')} ({a.get('heading','')[:40]})")
    for j in judgments[:2]:
        print(f"    ~ {j.get('case_name','?')[:50]} [{j.get('court','?')}]")
    status = "PASS" if acts else "FAIL (no acts retrieved)"
    print(f"  Status: {status}")
    if not acts:
        all_passed = False

# ── Test 3: Model Router timeout and candidates ────────────────
print("\n[3] Model Router Configuration")
from app.ai.models.provider_registry import provider_registry
from app.ai.models.model_router import model_router

primary = provider_registry.get_primary_llm_provider()
fallback = provider_registry.get_fallback_llm_provider()

print(f"  Primary provider:  {primary.name if primary else 'NONE'}")
print(f"  Primary enabled:   {primary.enabled if primary else 'N/A'}")
print(f"  Primary timeout:   {primary.timeout_seconds if primary else 'N/A'}s")
print(f"  Fallback provider: {fallback.name if fallback else 'NONE'}")
print(f"  Fallback timeout:  {fallback.timeout_seconds if fallback else 'N/A'}s")

assert primary.timeout_seconds >= 60, f"FAIL: Primary timeout too low: {primary.timeout_seconds}s"
assert fallback.timeout_seconds >= 60, f"FAIL: Fallback timeout too low: {fallback.timeout_seconds}s"
print("  Timeouts: PASS (>= 60s)")

# ── Summary ────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("SUMMARY:", "ALL PASS" if all_passed else "SOME FAILURES — check output above")
print("=" * 60)
