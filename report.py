#!/usr/bin/env python3
"""
NF Commissioning Report Generator
Pulls results from the NF REST API and generates a PDF commissioning report.

Usage:
    pip install requests reportlab
    python3 report.py --nf http://localhost:8080 --site "Building A" --tech "Mike Wilson"

Output: commissioning_report_<timestamp>.pdf
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import requests

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.lib import colors
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
    )
    from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
except ImportError:
    print("ERROR: reportlab not installed. Run: pip install reportlab")
    sys.exit(1)


# ─── Fetch data from NF ───────────────────────────────────────────────────────

def fetch_nf_data(base_url: str, username: str = None, password: str = None) -> dict:
    session = requests.Session()
    if username:
        session.auth = (username, password)

    try:
        r = session.get(f"{base_url}/api/v2/app/variables/global", timeout=10)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        print(f"ERROR: Cannot connect to NF at {base_url}")
        sys.exit(1)
    except requests.exceptions.HTTPError as e:
        print(f"ERROR: NF API returned {e.response.status_code}")
        sys.exit(1)


# ─── Color helpers ────────────────────────────────────────────────────────────

STATUS_COLORS = {
    "PASS":  colors.HexColor("#22c55e"),
    "WARN":  colors.HexColor("#f59e0b"),
    "FAIL":  colors.HexColor("#ef4444"),
    "SKIP":  colors.HexColor("#94a3b8"),
    "ERROR": colors.HexColor("#ef4444"),
}

STATUS_BG = {
    "PASS":  colors.HexColor("#f0fdf4"),
    "WARN":  colors.HexColor("#fffbeb"),
    "FAIL":  colors.HexColor("#fef2f2"),
    "SKIP":  colors.HexColor("#f8fafc"),
    "ERROR": colors.HexColor("#fef2f2"),
}


# ─── PDF Builder ─────────────────────────────────────────────────────────────

def build_report(data: dict, site_name: str, tech_name: str, output_path: str):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )

    styles = getSampleStyleSheet()
    normal = styles["Normal"]

    title_style = ParagraphStyle("title",
        fontSize=22, fontName="Helvetica-Bold",
        textColor=colors.HexColor("#1e293b"), spaceAfter=4)

    subtitle_style = ParagraphStyle("subtitle",
        fontSize=11, fontName="Helvetica",
        textColor=colors.HexColor("#64748b"), spaceAfter=2)

    section_style = ParagraphStyle("section",
        fontSize=13, fontName="Helvetica-Bold",
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=20, spaceAfter=8)

    cell_style = ParagraphStyle("cell",
        fontSize=9, fontName="Helvetica",
        textColor=colors.HexColor("#1e293b"), leading=12)

    small_style = ParagraphStyle("small",
        fontSize=8, fontName="Helvetica",
        textColor=colors.HexColor("#64748b"))

    story = []

    # ── Title block ───────────────────────────────────────────────────────────
    story.append(Paragraph("Commissioning Report", title_style))
    story.append(Paragraph(site_name, subtitle_style))
    story.append(Paragraph(f"Technician: {tech_name}", subtitle_style))
    story.append(Paragraph(f"Generated: {datetime.now().strftime('%B %d, %Y at %I:%M %p')}", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0"), spaceAfter=16))

    # ── Summary ───────────────────────────────────────────────────────────────
    summary = data.get("commSummary", {})
    results = data.get("commResults", [])
    ft_results = data.get("functionalTestResults", [])

    story.append(Paragraph("Point Verification Summary", section_style))

    if summary:
        run_at = summary.get("runAt", "")
        if run_at:
            try:
                run_at = datetime.fromisoformat(run_at).strftime("%B %d, %Y at %I:%M %p")
            except Exception:
                pass
        story.append(Paragraph(f"Check run: {run_at}", small_style))
        story.append(Spacer(1, 8))

    summary_data = [
        ["Metric", "Count", "Pct"],
        ["Total Points",  str(summary.get("total", len(results))), "100%"],
        ["Pass ✓",        str(summary.get("pass", 0)),
            f"{100 * summary.get('pass', 0) // max(summary.get('total', 1), 1)}%"],
        ["Warning ⚠",    str(summary.get("warn", 0)),
            f"{100 * summary.get('warn', 0) // max(summary.get('total', 1), 1)}%"],
        ["Fail ✗",        str(summary.get("fail", 0)),
            f"{100 * summary.get('fail', 0) // max(summary.get('total', 1), 1)}%"],
    ]

    summary_table = Table(summary_data, colWidths=[3*inch, 1.5*inch, 1.5*inch])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND",  (0,0), (-1,0), colors.HexColor("#1e293b")),
        ("TEXTCOLOR",   (0,0), (-1,0), colors.white),
        ("FONTNAME",    (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE",    (0,0), (-1,0), 9),
        ("ALIGN",       (1,0), (-1,-1), "CENTER"),
        ("FONTSIZE",    (0,1), (-1,-1), 9),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f8fafc")]),
        ("GRID",        (0,0), (-1,-1), 0.5, colors.HexColor("#e2e8f0")),
        ("TOPPADDING",  (0,0), (-1,-1), 6),
        ("BOTTOMPADDING", (0,0), (-1,-1), 6),
        # Color the status rows
        ("TEXTCOLOR",   (0,2), (-1,2), STATUS_COLORS["PASS"]),
        ("TEXTCOLOR",   (0,3), (-1,3), STATUS_COLORS["WARN"]),
        ("TEXTCOLOR",   (0,4), (-1,4), STATUS_COLORS["FAIL"]),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 20))

    # ── Point details ──────────────────────────────────────────────────────────
    if results:
        story.append(Paragraph("Point Detail", section_style))

        # Sort: FAIL first, then WARN, then PASS
        sort_order = {"FAIL": 0, "WARN": 1, "PASS": 2}
        sorted_results = sorted(results, key=lambda r: sort_order.get(r.get("status","PASS"), 3))

        col_widths = [0.8*inch, 2.4*inch, 0.9*inch, 0.7*inch, 2.5*inch]
        header_row = [
            Paragraph("<b>Status</b>",    cell_style),
            Paragraph("<b>Point Name</b>",cell_style),
            Paragraph("<b>Value</b>",     cell_style),
            Paragraph("<b>Units</b>",     cell_style),
            Paragraph("<b>Notes</b>",     cell_style),
        ]
        table_data = [header_row]
        row_styles = []

        for i, r in enumerate(sorted_results, start=1):
            status = r.get("status", "PASS")
            value = r.get("value")
            if isinstance(value, float):
                value = f"{value:.2f}"
            elif value is None:
                value = "—"

            issues = "; ".join(r.get("issues", ["OK"]))
            table_data.append([
                Paragraph(status, cell_style),
                Paragraph(r.get("name", ""), cell_style),
                Paragraph(str(value), cell_style),
                Paragraph(r.get("units", ""), small_style),
                Paragraph(issues, small_style),
            ])
            if status in STATUS_BG:
                row_styles.append(
                    ("BACKGROUND", (0, i), (-1, i), STATUS_BG[status])
                )
            row_styles.append(
                ("TEXTCOLOR", (0, i), (0, i), STATUS_COLORS.get(status, colors.black))
            )
            row_styles.append(
                ("FONTNAME", (0, i), (0, i), "Helvetica-Bold")
            )

        pt_table = Table(table_data, colWidths=col_widths, repeatRows=1)
        pt_table.setStyle(TableStyle([
            ("BACKGROUND",  (0,0), (-1,0), colors.HexColor("#1e293b")),
            ("TEXTCOLOR",   (0,0), (-1,0), colors.white),
            ("FONTNAME",    (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE",    (0,0), (-1,0), 9),
            ("GRID",        (0,0), (-1,-1), 0.5, colors.HexColor("#e2e8f0")),
            ("TOPPADDING",  (0,0), (-1,-1), 5),
            ("BOTTOMPADDING", (0,0), (-1,-1), 5),
            ("VALIGN",      (0,0), (-1,-1), "TOP"),
            *row_styles,
        ]))
        story.append(pt_table)
        story.append(Spacer(1, 20))

    # ── Functional test results ────────────────────────────────────────────────
    if ft_results:
        story.append(Paragraph("Functional Test Results", section_style))

        ft_summary = data.get("functionalTestSummary", {})
        if ft_summary.get("runAt"):
            try:
                run_at = datetime.fromisoformat(ft_summary["runAt"]).strftime("%B %d, %Y at %I:%M %p")
            except Exception:
                run_at = ft_summary["runAt"]
            story.append(Paragraph(f"Test run: {run_at}", small_style))
            story.append(Spacer(1, 8))

        col_widths = [0.8*inch, 2.4*inch, 0.8*inch, 0.8*inch, 2.5*inch]
        ft_header = [
            Paragraph("<b>Status</b>", cell_style),
            Paragraph("<b>Point</b>", cell_style),
            Paragraph("<b>Wrote</b>", cell_style),
            Paragraph("<b>Read</b>", cell_style),
            Paragraph("<b>Notes</b>", cell_style),
        ]
        ft_data = [ft_header]
        ft_row_styles = []

        for i, r in enumerate(ft_results, start=1):
            status = r.get("status", "SKIP")
            ft_data.append([
                Paragraph(status, cell_style),
                Paragraph(r.get("name", ""), cell_style),
                Paragraph(str(r.get("testValue", "—")), cell_style),
                Paragraph(str(r.get("readBack", "—")), cell_style),
                Paragraph(r.get("note", ""), small_style),
            ])
            if status in STATUS_BG:
                ft_row_styles.append(("BACKGROUND", (0, i), (-1, i), STATUS_BG[status]))
            ft_row_styles.append(("TEXTCOLOR", (0, i), (0, i), STATUS_COLORS.get(status, colors.black)))
            ft_row_styles.append(("FONTNAME", (0, i), (0, i), "Helvetica-Bold"))

        ft_table = Table(ft_data, colWidths=col_widths, repeatRows=1)
        ft_table.setStyle(TableStyle([
            ("BACKGROUND",  (0,0), (-1,0), colors.HexColor("#1e293b")),
            ("TEXTCOLOR",   (0,0), (-1,0), colors.white),
            ("FONTNAME",    (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE",    (0,0), (-1,0), 9),
            ("GRID",        (0,0), (-1,-1), 0.5, colors.HexColor("#e2e8f0")),
            ("TOPPADDING",  (0,0), (-1,-1), 5),
            ("BOTTOMPADDING", (0,0), (-1,-1), 5),
            ("VALIGN",      (0,0), (-1,-1), "TOP"),
            *ft_row_styles,
        ]))
        story.append(ft_table)

    # ── Signature block ───────────────────────────────────────────────────────
    story.append(Spacer(1, 40))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#e2e8f0")))
    story.append(Spacer(1, 12))

    sig_data = [
        [
            Paragraph("Commissioning Technician", small_style),
            Paragraph("Owner / Representative", small_style),
            Paragraph("Date", small_style),
        ],
        [
            Paragraph(f"<br/><br/>{'_'*30}<br/>{tech_name}", small_style),
            Paragraph(f"<br/><br/>{'_'*30}", small_style),
            Paragraph(f"<br/><br/>{'_'*20}", small_style),
        ]
    ]
    sig_table = Table(sig_data, colWidths=[2.5*inch, 2.5*inch, 2*inch])
    sig_table.setStyle(TableStyle([
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("TOPPADDING", (0,0), (-1,-1), 4),
    ]))
    story.append(sig_table)

    doc.build(story)
    print(f"✓ Report saved to: {output_path}")


# ─── Entry point ─────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Generate NF commissioning PDF report")
    parser.add_argument("--nf",       default="http://localhost:8080", help="NF base URL")
    parser.add_argument("--site",     default="My Building",           help="Site name")
    parser.add_argument("--tech",     default="",                      help="Technician name")
    parser.add_argument("--user",     default=None,                    help="NF username (if auth enabled)")
    parser.add_argument("--password", default=None,                    help="NF password")
    parser.add_argument("--output",   default=None,                    help="Output PDF path")
    args = parser.parse_args()

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    output = args.output or f"commissioning_report_{ts}.pdf"

    print(f"Fetching data from {args.nf}...")
    data = fetch_nf_data(args.nf, args.user, args.password)

    if not data.get("commResults"):
        print("WARNING: No commissioning results found. Run the Point Verification hook in NF first.")

    print(f"Building report for '{args.site}'...")
    build_report(data, args.site, args.tech, output)


if __name__ == "__main__":
    main()
