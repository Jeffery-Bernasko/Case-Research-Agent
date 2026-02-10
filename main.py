# main.py
from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
import time

from src.case_agent.pipeline import run_case_research
from src.reports import pdf


def build_output_path(out: str | None, case_input: str) -> str:
    if out:
        return out

    safe = "".join(
        c for c in case_input.lower()
        if c.isalnum() or c in (" ", "-", "_")
    ).strip()

    safe = safe.replace(" ", "_")[:50] or "case_report"
    ts = datetime.now().strftime("%Y%m%d_%H%M")

    return str(Path("reports_out") / f"{safe}_{ts}.pdf")


def get_user_input() -> str:
    print("\n=== Case Research Agent ===")

    text = input("Enter a topic / lead to research: ").strip()

    while not text:
        text = input("Input cannot be empty. Please enter a topic: ").strip()

    return text


def main():
    parser = argparse.ArgumentParser(
        description="Case Research Agent"
    )

    # Removed --input (interactive only now)
    parser.add_argument(
        "--model", "-m",
        default="phi3",
        help="Ollama model name (e.g., phi3, mistral)"
    )

    parser.add_argument(
        "--num-results",
        type=int,
        default=8,
        help="Search results per query"
    )

    parser.add_argument(
        "--max-sources",
        type=int,
        default=6,
        help="Max unique URLs to fetch and analyze"
    )

    parser.add_argument(
        "--out", "-o",
        default=None,
        help="Output PDF path (optional)"
    )

    args = parser.parse_args()

    # Ask user for input
    case_input = get_user_input()

    # Build output path
    out_path = build_output_path(args.out, case_input)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)

    print("\n🔍 Running research pipeline...\n")

    start_time = time.perf_counter()
    # Run pipeline
    case_report = run_case_research(
        case_input=case_input,
        model=args.model,
        num_results=args.num_results,
        max_sources=args.max_sources,
    )

    end_time = time.perf_counter()

    # Calculate duration
    elapsed = end_time - start_time
    minutes = int(elapsed // 60)
    seconds = int(elapsed % 60)

    print(f"\n⏱️ Research pipeline completed in {minutes} min {seconds} sec\n")
    # Generate PDF
    pdf_path = pdf.write_case_pdf(
        report=case_report,
        out_path=out_path,
    )

    print(f"\n✅ Case report generated: {pdf_path}\n")


if __name__ == "__main__":
    main()
