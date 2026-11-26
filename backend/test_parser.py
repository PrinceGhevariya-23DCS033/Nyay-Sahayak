"""Quick test for the robust _parse_planner_response function."""
from app.ai.legal_research_planner import _parse_planner_response

tests = [
    # 1. Plain JSON
    ('Plain JSON', '{"act_queries":["tenant deposit"],"judgment_queries":["security deposit judgment"]}'),
    # 2. Markdown fence
    ('Markdown fence', '```json\n{"act_queries":["test"],"judgment_queries":[]}\n```'),
    # 3. Reasoning preamble (openrouter/free style)
    ('Reasoning preamble', 'I will analyze the query and produce a JSON plan.\n{"act_queries":["consumer refund","online purchase"],"judgment_queries":["consumer court judgment"],"rule_queries":[]}'),
    # 4. JSON embedded deep in prose
    ('JSON in prose', 'Let me think... The user needs information on rent laws.\n\nHere is the plan:\n\n{"act_queries":["tenant security deposit refund"],"judgment_queries":["landlord deposit deduction"]}'),
    # 5. No JSON at all (should return {})
    ('No JSON', 'Sorry, I cannot help with that.'),
]

for name, raw in tests:
    result = _parse_planner_response(raw)
    print(f"Test '{name}': {'OK' if result else 'FALLBACK'} | keys={list(result.keys())}")

print("\nAll tests done.")
