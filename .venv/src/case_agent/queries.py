def build_queries(user_input: str) -> list[str]:
    base = user_input.strip()
    enrich = [
        f"{base} scam",
        f"{base} fraud",
        f"{base} telegram",
        f"{base} report analysis",
        f"{base} victims campaign"
    ]

    # de-dup while preserving order
    seen = set()
    out = []
    for q in [base] + enrich:
        if q.lower() not in seen:
            out.append(q)
            seen.add(q.lower())
    return out