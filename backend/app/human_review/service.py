from typing import List, Dict, Any

def flag_for_review(rule_flags: List[Dict], explanations: List[Dict]) -> List[Dict[str, Any]]:
    queue = []
    exp_map = {e["clause_id"]: e for e in explanations}

    for f in rule_flags:
        if f["severity"] == "HIGH":
            exp = exp_map.get(f["clause_id"], {})
            conf = exp.get("confidence", 0.5)
            if conf < 0.8:
                queue.append({
                    "clause_id": f["clause_id"],
                    "rule_id": f["rule_id"],
                    "severity": f["severity"],
                    "reason": "High risk with low explanation confidence",
                    "status": "pending",
                    "ai_confidence": conf
                })
    return queue