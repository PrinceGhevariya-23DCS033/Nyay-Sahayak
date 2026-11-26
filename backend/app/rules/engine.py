import re
from typing import List, Dict, Any

RULES = [
    {"id": "R001", "pattern": r'without notice|without prior notice', "category": "Termination", "severity": "HIGH", "message": "Termination without notice"},
    {"id": "R002", "pattern": r'automatic renewal|auto-renew|renewal automatic', "category": "Renewal", "severity": "MEDIUM", "message": "Automatic renewal clause"},
    {"id": "R003", "pattern": r'sole discretion|absolute discretion', "category": "Discretion", "severity": "HIGH", "message": "Sole discretion clause"},
    {"id": "R004", "pattern": r'binding arbitration|arbitration in', "category": "Arbitration", "severity": "MEDIUM", "message": "Binding arbitration clause"},
    {"id": "R005", "pattern": r'non-compete|noncompete|not compete', "category": "Non-Compete", "severity": "HIGH", "message": "Non-compete restriction"},
    {"id": "R006", "pattern": r'waiver|waive', "category": "Waiver", "severity": "LOW", "message": "Waiver clause present"},
    {"id": "R007", "pattern": r'exclusive jurisdiction|courts of .+ shall have jurisdiction', "category": "Jurisdiction", "severity": "MEDIUM", "message": "Exclusive jurisdiction clause"},
    {"id": "R008", "pattern": r'non-refundable|no refund', "category": "Refund", "severity": "HIGH", "message": "Non-refundable payment terms"},
    {"id": "R009", "pattern": r'late fee|penalty|liquidated damages', "category": "Penalty", "severity": "HIGH", "message": "Penalty or late fee clause"},
    {"id": "R010", "pattern": r'indemnif|hold harmless', "category": "Indemnity", "severity": "MEDIUM", "message": "Indemnity obligation"},
    {"id": "R011", "pattern": r'unlimited liability|no limit on liability', "category": "Liability", "severity": "HIGH", "message": "Unlimited liability exposure"},
    {"id": "R012", "pattern": r'exclusive license|sole license', "category": "IP", "severity": "MEDIUM", "message": "Exclusive license grant"},
]

def run_rule_engine(clauses: List[Dict]) -> List[Dict[str, Any]]:
    flags = []
    for clause in clauses:
        text = clause.get("clause_text", "").lower()
        for rule in RULES:
            if re.search(rule["pattern"], text, re.I):
                flags.append({
                    "rule_id": rule["id"],
                    "clause_id": clause["clause_id"],
                    "category": rule["category"],
                    "severity": rule["severity"],
                    "trigger_text": re.search(rule["pattern"], text, re.I).group(0),
                    "matched_pattern": rule["pattern"],
                    "needs_llm_explanation": True,
                    "confidence": 0.95
                })
    return flags