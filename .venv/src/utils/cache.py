from __future__ import annotations
import hashlib
import json
from pathlib import Path
from typing import Optional

CACHE_DIR = Path(".cache_case_agent")
CACHE_DIR.mkdir(parents=True, exist_ok=True)

def key_for(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:24]

def get_text(namespace: str, key: str) -> Optional[str]:
    p = CACHE_DIR / namespace / f"{key}.txt"
    if p.exists():
        return p.read_text(encoding="utf-8", errors="ignore")
    return None

def set_text(namespace: str, key: str, value: str) -> None:
    d = CACHE_DIR / namespace
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{key}.txt").write_text(value or "", encoding="utf-8")

def get_json(namespace: str, key: str) -> Optional[dict]:
    p = CACHE_DIR / namespace / f"{key}.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return None

def set_json(namespace: str, key: str, value: dict) -> None:
    d = CACHE_DIR / namespace
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{key}.json").write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
