import json
import re


def _strip_code_fences(s: str) -> str:
    # Removes ```json ... ``` or ``` ... ```
    s = s.strip()
    s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s*```$", "", s)
    return s.strip()

def _fix_leading_zero_numbers(s: str) -> str:
    # Fix invalid JSON numbers like 00.90, 01.2 -> 0.90, 1.2
    # Only targets patterns after a colon to reduce false matches.
    return re.sub(r'(:\s*)0+(\d+\.\d+)', r'\1\2', s)

def _fix_decimal_without_leading_zero(s: str) -> str:
    return re.sub(r'(:\s*)\.(\d+)', r'\g<1>0.\2', s)

def _fix_leading_zero_ints(s: str) -> str:
    return re.sub(r'(:\s*)0+(\d+)([,\s}])', r'\1\2\3', s)

def _extract_json_object(s: str) -> str:
    s = s.strip()
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end != -1 and end > start:
        return s[start:end+1]
    return s



def _extract_url(text: str) -> str | None:
    m = re.search(r"(https?://[^\s]+)", text)
    return m.group(0).rstrip('").,') if m else None


def _coerce_to_string(value) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()

    # If list -> join facts if present
    if isinstance(value, list):
        parts = []
        for x in value:
            if isinstance(x, dict) and "fact" in x:
                parts.append(str(x["fact"]).strip())
            else:
                parts.append(str(x).strip())
        return " ".join([p for p in parts if p]).strip()

    # If dict -> JSON string
    if isinstance(value, dict):
        try:
            return json.dumps(value, ensure_ascii=False)
        except Exception:
            return str(value)

    return str(value).strip()


def _looks_like_fact_list(x) -> bool:
    return (
        isinstance(x, list)
        and len(x) > 0
        and all(isinstance(i, dict) and "fact" in i for i in x)
    )


def _facts_to_summary(facts: list[dict], max_items: int = 4) -> str:
    items = []
    for f in facts:
        fact = str(f.get("fact", "")).strip()
        if fact:
            items.append(fact)
    items = items[:max_items]
    if not items:
        return "Summary unavailable due to limited extracted content."
    return " ".join(items).rstrip(".") + "."



def _ensure_case_report_min_fields(obj: dict, case_input_fallback: str = "") -> dict:
    # Ensure required CaseReport fields exist
    obj.setdefault("case_title", "Case Research Report")
    obj.setdefault("case_input", case_input_fallback or "")
    obj.setdefault(
        "executive_summary",
        "Insufficient extracted content to produce a full summary. See sources and limitations."
    )

    # Ensure these exist with correct types
    obj.setdefault("key_facts", [])
    obj.setdefault("timeline", [])
    obj.setdefault("entities", [])
    obj.setdefault("ttp_summary", None)
    obj.setdefault("sources", [])
    obj.setdefault("tool_used", [])
    obj.setdefault("limitations", [])

    # --- SALVAGE: model sometimes puts fact objects into executive_summary ---
    es = obj.get("executive_summary")
    if _looks_like_fact_list(es):
        if not obj.get("key_facts"):
            obj["key_facts"] = es
        obj["executive_summary"] = _facts_to_summary(es)

    # --- COERCE required strings ---
    obj["case_title"] = _coerce_to_string(obj.get("case_title"))
    obj["case_input"] = _coerce_to_string(obj.get("case_input"))
    obj["executive_summary"] = _coerce_to_string(obj.get("executive_summary"))

    # Fix wrong types if needed
    if not isinstance(obj.get("sources"), list):
        obj["sources"] = []
    if not isinstance(obj.get("limitations"), list):
        obj["limitations"] = []
    if not isinstance(obj.get("key_facts"), list):
        obj["key_facts"] = []
    if not isinstance(obj.get("timeline"), list):
        obj["timeline"] = []
    if not isinstance(obj.get("entities"), list):
        obj["entities"] = []

    return obj



def safe_parse_with_repair(parser, llm, raw: str, case_input_fallback: str = ""):
    raw = _strip_code_fences(raw)
    raw = _fix_leading_zero_numbers(raw)
    raw = _fix_decimal_without_leading_zero(raw)
    raw = _fix_leading_zero_ints(raw)
    raw = _extract_json_object(raw)
    # 1) Try direct parse
    try:
        return parser.parse(raw)
    except Exception:
        pass

    # 2) Ask model to fix JSON + schema
    fix_prompt = (
        "Fix the following into STRICTLY valid JSON that matches the schema EXACTLY.\n"
        "Rules:\n"
        "- Output ONLY JSON (no markdown, no code fences).\n"
        "- Remove comments and '$ref'.\n"
        "- Ensure required fields exist AND TYPES are correct:\n"
        "  * case_title: string\n"
        "  * case_input: string\n"
        "  * executive_summary: string (one paragraph)\n"
        "- Ensure types match schema exactly.\n"
        "  * sources: array of URL strings\n"
        "  * limitations: array of strings\n"
        "  * key_facts[*].evidence: array of objects {source_url, snippet}\n"
        "  * timeline[*].evidence: array of objects {source_url, snippet}\n"
        "  * snippet must be a string (not null)\n"
        "Return ONLY JSON.\n\n"
        "BAD OUTPUT:\n"
        f"{raw}"
    )
    fixed = llm.invoke(fix_prompt)
    fixed = _strip_code_fences(fixed)
    fixed = _fix_leading_zero_numbers(fixed)
    fixed = _fix_decimal_without_leading_zero(fixed)
    fixed = _fix_leading_zero_ints(fixed)
    fixed = _extract_json_object(fixed)

    # 3) Local coercion + ensure minimum required fields
    try:
        obj = json.loads(fixed)

        # Evidence coercion (strings -> objects, null snippet -> string)
        for section in ("key_facts", "timeline"):
            items = obj.get(section, []) or []
            if not isinstance(items, list):
                continue

            for item in items:
                ev_list = item.get("evidence", [])
                if ev_list and isinstance(ev_list, list) and isinstance(ev_list[0], str):
                    new_ev = []
                    for s in ev_list:
                        url = _extract_url(s) or ""
                        snippet = s
                        if url:
                            snippet = snippet.replace(url, "").strip().strip("-").strip()
                        if not snippet:
                            snippet = "Evidence excerpt not available in output."
                        new_ev.append({"source_url": url, "snippet": snippet[:240]})
                    item["evidence"] = new_ev

                elif ev_list and isinstance(ev_list, list) and isinstance(ev_list[0], dict):
                    for ev in ev_list:
                        ev.setdefault("source_url", "")
                        if ev.get("snippet") is None:
                            ev["snippet"] = "Evidence excerpt not available in output."
                        if not isinstance(ev["snippet"], str):
                            ev["snippet"] = str(ev["snippet"])
                        ev["snippet"] = ev["snippet"][:240]

        # Ensure required CaseReport fields exist
        obj = _ensure_case_report_min_fields(obj, case_input_fallback=case_input_fallback)

        fixed = json.dumps(obj, ensure_ascii=False)

    except Exception:
        # If JSON load fails, fall back to whatever the model returned
        pass

    return parser.parse(fixed)
