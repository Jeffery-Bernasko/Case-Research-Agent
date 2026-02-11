import sys
import os
from unittest.mock import MagicMock
import json

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".venv", "Lib", "site-packages")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".venv"))) 

from src.case_agent import analyze
from src.models_case import CaseReport

# This JSON mimics the exact failure case provided by the user
FAILING_JSON = """
{
  "case_title": "Zero Day Attack Trends...",
  "case_input": "what is the current trend...",
  "executive_summary": "Summary text...",
  "key_facts": [],
  "timeline": [
    {
      "confidence": null,
      "date": null,
      "event": "Zero-day vulnerability CVE-2026-21533..."
    }
  ],
  "entities": [
    {
      "type": "organization",
      "name": ["Microsoft"],
      "notes": null
    },
    {
      "type": "platform",
      "name": ["Windows Remote Desktop Services (RDS)"],
      "notes": null
    }
  ],
  "sources": []
}
"""

def test_pydantic_robustness():
    print("Starting Pydantic robustness verification...")
    
    analyzer = analyze.CaseAnalyzer(model="phi3")
    
    # We don't need to mock LLM invoke because we are testing the PARSER directly 
    # against the bad JSON string (simulating what the LLM returned)
    
    try:
        # 1. Simulate the cleaning step from analyze()
        raw = FAILING_JSON
        cleaned = raw.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        elif cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()

        # 2. Try to parse using the updated model
        report: CaseReport = analyzer.parser.parse(cleaned)
        
        print("PASS: Parsed report successfully.")
        
        # Verify specific fields that were failing
        print(f"Entities[0].name: '{report.entities[0].name}' (Expected 'Microsoft')")
        print(f"Entities[1].name: '{report.entities[1].name}' (Expected 'Windows Remote Desktop Services (RDS)')")
        print(f"Timeline[0].confidence: {report.timeline[0].confidence} (Expected None)")

        assert report.entities[0].name == "Microsoft"
        assert report.timeline[0].confidence is None

    except Exception as e:
        print(f"FAIL: Parsing failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_pydantic_robustness()
