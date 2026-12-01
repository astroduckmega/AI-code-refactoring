"""
Report Generation Module. Produces a downloadable PDF summarizing the
detected smells, the refactoring plan that was applied, and the before/after
metric comparison — the artifact suitable for attaching to an IEEE-style
research write-up or a code review.
"""
from __future__ import annotations

import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def generate_pdf_report(
    filename: str,
    language: str,
    smells: list[dict],
    plan: list[dict],
    before_metrics: dict,
    after_metrics: dict,
    smell_reduction_percentage: float,
    explanation: str,
) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=2 * cm, bottomMargin=2 * cm)
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("Automated Code Refactoring Report", styles["Title"]))
    story.append(Paragraph(f"File: {filename}  |  Language: {language}", styles["Normal"]))
    story.append(Spacer(1, 0.6 * cm))

    story.append(Paragraph("Detected Code Smells", styles["Heading2"]))
    if smells:
        data = [["Type", "Severity", "Location", "Message"]] + [
            [s["smell_type"], s["severity"], s["location"], s["message"]] for s in smells
        ]
        table = Table(data, colWidths=[3.5 * cm, 2 * cm, 3.5 * cm, 7 * cm])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(table)
    else:
        story.append(Paragraph("No smells detected.", styles["Normal"]))
    story.append(Spacer(1, 0.6 * cm))

    story.append(Paragraph("Refactoring Plan Applied", styles["Heading2"]))
    for i, op in enumerate(plan, 1):
        story.append(Paragraph(f"{i}. <b>{op['op_type']}</b> on {op['target']} — {op['reason']}", styles["Normal"]))
    story.append(Spacer(1, 0.6 * cm))

    story.append(Paragraph("Generator Explanation", styles["Heading2"]))
    story.append(Paragraph(explanation or "N/A", styles["Normal"]))
    story.append(Spacer(1, 0.6 * cm))

    story.append(Paragraph("Quality Metrics: Before vs After", styles["Heading2"]))
    metric_rows = [["Metric", "Before", "After"]]
    labels = {
        "time_complexity": "Time Complexity",
        "space_complexity": "Space Complexity",
        "maintainability_index": "Maintainability Index",
        "avg_cyclomatic_complexity": "Avg. Cyclomatic Complexity",
        "lines_of_code": "Lines of Code",
        "halstead_volume": "Halstead Volume",
        "halstead_difficulty": "Halstead Difficulty",
        "halstead_effort": "Halstead Effort",
        "coupling_estimate": "Coupling (estimate)",
        "cohesion_estimate": "Cohesion (estimate)",
    }
    for key, label in labels.items():
        metric_rows.append([label, str(before_metrics.get(key, "-")), str(after_metrics.get(key, "-"))])
    metric_table = Table(metric_rows, colWidths=[6 * cm, 4 * cm, 4 * cm])
    metric_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(metric_table)
    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph(f"<b>Code Smell Reduction: {smell_reduction_percentage}%</b>", styles["Normal"]))

    doc.build(story)
    return buffer.getvalue()
