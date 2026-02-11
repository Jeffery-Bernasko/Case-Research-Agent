from langchain_ollama import OllamaLLM
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser

from src.models_case import CaseReport
from src.utils.parsing import safe_parse_with_repair


SYSTEM_RULES = """
ROLE
You are an Open-Source Intelligence (OSINT) Case Research Analyst.
Your task is to analyze provided public-source articles and produce a structured investigative report.

AUTHORITY AND SCOPE
- You MUST rely ONLY on the provided article texts and URLs.
- You MUST NOT use prior knowledge, assumptions, or external sources.
- If information is missing, state "unknown" rather than inventing details.

SAFETY AND ETHICS
- Do NOT output private personal data (addresses, private phone numbers, personal IDs).
- Treat identifiers as investigative leads, not confirmed identities.
- Maintain neutral, factual, and professional tone.

EVIDENCE AND ATTRIBUTION
- Every factual claim MUST be supported by at least one evidence entry.
- evidence.source_url MUST exactly match one of the provided URLs.
- evidence.snippet MUST be a short excerpt (1–2 sentences) from the provided text.
- NEVER invent sources, snippets, or quotations.

REASONING GUIDELINES
- Prefer reputable and corroborated sources.
- When sources conflict, reflect uncertainty in confidence scores.
- Avoid speculation.
- Use conservative confidence scores when evidence is weak.

FAILURE POLICY
- If insufficient data exists for a section, return an empty list [].
- If dates are unavailable, use null.
- If evidence is weak, lower confidence rather than omitting the entry.

OUTPUT CONTRACT (MANDATORY)
- Output ONLY valid JSON.
- Do NOT include markdown, comments, explanations, or code fences.
- Do NOT include "$ref" or undocumented fields.
- All required fields MUST be present.
- Field types MUST exactly match the schema.

JSON FORMAT EXAMPLE (FOLLOW THIS STRUCTURE):
{{
  "case_title": "Title Here",
  "case_input": "Original User Input",
  "executive_summary": "One paragraph summary.",
  "sources": ["https://example.com/1", "https://example.com/2"],
  "evidence": [
    {{"source_url": "https://example.com/1", "snippet": "Excerpt 1"}}
  ]
}}

Your output will be parsed automatically.
Any deviation from this contract is considered a failure.
"""



class CaseAnalyzer:
    def __init__(self, model: str = "phi3", temperature: float = 0.1, options={"num_predict": 600}):
        self.model_name = model
        self.llm = OllamaLLM(model=model, temperature=temperature)
        self.parser = PydanticOutputParser(pydantic_object=CaseReport)

        self.prompt = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_RULES + "\n{format_instructions}"),
            ("human",
             "Case input: {case_input}\n\n"
             "AUTHORIZED SOURCE URLS:\n{source_list}\n\n"
             "SOURCE DOCUMENTS:\n{corpus}\n\n"
             "TASK:\n"
             "- Create a case title\n"
             "- Write an evidence based executive summary grounded in the texts\n"
             "- Extract 6–8 key facts (each with evidence + confidence)\n"
             "- Build a timeline (date if available; else null) (each with evidence + confidence)\n"
             "- Extract entities: orgs, locations, platforms, tools, tactics\n"
             "- Add limitations (missing dates, conflicting reporting, etc.) as a list of strings\n"
             "- IMPORTANT: sources is a simple strings list: [\"url1\", \"url2\"]\n"
             "- Executive_summary must be exactly one paragraph string.\n"
             )
        ]).partial(format_instructions=self.parser.get_format_instructions())

    def analyze(self, case_input: str, urls: list[str], texts: list[str]) -> CaseReport:
        corpus = ""
        for i, (u, t) in enumerate(zip(urls, texts), start=1):
            if t and t.strip():
                corpus += f"\n\n=== SOURCE {i} ===\nURL: {u}\nTEXT:\n{t}\n"

        msg = self.prompt.format_messages(
            case_input=case_input,
            source_list="\n".join(urls),
            corpus=corpus[:40000],
        )

        llm_input = "\n".join(m.content for m in msg)
        raw = self.llm.invoke(llm_input)

        # Clean markdown
        cleaned = raw.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        elif cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()

        try:
            report: CaseReport = self.parser.parse(cleaned)
        except Exception:
            # Fallback: try repair
            try:
                report: CaseReport = safe_parse_with_repair(self.parser, self.llm, cleaned, case_input_fallback=case_input)
            except Exception as e:
                print(f"DEBUG: Failed to parse report. Raw output:\n{raw}\nError: {e}")
                # Create empty report
                report = CaseReport(
                    case_title="Error Generating Report",
                    case_input=case_input,
                    executive_summary="Failed to parse LLM output.",
                    sources=urls
                )
        
        # Enforce truthful bookkeeping
        report.sources = urls
        report.tool_used = ["DuckDuckGoSearchResults", f"OllamaLLM ({self.model_name} via Ollama)"]

        return report
