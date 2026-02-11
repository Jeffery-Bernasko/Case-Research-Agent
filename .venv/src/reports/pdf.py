from datetime import datetime
from typing import Dict, List

from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER

from src.models_case import CaseReport


def _header_footer(canvas, doc):
    canvas.saveState()
    width, height = LETTER

    # Header bar
    canvas.setFillColor(colors.HexColor("#0B3D91"))
    canvas.rect(0, height - 0.75 * inch, width, 0.75 * inch, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 12)
    canvas.drawString(0.75 * inch, height - 0.48 * inch, "Case Research Report")

    # Footer
    canvas.setFillColor(colors.grey)
    canvas.setFont("Helvetica", 9)
    canvas.drawString(0.75 * inch, 0.55 * inch, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    canvas.drawRightString(width - 0.75 * inch, 0.55 * inch, f"Page {doc.page}")
    canvas.restoreState()


def _styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="TitleCenter", parent=styles["Title"], alignment=TA_CENTER, spaceAfter=12))
    styles.add(ParagraphStyle(name="H2", parent=styles["Heading2"], spaceBefore=12, spaceAfter=6))
    styles.add(ParagraphStyle(name="Body", parent=styles["BodyText"], leading=14, spaceAfter=8))
    styles.add(ParagraphStyle(name="Small", parent=styles["BodyText"], fontSize=9, leading=12, spaceAfter=6))
    styles.add(ParagraphStyle(name="Source", parent=styles["BodyText"], fontSize=10, leading=13, leftIndent=12, spaceAfter=4))
    styles.add(ParagraphStyle(name="Evidence", parent=styles["BodyText"], fontSize=9, leading=12, leftIndent=18, textColor=colors.HexColor("#444444"), spaceAfter=4))
    return styles


def _meta_table(report: CaseReport, styles):
    meta_rows = [
        ["Case Title", report.case_title],
        ["Case Input", report.case_input],
        ["Generated", datetime.now().strftime("%Y-%m-%d %H:%M")],
        ["Notes", "Open-source summary based on retrieved public webpages. Evidence snippets are brief excerpts."],
    ]
    table = Table(meta_rows, colWidths=[1.2 * inch, 4.9 * inch])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F2F5FA")),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#1F2A44")),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D6DCE8")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#D6DCE8")),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return table


def _group_entities(entities) -> Dict[str, List[str]]:
    grouped: Dict[str, List[str]] = {}
    for e in entities:
        grouped.setdefault(e.type, [])
        label = e.name if not e.notes else f"{e.name} — {e.notes}"
        if label not in grouped[e.type]:
            grouped[e.type].append(label)
    return grouped


def write_case_pdf(report: CaseReport, out_path: str) -> str:
    styles = _styles()

    doc = SimpleDocTemplate(
        out_path,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=1.0 * inch,
        bottomMargin=0.85 * inch,
    )

    story = []
    story.append(Spacer(1, 0.25 * inch))
    story.append(Paragraph(report.case_title.strip(), styles["TitleCenter"]))
    story.append(_meta_table(report, styles))
    story.append(Spacer(1, 0.2 * inch))

    # Executive Summary
    story.append(Paragraph("Executive Summary", styles["H2"]))
    story.append(Paragraph(report.executive_summary, styles["Body"]))

    # TTP Summary (optional)
    if report.ttp_summary:
        story.append(Paragraph("TTP Summary", styles["H2"]))
        story.append(Paragraph(report.ttp_summary, styles["Body"]))

    # Key Facts
    if report.key_facts:
        story.append(Paragraph("Key Facts", styles["H2"]))
        for idx, kf in enumerate(report.key_facts, start=1):
            conf_str = f"{kf.confidence:.2f}" if kf.confidence is not None else "N/A"
            story.append(Paragraph(f"<b>{idx}. {kf.fact}</b> <font size=9 color='#666666'>(confidence {conf_str})</font>", styles["Body"]))
            for ev in (kf.evidence or [])[:3]:
                # evidence snippet + source
                story.append(Paragraph(f"Evidence: “{ev.snippet}”", styles["Evidence"]))
                story.append(Paragraph(f"Source: {ev.source_url}", styles["Evidence"]))
            story.append(Spacer(1, 4))

    # Timeline
    if report.timeline:
        story.append(Paragraph("Timeline", styles["H2"]))
        # sort: dated first, then undated
        def sort_key(e):
            return (e.date is None, e.date or "9999-99-99")
        timeline_sorted = sorted(report.timeline, key=sort_key)

        for idx, ev in enumerate(timeline_sorted, start=1):
            d = ev.date if ev.date else "Unknown date"
            conf_str = f"{ev.confidence:.2f}" if ev.confidence is not None else "N/A"
            story.append(Paragraph(f"<b>{idx}. [{d}] {ev.event}</b> <font size=9 color='#666666'>(confidence {conf_str})</font>", styles["Body"]))
            for evid in (ev.evidence or [])[:2]:
                story.append(Paragraph(f"Evidence: “{evid.snippet}”", styles["Evidence"]))
                story.append(Paragraph(f"Source: {evid.source_url}", styles["Evidence"]))
            story.append(Spacer(1, 4))

    # Entities
    if report.entities:
        story.append(Paragraph("Entities", styles["H2"]))
        grouped = _group_entities(report.entities)
        for etype in sorted(grouped.keys()):
            story.append(Paragraph(f"<b>{etype.title()}</b>", styles["Body"]))
            for name in grouped[etype][:20]:
                story.append(Paragraph(f"- {name}", styles["Small"]))
            story.append(Spacer(1, 6))

    # Limitations
    if report.limitations:
        story.append(Paragraph("Limitations", styles["H2"]))
        for lim in report.limitations:
            story.append(Paragraph(f"- {lim}", styles["Body"]))

    # Sources
    story.append(Paragraph("Sources (Retrieved URLs)", styles["H2"]))
    for i, url in enumerate(report.sources, start=1):
        story.append(Paragraph(f"{i}. {url}", styles["Source"]))

    # Tools Used
    if report.tool_used:
        story.append(Paragraph("Tools Used", styles["H2"]))
        story.append(Paragraph(", ".join(report.tool_used), styles["Body"]))

    doc.build(story, onFirstPage=_header_footer, onLaterPages=_header_footer)
    return out_path
